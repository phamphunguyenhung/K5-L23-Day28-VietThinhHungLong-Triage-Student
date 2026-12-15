# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: agent-09
# @created: 2026-12-15
# @expires: never
"""3D Temporal Label Quality Auditor for Day 28.

100% offline, zero network/API calls, reads evalkit.core schema
(labels.csv, support.csv, ego.json).

Detects:
  (a) Sudden size jumps (>1.3x in l/w/h) or yaw flips (>90 deg) along a track
  (b) Low LiDAR support (<8 pts) anomalies
  (c) Track discontinuities near ego data gaps (ego["T"][k] is None)
  (d) Ranks repair candidates within a 30-op budget with dry-run validation
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, _track_rows, find_pack, load_seq, wrap  # noqa: E402

SIZE_RATIO_THRESHOLD = 1.3
YAW_FLIP_DEG_THRESHOLD = 90.0
LOW_SUPPORT_PTS_THRESHOLD = 8
GAP_WINDOW_FRAMES = 2
DEFAULT_MAX_OPS = 30


def _get_support_pts(support: dict[tuple[str, int, int], tuple[int, float]], frame: int, tid: int) -> int | None:
    """Look up LiDAR point count for a GT label box."""
    entry = support.get(("label", frame, tid))
    if entry is None:
        entry = support.get(("gt", frame, tid))
    if entry is None:
        return None
    return int(entry[0])


def _detect_track_anomalies(seq: dict[str, Any]) -> tuple[list[dict[str, Any]], set[int], set[tuple[int, int]]]:
    """Scan one sequence and return (anomalies, flagged_tracks, flagged_frames)."""
    labels = seq["labels"]
    support = seq.get("support", {})
    gaps = set(int(g) for g in seq.get("gaps", []))
    seq_name = str(seq.get("name", "unknown"))

    boxes = np.asarray(labels["box"], dtype=float)
    frames = np.asarray(labels["frame"], dtype=int)
    track_rows = _track_rows(labels)

    anomalies: list[dict[str, Any]] = []
    flagged_tracks: set[int] = set()
    flagged_frames: set[tuple[int, int]] = set()

    for tid, rows in track_rows.items():
        # (b) Low LiDAR support (< 8 pts)
        well_supported_rows: list[int] = []
        for r in rows:
            f = int(frames[r])
            n_pts = _get_support_pts(support, f, tid)
            if n_pts is not None:
                if n_pts < LOW_SUPPORT_PTS_THRESHOLD:
                    flagged_tracks.add(tid)
                    flagged_frames.add((tid, f))
                    anomalies.append({
                        "kind": "low_support",
                        "seq": seq_name,
                        "track_id": tid,
                        "frame": f,
                        "n_points": n_pts,
                        "severity": 80.0 + (LOW_SUPPORT_PTS_THRESHOLD - n_pts) * 5.0,
                        "detail": f"n_points={n_pts} < {LOW_SUPPORT_PTS_THRESHOLD}",
                    })
                else:
                    well_supported_rows.append(r)

        # Reference median size for repair suggestion
        ref_rows = well_supported_rows if well_supported_rows else rows
        med_lwh = np.median(boxes[ref_rows, 3:6], axis=0)

        # (a) Consecutive-frame size jumps (>1.3x) & yaw flips (>90 deg)
        # (c) Track frame discontinuities near ego gaps
        for idx in range(1, len(rows)):
            r_prev, r_curr = rows[idx - 1], rows[idx]
            f_prev, f_curr = int(frames[r_prev]), int(frames[r_curr])

            # Size jump check
            prev_lwh = np.maximum(boxes[r_prev, 3:6], 1e-3)
            curr_lwh = np.maximum(boxes[r_curr, 3:6], 1e-3)
            log_ratios = np.abs(np.log(curr_lwh / prev_lwh))
            max_ratio = float(np.exp(log_ratios.max()))
            if max_ratio > SIZE_RATIO_THRESHOLD:
                flagged_tracks.add(tid)
                flagged_frames.add((tid, f_curr))
                anomalies.append({
                    "kind": "size_jump",
                    "seq": seq_name,
                    "track_id": tid,
                    "frame": f_curr,
                    "prev_frame": f_prev,
                    "ratio": round(max_ratio, 4),
                    "suggested_lwh": [round(float(v), 3) for v in med_lwh],
                    "severity": 100.0 + 20.0 * (max_ratio - SIZE_RATIO_THRESHOLD),
                    "detail": f"size ratio={max_ratio:.2f}x > {SIZE_RATIO_THRESHOLD}x ({f_prev}->{f_curr})",
                })

            # Yaw flip check
            dyaw_deg = abs(math.degrees(float(wrap(boxes[r_curr, 6] - boxes[r_prev, 6]))))
            if dyaw_deg > YAW_FLIP_DEG_THRESHOLD:
                flagged_tracks.add(tid)
                flagged_frames.add((tid, f_curr))
                anomalies.append({
                    "kind": "yaw_flip",
                    "seq": seq_name,
                    "track_id": tid,
                    "frame": f_curr,
                    "prev_frame": f_prev,
                    "dyaw_deg": round(dyaw_deg, 2),
                    "suggested_yaw": round(float(boxes[r_prev, 6]), 4),
                    "severity": 95.0 + 0.1 * (dyaw_deg - YAW_FLIP_DEG_THRESHOLD),
                    "detail": f"yaw jump={dyaw_deg:.1f} deg > {YAW_FLIP_DEG_THRESHOLD} deg ({f_prev}->{f_curr})",
                })

            # Discontinuity near ego data gap
            if f_curr - f_prev > 1 and gaps:
                near = any(
                    (f_prev - GAP_WINDOW_FRAMES) <= g <= (f_curr + GAP_WINDOW_FRAMES)
                    for g in gaps
                )
                if near:
                    flagged_tracks.add(tid)
                    flagged_frames.add((tid, f_curr))
                    anomalies.append({
                        "kind": "gap_discontinuity",
                        "seq": seq_name,
                        "track_id": tid,
                        "frame": f_curr,
                        "prev_frame": f_prev,
                        "severity": 70.0,
                        "detail": f"track gap {f_prev}->{f_curr} near ego gap",
                    })

        # Also check track start/end boundary right on an ego gap
        if gaps and rows:
            f_first, f_last = int(frames[rows[0]]), int(frames[rows[-1]])
            for g in gaps:
                if abs(f_first - g) <= GAP_WINDOW_FRAMES and f_first > 0:
                    flagged_tracks.add(tid)
                    flagged_frames.add((tid, f_first))
                    anomalies.append({
                        "kind": "gap_discontinuity",
                        "seq": seq_name,
                        "track_id": tid,
                        "frame": f_first,
                        "severity": 65.0,
                        "detail": f"track starts at frame {f_first} near ego gap {g}",
                    })
                    break
            for g in gaps:
                if abs(f_last - g) <= GAP_WINDOW_FRAMES and f_last < int(seq.get("n_frames", f_last + 1)) - 1:
                    flagged_tracks.add(tid)
                    flagged_frames.add((tid, f_last))
                    anomalies.append({
                        "kind": "gap_discontinuity",
                        "seq": seq_name,
                        "track_id": tid,
                        "frame": f_last,
                        "severity": 65.0,
                        "detail": f"track ends at frame {f_last} near ego gap {g}",
                    })
                    break

    return anomalies, flagged_tracks, flagged_frames


def build_repair_candidates(anomalies: list[dict[str, Any]], max_ops: int = DEFAULT_MAX_OPS) -> list[dict[str, Any]]:
    """Rank and deduplicate repair operations within the max_ops budget."""
    if max_ops < 0:
        raise ValueError("max_ops must be >= 0")
    seen: set[tuple[str, str, int, int | None]] = set()
    candidates: list[dict[str, Any]] = []

    for a in sorted(anomalies, key=lambda x: float(x["severity"]), reverse=True):
        kind = a["kind"]
        seq_name = a["seq"]
        tid = int(a["track_id"])
        frame = int(a["frame"])

        if kind == "size_jump":
            op = "set_size"
            dedup_key = (op, seq_name, tid, None)
            lwh = a["suggested_lwh"]
            op_row = {"op": op, "seq": seq_name, "track": tid, "a1": lwh[0], "a2": lwh[1], "a3": lwh[2], "a4": ""}
        elif kind == "yaw_flip":
            op = "set_yaw"
            dedup_key = (op, seq_name, tid, frame)
            op_row = {"op": op, "seq": seq_name, "track": tid, "a1": frame, "a2": a["suggested_yaw"], "a3": "", "a4": ""}
        elif kind == "low_support":
            op = "drop_empty" if a["n_points"] == 0 else "review_support"
            dedup_key = (op, seq_name, tid, frame)
            op_row = {"op": op, "seq": seq_name, "track": tid, "a1": frame, "a2": a["n_points"], "a3": "", "a4": ""}
        else:
            op = "review_gap"
            dedup_key = (op, seq_name, tid, frame)
            op_row = {"op": op, "seq": seq_name, "track": tid, "a1": frame, "a2": "", "a3": "", "a4": ""}

        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        candidates.append({
            "priority_score": round(float(a["severity"]), 2),
            "kind": kind,
            "reason": a["detail"],
            **op_row,
        })
        if len(candidates) >= max_ops:
            break

    return candidates


def dry_run_repairs(
    seqs: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    max_ops: int = DEFAULT_MAX_OPS,
) -> dict[str, Any]:
    """Simulate applying candidate repairs on a deep copy and validate box integrity."""
    if len(candidates) > max_ops:
        return {
            "valid": False,
            "reason": f"Candidate count {len(candidates)} exceeds budget {max_ops}",
            "ops_applied": 0,
        }

    seq_map = {str(s["name"]): copy.deepcopy(s) for s in seqs}
    before_count = sum(
        1
        for s in seq_map.values()
        for a in _detect_track_anomalies(s)[0]
        if a["kind"] in ("size_jump", "yaw_flip")
    )

    ops_applied = 0
    for cand in candidates:
        s = seq_map.get(cand["seq"])
        if s is None:
            continue
        labels = s["labels"]
        tid = int(cand["track"])
        op = cand["op"]
        if op == "set_size":
            mask = labels["id"] == tid
            lwh = [float(cand["a1"]), float(cand["a2"]), float(cand["a3"])]
            if any(v <= 0.0 or not math.isfinite(v) for v in lwh):
                return {"valid": False, "reason": f"Invalid dimensions {lwh}", "ops_applied": ops_applied}
            labels["box"][mask, 3:6] = lwh
            ops_applied += 1
        elif op == "set_yaw":
            frame = int(cand["a1"])
            yaw = float(cand["a2"])
            if not math.isfinite(yaw):
                return {"valid": False, "reason": f"Invalid yaw {yaw}", "ops_applied": ops_applied}
            mask = (labels["id"] == tid) & (labels["frame"] == frame)
            labels["box"][mask, 6] = yaw
            ops_applied += 1

    after_count = sum(
        1
        for s in seq_map.values()
        for a in _detect_track_anomalies(s)[0]
        if a["kind"] in ("size_jump", "yaw_flip")
    )
    return {
        "valid": True,
        "ops_budget": max_ops,
        "ops_planned": len(candidates),
        "ops_applied_in_dry_run": ops_applied,
        "geometric_anomalies_before": before_count,
        "geometric_anomalies_after": after_count,
        "anomalies_resolved": before_count - after_count,
    }


def audit_sequences(seqs: list[dict[str, Any]], max_ops: int = DEFAULT_MAX_OPS) -> dict[str, Any]:
    """Run full 3D temporal label quality audit across one or more sequences."""
    t0 = time.perf_counter()
    all_anomalies: list[dict[str, Any]] = []
    total_boxes = 0
    total_tracks = 0
    flagged_track_keys: set[tuple[str, int]] = set()
    flagged_frame_keys: set[tuple[str, int, int]] = set()

    for seq in seqs:
        seq_name = str(seq.get("name", "unknown"))
        labels = seq["labels"]
        total_boxes += int(len(labels["id"]))
        total_tracks += len(set(int(x) for x in labels["id"]))
        anoms, f_tracks, f_frames = _detect_track_anomalies(seq)
        all_anomalies.extend(anoms)
        for tid in f_tracks:
            flagged_track_keys.add((seq_name, tid))
        for tid, frame in f_frames:
            flagged_frame_keys.add((seq_name, tid, frame))

    candidates = build_repair_candidates(all_anomalies, max_ops=max_ops)
    dry_run = dry_run_repairs(seqs, candidates, max_ops=max_ops)
    runtime_ms = (time.perf_counter() - t0) * 1000.0

    counts_by_kind: dict[str, int] = {}
    for a in all_anomalies:
        counts_by_kind[a["kind"]] = counts_by_kind.get(a["kind"], 0) + 1

    return {
        "runtime_ms": round(runtime_ms, 3),
        "total_boxes_scanned": total_boxes,
        "total_tracks_scanned": total_tracks,
        "flagged_tracks": len(flagged_track_keys),
        "flagged_track_frames": len(flagged_frame_keys),
        "total_anomalies": len(all_anomalies),
        "counts_by_kind": counts_by_kind,
        "max_ops_budget": max_ops,
        "repair_candidates": candidates,
        "dry_run_validation": dry_run,
        "anomalies": all_anomalies,
    }


def _build_synthetic_demo_seq() -> dict[str, Any]:
    """Synthetic in-memory sequence for offline verification without student_pack."""
    frames = np.array([0, 1, 2, 3, 5, 6], dtype=int)
    boxes = np.array([
        [10.0, 0.0, 0.0, 4.2, 1.9, 1.5, 0.0],
        [11.0, 0.0, 0.0, 6.5, 1.9, 1.5, 0.0],     # size jump (>1.3x)
        [12.0, 0.0, 0.0, 4.2, 1.9, 1.5, 3.14],    # yaw flip (>90 deg)
        [13.0, 0.0, 0.0, 4.2, 1.9, 1.5, 0.0],
        [15.0, 0.0, 0.0, 4.2, 1.9, 1.5, 0.0],     # gap discontinuity around frame 4
        [16.0, 0.0, 0.0, 4.2, 1.9, 1.5, 0.0],
    ], dtype=float)
    return {
        "name": "synthetic_01",
        "version": "v2",
        "n_frames": 7,
        "ts": [i * 100 for i in range(7)],
        "ego": [None if i in (0, 4) else np.eye(3) for i in range(7)],
        "gaps": [4],
        "labels": {
            "frame": frames,
            "ts": frames * 100,
            "id": np.full(len(frames), 101, dtype=int),
            "box": boxes,
            "cls": np.zeros(len(frames), dtype=int),
        },
        "preds": {
            "frame": np.array([], dtype=int),
            "ts": np.array([], dtype=np.int64),
            "id": np.array([], dtype=int),
            "box": np.zeros((0, 7), dtype=float),
            "cls": np.array([], dtype=int),
            "score": np.array([], dtype=float),
        },
        "support": {
            ("label", 0, 101): (25, 10.0),
            ("label", 1, 101): (22, 11.0),
            ("label", 2, 101): (20, 12.0),
            ("label", 3, 101): (4, 13.0),   # low support (<8 pts)
            ("label", 5, 101): (18, 15.0),
            ("label", 6, 101): (16, 16.0),
        },
        "pred_src": "pred",
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seq", default="all", help="Sequence name (sequence_01..05 or all)")
    ap.add_argument("--pack", help="Path to student_pack/ (or set D28_PACK)")
    ap.add_argument("--max-ops", type=int, default=DEFAULT_MAX_OPS, help="Repair op budget (default 30)")
    ap.add_argument("--out", help="Optional JSON output path")
    ap.add_argument("--demo-synthetic", action="store_true", help="Run on synthetic in-memory sequence")
    args = ap.parse_args(argv)

    if args.demo_synthetic:
        seqs = [_build_synthetic_demo_seq()]
    else:
        try:
            pack_dir = find_pack(args.pack)
        except FileNotFoundError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            print("Hint: pass --demo-synthetic for offline verification without student_pack/.", file=sys.stderr)
            return 2
        seq_names = SEQS if args.seq == "all" else [args.seq]
        seqs = [load_seq(name, pack=pack_dir) for name in seq_names]

    report = audit_sequences(seqs, max_ops=args.max_ops)
    print(
        f"Audit complete in {report['runtime_ms']:.2f} ms | "
        f"boxes={report['total_boxes_scanned']}, tracks={report['total_tracks_scanned']}, "
        f"flagged_tracks={report['flagged_tracks']}, flagged_frames={report['flagged_track_frames']}"
    )
    print(f"Anomalies by kind: {report['counts_by_kind']}")
    print(
        f"Repair budget: {len(report['repair_candidates'])}/{report['max_ops_budget']} ops | "
        f"dry-run valid={report['dry_run_validation']['valid']}, "
        f"resolved={report['dry_run_validation'].get('anomalies_resolved', 0)}"
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Saved audit report -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
