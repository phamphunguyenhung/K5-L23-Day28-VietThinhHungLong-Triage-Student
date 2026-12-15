#!/usr/bin/env python3
"""Offline temporal & gap error analysis across sequence_01..05 (Day 28).

Uses evalkit.core strictly offline (zero network/API calls, zero hardcoded VinFast metrics).
Computes:
1. Ego data gaps (seq["gaps"]) per sequence.
2. Error rates (miss, fp, idsw) inside +-1, +-2, +-3 frames of any gap vs outside,
   reporting exact numerators and denominators.
3. Co-occurring failing tracks per frame.
4. Post-gap ID loss (tracks crossing a gap that switch pred ID or miss at gap).
5. v1 vs v2 shared vs v2-only errors on identical frames (miss, idsw, fp).

Outputs aggregate-only JSON to local/temporal_summary.json and updates local/summary_ssot.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evalkit.core import SEQS, _track_rows, load_seq, match_all, match_boxes  # noqa: E402


def _gap_frame_mask(n_frames: int, gaps: list[int], window: int) -> np.ndarray:
    """Boolean mask of length n_frames: True if frame f is within +-window of any gap (g-1 or g)."""
    mask = np.zeros(n_frames, dtype=bool)
    for g in gaps:
        lo = max(0, g - 1 - window)
        hi = min(n_frames - 1, g + window)
        mask[lo : hi + 1] = True
    return mask


def _per_seq_idsw_frames(seq: dict, M: dict) -> tuple[np.ndarray, np.ndarray]:
    """Return per-frame counts of (idsw_events, idsw_opportunities) across all GT tracks."""
    n_frames = seq["n_frames"]
    L, P = seq["labels"], seq["preds"]
    lab = M["lab_match"]
    idsw_f = np.zeros(n_frames, dtype=int)
    opp_f = np.zeros(n_frames, dtype=int)
    for rows in _track_rows(L).values():
        last = None
        for i in rows:
            if lab[i] >= 0:
                pid = int(P["id"][lab[i]])
                f = int(L["frame"][i])
                if last is not None:
                    opp_f[f] += 1
                    if pid != last:
                        idsw_f[f] += 1
                last = pid
    return idsw_f, opp_f


def _per_seq_frame_counts(seq: dict, M: dict) -> dict[str, np.ndarray]:
    """Compute per-frame n_gt, fn (miss), tp, n_pred, fp, idsw, idsw_opp, failing_tracks."""
    n_frames = seq["n_frames"]
    L, P = seq["labels"], seq["preds"]
    lab, prd = M["lab_match"], M["pred_match"]

    n_gt = np.bincount(L["frame"], minlength=n_frames)[:n_frames]
    fn = np.bincount(L["frame"][lab < 0], minlength=n_frames)[:n_frames]
    tp = n_gt - fn

    n_pred = np.bincount(P["frame"], minlength=n_frames)[:n_frames]
    fp = np.bincount(P["frame"][prd < 0], minlength=n_frames)[:n_frames]

    idsw, idsw_opp = _per_seq_idsw_frames(seq, M)

    # Co-occurring failing tracks per frame:
    # Distinct GT tracks with miss or idsw on frame f + distinct pred tracks with fp on frame f.
    failing_gt_tracks = [set() for _ in range(n_frames)]
    for i in np.flatnonzero(lab < 0):
        failing_gt_tracks[int(L["frame"][i])].add(int(L["id"][i]))
    for rows in _track_rows(L).values():
        last = None
        for i in rows:
            if lab[i] >= 0:
                pid = int(P["id"][lab[i]])
                f = int(L["frame"][i])
                if last is not None and pid != last:
                    failing_gt_tracks[f].add(int(L["id"][i]))
                last = pid

    failing_pred_tracks = [set() for _ in range(n_frames)]
    for j in np.flatnonzero(prd < 0):
        failing_pred_tracks[int(P["frame"][j])].add(int(P["id"][j]))

    failing_tracks = np.array(
        [len(failing_gt_tracks[f]) + len(failing_pred_tracks[f]) for f in range(n_frames)],
        dtype=int,
    )
    return {
        "n_gt": n_gt,
        "fn": fn,
        "tp": tp,
        "n_pred": n_pred,
        "fp": fp,
        "idsw": idsw,
        "idsw_opp": idsw_opp,
        "failing_tracks": failing_tracks,
    }


def _rate_block(counts_list: list[dict[str, np.ndarray]], masks: list[np.ndarray], inside: bool) -> dict:
    """Pool exact numerators/denominators over frames selected by masks (or ~masks)."""
    fn = n_gt = fp = n_pred = idsw = idsw_opp = tp = frames = 0
    for c, m in zip(counts_list, masks):
        sel = m if inside else ~m
        frames += int(sel.sum())
        fn += int(c["fn"][sel].sum())
        n_gt += int(c["n_gt"][sel].sum())
        tp += int(c["tp"][sel].sum())
        fp += int(c["fp"][sel].sum())
        n_pred += int(c["n_pred"][sel].sum())
        idsw += int(c["idsw"][sel].sum())
        idsw_opp += int(c["idsw_opp"][sel].sum())

    return {
        "n_frames": frames,
        "miss": {"numerator": fn, "denominator": n_gt, "rate": round(fn / n_gt, 6) if n_gt else None},
        "fp": {"numerator": fp, "denominator": n_pred, "rate": round(fp / n_pred, 6) if n_pred else None},
        "idsw": {
            "numerator": idsw,
            "denominator": idsw_opp,
            "rate": round(idsw / idsw_opp, 6) if idsw_opp else None,
            "tp_in_window": tp,
            "rate_per_tp": round(idsw / tp, 6) if tp else None,
        },
    }


def _post_gap_id_loss(seq: dict, M: dict) -> dict:
    """Measure GT tracks crossing each gap: ID preservation vs switch vs immediate miss."""
    L, P = seq["labels"], seq["preds"]
    lab = M["lab_match"]
    track_rows = _track_rows(L)

    tracks_crossing_gap = 0
    matched_before_and_after = 0
    id_switched_across_gap = 0
    id_preserved_across_gap = 0
    matched_at_g_minus_1 = 0
    immediate_miss_at_g = 0

    for g in seq["gaps"]:
        for rows in track_rows.values():
            frames = [int(L["frame"][r]) for r in rows]
            before = [r for r, f in zip(rows, frames) if f < g]
            after = [r for r, f in zip(rows, frames) if f >= g]
            if not before or not after:
                continue
            tracks_crossing_gap += 1

            before_matched = [r for r in before if lab[r] >= 0]
            after_matched = [r for r in after if lab[r] >= 0]
            if before_matched and after_matched:
                matched_before_and_after += 1
                pid_before = int(P["id"][lab[before_matched[-1]]])
                pid_after = int(P["id"][lab[after_matched[0]]])
                if pid_before != pid_after:
                    id_switched_across_gap += 1
                else:
                    id_preserved_across_gap += 1

            r_prev = [r for r, f in zip(rows, frames) if f == g - 1]
            r_curr = [r for r, f in zip(rows, frames) if f == g]
            if r_prev and lab[r_prev[0]] >= 0:
                matched_at_g_minus_1 += 1
                if r_curr and lab[r_curr[0]] < 0:
                    immediate_miss_at_g += 1

    return {
        "n_gaps": len(seq["gaps"]),
        "tracks_crossing_gap": tracks_crossing_gap,
        "matched_before_and_after": matched_before_and_after,
        "id_switched_across_gap": id_switched_across_gap,
        "id_preserved_across_gap": id_preserved_across_gap,
        "id_loss_rate": round(id_switched_across_gap / matched_before_and_after, 6)
        if matched_before_and_after
        else None,
        "matched_at_g_minus_1": matched_at_g_minus_1,
        "immediate_miss_at_g": immediate_miss_at_g,
        "immediate_miss_rate": round(immediate_miss_at_g / matched_at_g_minus_1, 6)
        if matched_at_g_minus_1
        else None,
    }


def _v1_vs_v2_comparison(seq_v1: dict, M_v1: dict, seq_v2: dict, M_v2: dict, iou: float) -> dict:
    """Compare v1 vs v2 errors on identical frames and GT labels."""
    lab1, lab2 = M_v1["lab_match"], M_v2["lab_match"]
    miss1 = lab1 < 0
    miss2 = lab2 < 0

    shared_miss = int((miss1 & miss2).sum())
    v2_only_miss = int((~miss1 & miss2).sum())
    v1_only_miss = int((miss1 & ~miss2).sum())
    matched_both = int((~miss1 & ~miss2).sum())

    def _idsw_set(seq: dict, M: dict) -> set[tuple[int, int]]:
        L, P = seq["labels"], seq["preds"]
        lab = M["lab_match"]
        out = set()
        for tid, rows in _track_rows(L).items():
            last = None
            for i in rows:
                if lab[i] >= 0:
                    pid = int(P["id"][lab[i]])
                    if last is not None and pid != last:
                        out.add((tid, int(L["frame"][i])))
                    last = pid
        return out

    idsw1 = _idsw_set(seq_v1, M_v1)
    idsw2 = _idsw_set(seq_v2, M_v2)

    P1, P2 = seq_v1["preds"], seq_v2["preds"]
    prd1, prd2 = M_v1["pred_match"], M_v2["pred_match"]
    n_frames = seq_v2["n_frames"]

    v1_fp_total = int((prd1 < 0).sum())
    v2_fp_total = int((prd2 < 0).sum())
    shared_fp_boxes = 0
    frames_shared_fp = frames_v2_only_fp = frames_v1_only_fp = 0
    for f in range(n_frames):
        i1 = np.flatnonzero((P1["frame"] == f) & (prd1 < 0))
        i2 = np.flatnonzero((P2["frame"] == f) & (prd2 < 0))
        if len(i1) and len(i2):
            frames_shared_fp += 1
            shared_fp_boxes += len(match_boxes(P1["box"][i1], P2["box"][i2], iou))
        elif len(i2):
            frames_v2_only_fp += 1
        elif len(i1):
            frames_v1_only_fp += 1

    return {
        "n_gt": int(len(lab2)),
        "miss": {
            "shared": shared_miss,
            "v2_only": v2_only_miss,
            "v1_only": v1_only_miss,
            "matched_both": matched_both,
        },
        "idsw": {
            "shared": len(idsw1 & idsw2),
            "v2_only": len(idsw2 - idsw1),
            "v1_only": len(idsw1 - idsw2),
        },
        "fp": {
            "v1_total": v1_fp_total,
            "v2_total": v2_fp_total,
            "shared_boxes_iou": shared_fp_boxes,
            "v2_only_boxes": v2_fp_total - shared_fp_boxes,
            "v1_only_boxes": v1_fp_total - shared_fp_boxes,
            "frames_shared_fp": frames_shared_fp,
            "frames_v2_only_fp": frames_v2_only_fp,
            "frames_v1_only_fp": frames_v1_only_fp,
        },
    }


def analyze_temporal(pack: str | Path | None = None, iou: float = 0.3) -> dict:
    """Run full offline temporal analysis across sequence_01..05."""
    seqs_v2 = [load_seq(s, pack=pack, v1=False) for s in SEQS]
    M_v2 = [match_all(seq, iou=iou) for seq in seqs_v2]
    seqs_v1 = [load_seq(s, pack=pack, v1=True) for s in SEQS]
    M_v1 = [match_all(seq, iou=iou) for seq in seqs_v1]

    counts_v2 = [_per_seq_frame_counts(seq, M) for seq, M in zip(seqs_v2, M_v2)]

    gaps_per_seq = {}
    total_gaps = 0
    for seq in seqs_v2:
        gaps_per_seq[seq["name"]] = {"n_frames": seq["n_frames"], "gaps": seq["gaps"], "n_gaps": len(seq["gaps"])}
        total_gaps += len(seq["gaps"])

    gap_windows = {}
    for w in (1, 2, 3):
        masks = [_gap_frame_mask(seq["n_frames"], seq["gaps"], w) for seq in seqs_v2]
        gap_windows[f"pm_{w}"] = {
            "window": w,
            "inside_gap": _rate_block(counts_v2, masks, inside=True),
            "outside_gap": _rate_block(counts_v2, masks, inside=False),
        }

    # Co-occurring failing tracks per frame
    all_failing = np.concatenate([c["failing_tracks"] for c in counts_v2])
    masks_w1 = [_gap_frame_mask(seq["n_frames"], seq["gaps"], 1) for seq in seqs_v2]
    all_w1 = np.concatenate(masks_w1)
    co_occurrence = {
        "total_frames": int(len(all_failing)),
        "frames_0_failing": int((all_failing == 0).sum()),
        "frames_1_failing": int((all_failing == 1).sum()),
        "frames_2plus_failing": int((all_failing >= 2).sum()),
        "frames_3plus_failing": int((all_failing >= 3).sum()),
        "max_failing_tracks_in_frame": int(all_failing.max()) if len(all_failing) else 0,
        "mean_failing_tracks_per_frame": round(float(all_failing.mean()), 4) if len(all_failing) else 0.0,
        "mean_inside_gap_pm1": round(float(all_failing[all_w1].mean()), 4) if all_w1.any() else None,
        "mean_outside_gap_pm1": round(float(all_failing[~all_w1].mean()), 4) if (~all_w1).any() else None,
    }

    # Post-gap ID loss
    post_gap_per_seq = {seq["name"]: _post_gap_id_loss(seq, M) for seq, M in zip(seqs_v2, M_v2)}
    pg_keys = (
        "n_gaps",
        "tracks_crossing_gap",
        "matched_before_and_after",
        "id_switched_across_gap",
        "id_preserved_across_gap",
        "matched_at_g_minus_1",
        "immediate_miss_at_g",
    )
    pg_pooled = {k: sum(v[k] for v in post_gap_per_seq.values()) for k in pg_keys}
    pg_pooled["id_loss_rate"] = (
        round(pg_pooled["id_switched_across_gap"] / pg_pooled["matched_before_and_after"], 6)
        if pg_pooled["matched_before_and_after"]
        else None
    )
    pg_pooled["immediate_miss_rate"] = (
        round(pg_pooled["immediate_miss_at_g"] / pg_pooled["matched_at_g_minus_1"], 6)
        if pg_pooled["matched_at_g_minus_1"]
        else None
    )

    # v1 vs v2
    v1_v2_per_seq = {
        s2["name"]: _v1_vs_v2_comparison(s1, m1, s2, m2, iou)
        for s1, m1, s2, m2 in zip(seqs_v1, M_v1, seqs_v2, M_v2)
    }
    v1_v2_pooled = {
        "n_gt": sum(v["n_gt"] for v in v1_v2_per_seq.values()),
        "miss": {
            k: sum(v["miss"][k] for v in v1_v2_per_seq.values())
            for k in ("shared", "v2_only", "v1_only", "matched_both")
        },
        "idsw": {k: sum(v["idsw"][k] for v in v1_v2_per_seq.values()) for k in ("shared", "v2_only", "v1_only")},
        "fp": {
            k: sum(v["fp"][k] for v in v1_v2_per_seq.values())
            for k in (
                "v1_total",
                "v2_total",
                "shared_boxes_iou",
                "v2_only_boxes",
                "v1_only_boxes",
                "frames_shared_fp",
                "frames_v2_only_fp",
                "frames_v1_only_fp",
            )
        },
    }

    return {
        "iou_threshold": iou,
        "total_gaps": total_gaps,
        "gaps_per_seq": gaps_per_seq,
        "gap_windows": gap_windows,
        "co_occurrence": co_occurrence,
        "post_gap_id_loss": {"pooled": pg_pooled, "per_seq": post_gap_per_seq},
        "v1_vs_v2": {"pooled": v1_v2_pooled, "per_seq": v1_v2_per_seq},
    }


def update_summary_ssot(ssot_path: Path, temporal_summary: dict) -> None:
    """Merge aggregate temporal summary into local/summary_ssot.json."""
    existing = {}
    if ssot_path.is_file():
        existing = json.loads(ssot_path.read_text(encoding="utf-8"))
    existing["temporal_analysis"] = temporal_summary
    ssot_path.parent.mkdir(parents=True, exist_ok=True)
    ssot_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Offline Day 28 temporal & gap error analysis.")
    ap.add_argument("--pack", help="Path to student_pack/ (default: auto-detect or D28_PACK).")
    ap.add_argument("--iou", type=float, default=0.3, help="BEV IoU threshold (default: 0.3).")
    ap.add_argument("--out", default="local/temporal_summary.json", help="Output JSON path.")
    ap.add_argument("--ssot", default="local/summary_ssot.json", help="SSOT JSON path to update.")
    args = ap.parse_args(argv)

    summary = analyze_temporal(pack=args.pack, iou=args.iou)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    update_summary_ssot(Path(args.ssot), summary)

    print(f"Wrote {out_path} and updated {args.ssot} (total_gaps={summary['total_gaps']}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
