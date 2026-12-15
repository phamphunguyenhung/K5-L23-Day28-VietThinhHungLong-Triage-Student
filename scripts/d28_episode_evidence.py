#!/usr/bin/env python3
"""Offline episode evidence & triage assignment toolkit (Day 28).

Uses evalkit.core and evalkit.episodes strictly offline (zero network/API calls,
zero hardcoded VinFast metrics).

Outputs:
1. ket-qua/sample40.json (matching `python -m evalkit --sample <GROUP_CODE>`).
2. local/sample40_evidence.csv and local/sample40_evidence.json (for local inspection only).
3. local/triage_assignments.json (even split across P1..P5 + 5 cross-reviews per member).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evalkit.core import SEQS, _track_rows, iou_bev, load_seq, match_all  # noqa: E402
from evalkit.episodes import build_episodes, sample  # noqa: E402

DEFAULT_GROUP_CODE = "VIETTHINHHUNGLONG"
MEMBERS = ("P1", "P2", "P3", "P4", "P5")
EVIDENCE_FIELDS = (
    "ep",
    "seq",
    "type",
    "side",
    "track",
    "f0",
    "f1",
    "n_frames",
    "cls",
    "track_len",
    "pts_med",
    "pts_min",
    "dist",
    "near_gap",
    "co_eps",
    "speed",
    "score",
    "iou",
    "other_ids",
    "lab_size_jump",
    "lab_yaw_jump",
    "v1_match_rate",
)


def _compute_v1_match_rate(
    ep: dict,
    seq_v2: dict,
    seq_v1: dict,
    M_v1: dict,
    lab_tracks_v1: dict[int, list[int]],
    pred_tracks_v2: dict[int, list[int]],
    iou: float,
) -> float | None:
    """Compute fraction of frames in [f0, f1] where v1 matched (L-side) or overlapped (P-side)."""
    f0, f1, tid = ep["f0"], ep["f1"], ep["track"]
    if ep["side"] == "L":
        L1 = seq_v1["labels"]
        rows = [r for r in lab_tracks_v1.get(tid, ()) if f0 <= int(L1["frame"][r]) <= f1]
        if not rows:
            return None
        return round(float(np.mean(M_v1["lab_match"][rows] >= 0)), 3)

    # P-side (v2 prediction track): check if v1 produced a box at IoU >= iou on each frame
    P2, P1 = seq_v2["preds"], seq_v1["preds"]
    rows = [r for r in pred_tracks_v2.get(tid, ()) if f0 <= int(P2["frame"][r]) <= f1]
    if not rows:
        return None
    hits = 0
    for r in rows:
        f = int(P2["frame"][r])
        box2 = P2["box"][r]
        p1_rows = np.flatnonzero(P1["frame"] == f)
        if any(iou_bev(box2, P1["box"][j]) >= iou for j in p1_rows):
            hits += 1
    return round(hits / len(rows), 3)


def _build_assignments(picked: list[dict], cross_n: int = 5) -> dict:
    """Split episodes evenly across P1..P5 with cross-review assignments."""
    primary: dict[str, list[str]] = {m: [] for m in MEMBERS}
    for idx, ep in enumerate(picked):
        primary[MEMBERS[idx % len(MEMBERS)]].append(ep["ep"])

    cross_review: dict[str, list[str]] = {m: [] for m in MEMBERS}
    n_members = len(MEMBERS)
    for m_idx, member in enumerate(MEMBERS):
        candidates: list[str] = []
        max_len = max((len(primary[m]) for m in MEMBERS), default=0)
        for slot in range(max_len):
            for offset in range(1, n_members):
                other = MEMBERS[(m_idx + offset) % n_members]
                if slot < len(primary[other]):
                    candidates.append(primary[other][slot])
        cross_review[member] = candidates[:cross_n]

    by_episode: dict[str, dict] = {}
    for m in MEMBERS:
        for ep_id in primary[m]:
            by_episode[ep_id] = {"primary": m, "cross_reviewers": []}
    for m in MEMBERS:
        for ep_id in cross_review[m]:
            if ep_id in by_episode:
                by_episode[ep_id]["cross_reviewers"].append(m)

    return {
        "n_episodes": len(picked),
        "members": {
            m: {
                "primary": primary[m],
                "n_primary": len(primary[m]),
                "cross_review": cross_review[m],
                "n_cross_review": len(cross_review[m]),
            }
            for m in MEMBERS
        },
        "by_episode": by_episode,
    }


def generate_episode_evidence(
    group_code: str = DEFAULT_GROUP_CODE,
    pack: str | Path | None = None,
    iou: float = 0.3,
    sample_out: str | Path = "ket-qua/sample40.json",
    evidence_csv: str | Path = "local/sample40_evidence.csv",
    evidence_json: str | Path = "local/sample40_evidence.json",
    assignments_json: str | Path = "local/triage_assignments.json",
) -> dict:
    """Run build_episodes + sample and write sample40.json + local evidence & assignments."""
    code = group_code.strip().upper()
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,24}", code):
        raise ValueError("group_code must match [A-Za-z0-9_-]{2,24}")

    seqs_v2 = {}
    eps_all: list[dict] = []
    for s in SEQS:
        seq = load_seq(s, pack=pack, v1=False)
        seqs_v2[s] = seq
        eps_all.extend(build_episodes(seq, match_all(seq, iou=iou)))

    picked = sample(eps_all, code)

    # Write ket-qua/sample40.json (official deliverable schema)
    sample_payload = {
        "group_code": code,
        "version": "v2",
        "iou": iou,
        "n_episodes_total": len(eps_all),
        "sample": [e["ep"] for e in picked],
    }
    sample_path = Path(sample_out)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    sample_path.write_text(json.dumps(sample_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Load v1 sequences only for sequences present in picked (or all) to compute v1_match_rate
    v1_cache = {}
    pred_tracks_v2 = {s: _track_rows(seqs_v2[s]["preds"]) for s in SEQS}
    for s in {e["seq"] for e in picked}:
        sv1 = load_seq(s, pack=pack, v1=True)
        mv1 = match_all(sv1, iou=iou)
        v1_cache[s] = (sv1, mv1, _track_rows(sv1["labels"]))

    evidence_rows: list[dict] = []
    for ep in picked:
        sv1, mv1, lt1 = v1_cache[ep["seq"]]
        v1_rate = _compute_v1_match_rate(
            ep, seqs_v2[ep["seq"]], sv1, mv1, lt1, pred_tracks_v2[ep["seq"]], iou=iou
        )
        row = {k: ep.get(k) for k in EVIDENCE_FIELDS if k != "v1_match_rate"}
        row["v1_match_rate"] = v1_rate
        evidence_rows.append(row)

    # Write local/sample40_evidence.json
    ev_json_path = Path(evidence_json)
    ev_json_path.parent.mkdir(parents=True, exist_ok=True)
    ev_json_path.write_text(
        json.dumps({"group_code": code, "iou": iou, "episodes": evidence_rows}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Write local/sample40_evidence.csv
    ev_csv_path = Path(evidence_csv)
    ev_csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(ev_csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(EVIDENCE_FIELDS))
        writer.writeheader()
        for row in evidence_rows:
            csv_row = dict(row)
            csv_row["other_ids"] = json.dumps(csv_row["other_ids"])
            writer.writerow(csv_row)

    # Write local/triage_assignments.json
    assignments = _build_assignments(picked, cross_n=5)
    assign_path = Path(assignments_json)
    assign_path.parent.mkdir(parents=True, exist_ok=True)
    assign_path.write_text(json.dumps(assignments, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "group_code": code,
        "n_episodes_total": len(eps_all),
        "n_sampled": len(picked),
        "sample_out": str(sample_path),
        "evidence_csv": str(ev_csv_path),
        "evidence_json": str(ev_json_path),
        "assignments_json": str(assign_path),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Offline Day 28 episode evidence & triage assignment toolkit.")
    ap.add_argument("--group-code", default=DEFAULT_GROUP_CODE, help=f"Group code (default: {DEFAULT_GROUP_CODE}).")
    ap.add_argument("--pack", help="Path to student_pack/ (default: auto-detect or D28_PACK).")
    ap.add_argument("--iou", type=float, default=0.3, help="BEV IoU threshold (default: 0.3).")
    ap.add_argument("--sample-out", default="ket-qua/sample40.json", help="Output path for sample40.json.")
    ap.add_argument("--evidence-csv", default="local/sample40_evidence.csv", help="Output path for evidence CSV.")
    ap.add_argument("--evidence-json", default="local/sample40_evidence.json", help="Output path for evidence JSON.")
    ap.add_argument(
        "--assignments-json", default="local/triage_assignments.json", help="Output path for triage assignments JSON."
    )
    args = ap.parse_args(argv)

    res = generate_episode_evidence(
        group_code=args.group_code,
        pack=args.pack,
        iou=args.iou,
        sample_out=args.sample_out,
        evidence_csv=args.evidence_csv,
        evidence_json=args.evidence_json,
        assignments_json=args.assignments_json,
    )
    print(
        f"Wrote {res['sample_out']} ({res['n_sampled']}/{res['n_episodes_total']} episodes), "
        f"{res['evidence_csv']}, {res['evidence_json']}, {res['assignments_json']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
