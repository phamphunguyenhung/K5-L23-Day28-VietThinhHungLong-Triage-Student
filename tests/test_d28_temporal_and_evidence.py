"""Unit tests for scripts/d28_temporal_analysis.py and scripts/d28_episode_evidence.py."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evalkit.core import SEQS  # noqa: E402
from scripts.d28_episode_evidence import (  # noqa: E402
    EVIDENCE_FIELDS,
    MEMBERS,
    generate_episode_evidence,
)
from scripts.d28_temporal_analysis import analyze_temporal, update_summary_ssot  # noqa: E402


def _write_csv(path: Path, fieldnames: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(fieldnames)
        w.writerows(rows)


def _make_synthetic_pack(root: Path) -> Path:
    pack = root / "student_pack"
    box_cols = ["x", "y", "z", "l", "w", "h", "yaw"]
    lab_cols = ["frame", "timestamp", "track_id", *box_cols, "cls"]
    pred_cols = ["frame", "timestamp", "pred_id", *box_cols, "cls", "score"]
    sup_cols = ["src", "frame", "id", "n_points", "dist"]

    n_frames = 20
    for s_idx, seq in enumerate(SEQS):
        sdir = pack / seq
        sdir.mkdir(parents=True, exist_ok=True)
        ts = [1000 + f * 100 for f in range(n_frames)]
        T = [None if f in (0, 10) else [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]] for f in range(n_frames)]
        (sdir / "ego.json").write_text(json.dumps({"timestamps_ms": ts, "T": T}), encoding="utf-8")

        lab_rows, v2_rows, v1_rows, sup_rows = [], [], [], []
        # Create 10 distinct tracks per sequence so we get >= 40 episodes across 5 sequences
        for t in range(10):
            tid = (s_idx + 1) * 100 + t
            cx = 10.0 + t * 6.0
            cy = 0.0
            for f in range(n_frames):
                lab_rows.append([f, ts[f], tid, cx, cy, 0.0, 4.0, 2.0, 1.5, 0.0, 1])
                sup_rows.append(["label", f, tid, 20, cx])
                # Inject different error patterns:
                # t == 0: v2 misses around gap f in (9, 10, 11), v1 matches
                if t == 0 and f in (9, 10, 11):
                    v1_rows.append([f, ts[f], tid, cx, cy, 0.0, 4.0, 2.0, 1.5, 0.0, 1, 0.9])
                    sup_rows.append(["pred_v1", f, tid, 20, cx])
                    continue
                # t == 1: ID switch in v2 at gap f >= 10
                pid_v2 = tid + (1000 if (t == 1 and f >= 10) else 0)
                # t == 2: class mismatch in v2 at f in (4, 5)
                pcls = 2 if (t == 2 and f in (4, 5)) else 1
                # t == 3: yaw flip in v2 at f == 6
                pyaw = 3.14 if (t == 3 and f == 6) else 0.0
                # t == 4: size jump in v2 at f == 7
                pl = 8.0 if (t == 4 and f == 7) else 4.0
                # t == 6: cls mismatch at f == 15
                if t == 6 and f == 15:
                    pcls = 2
                # t == 7: yaw flip at f == 16
                if t == 7 and f == 16:
                    pyaw = 3.14
                # t == 8: miss at f == 17
                if t == 8 and f == 17:
                    v1_rows.append([f, ts[f], tid, cx, cy, 0.0, 4.0, 2.0, 1.5, 0.0, 1, 0.9])
                    sup_rows.append(["pred_v1", f, tid, 20, cx])
                    continue

                v2_rows.append([f, ts[f], pid_v2, cx, cy, 0.0, pl, 2.0, 1.5, pyaw, pcls, 0.85])
                sup_rows.append(["pred", f, pid_v2, 20, cx])
                v1_rows.append([f, ts[f], tid, cx, cy, 0.0, 4.0, 2.0, 1.5, 0.0, 1, 0.88])
                sup_rows.append(["pred_v1", f, tid, 20, cx])

            # Add an FP track in v2 for f in (12, 13, 14)
            if t == 5:
                fp_id = 9000 + s_idx
                for f in (12, 13, 14):
                    v2_rows.append([f, ts[f], fp_id, 80.0, 10.0, 0.0, 4.0, 2.0, 1.5, 0.0, 1, 0.55])
                    sup_rows.append(["pred", f, fp_id, 5, 80.6])

        _write_csv(sdir / "labels.csv", lab_cols, lab_rows)
        _write_csv(sdir / "predictions.csv", pred_cols, v2_rows)
        _write_csv(sdir / "predictions_v1.csv", pred_cols, v1_rows)
        _write_csv(sdir / "support.csv", sup_cols, sup_rows)

    return pack


def test_temporal_analysis_and_ssot(tmp_path: Path):
    pack = _make_synthetic_pack(tmp_path)
    summary = analyze_temporal(pack=pack, iou=0.3)

    assert summary["total_gaps"] == 5
    for seq in SEQS:
        assert summary["gaps_per_seq"][seq]["gaps"] == [10]

    # Inside +-1 of gap 10 (frames 8, 9, 10, 11) has higher miss rate than outside
    pm1 = summary["gap_windows"]["pm_1"]
    assert pm1["inside_gap"]["miss"]["numerator"] == 15  # 3 frames * 5 seqs
    assert pm1["inside_gap"]["miss"]["denominator"] == 200  # 4 frames * 10 tracks * 5 seqs
    assert pm1["outside_gap"]["miss"]["numerator"] == 5  # t==8 at f==17 * 5 seqs

    # Post-gap ID loss: t==1 switches pred ID across gap 10 in all 5 seqs
    pg = summary["post_gap_id_loss"]["pooled"]
    assert pg["id_switched_across_gap"] == 5
    assert pg["matched_before_and_after"] == 50  # all 10 tracks per seq * 5 seqs

    # v1 vs v2: v2_only miss == 20 (15 around gap + 5 at f==17), shared miss == 0
    v1v2 = summary["v1_vs_v2"]["pooled"]
    assert v1v2["miss"]["v2_only"] == 20
    assert v1v2["miss"]["shared"] == 0
    assert v1v2["fp"]["v2_only_boxes"] == 15

    ssot_path = tmp_path / "local" / "summary_ssot.json"
    ssot_path.parent.mkdir(parents=True, exist_ok=True)
    ssot_path.write_text(json.dumps({"existing_key": 42}), encoding="utf-8")
    update_summary_ssot(ssot_path, summary)
    loaded = json.loads(ssot_path.read_text(encoding="utf-8"))
    assert loaded["existing_key"] == 42
    assert loaded["temporal_analysis"]["total_gaps"] == 5


def test_episode_evidence_and_assignments(tmp_path: Path):
    pack = _make_synthetic_pack(tmp_path)
    sample_out = tmp_path / "ket-qua" / "sample40.json"
    ev_csv = tmp_path / "local" / "sample40_evidence.csv"
    ev_json = tmp_path / "local" / "sample40_evidence.json"
    assign_json = tmp_path / "local" / "triage_assignments.json"

    res = generate_episode_evidence(
        group_code="VIETTHINHHUNGLONG",
        pack=pack,
        iou=0.3,
        sample_out=sample_out,
        evidence_csv=ev_csv,
        evidence_json=ev_json,
        assignments_json=assign_json,
    )
    assert res["n_sampled"] == 40
    sample_data = json.loads(sample_out.read_text(encoding="utf-8"))
    assert sample_data["group_code"] == "VIETTHINHHUNGLONG"
    assert len(sample_data["sample"]) == 40

    ev_data = json.loads(ev_json.read_text(encoding="utf-8"))
    assert len(ev_data["episodes"]) == 40
    for ep in ev_data["episodes"]:
        assert set(EVIDENCE_FIELDS) <= set(ep.keys())

    with open(ev_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert tuple(reader.fieldnames or ()) == EVIDENCE_FIELDS
        rows = list(reader)
        assert len(rows) == 40

    assign_data = json.loads(assign_json.read_text(encoding="utf-8"))
    assert assign_data["n_episodes"] == 40
    all_primary = []
    for m in MEMBERS:
        info = assign_data["members"][m]
        assert info["n_primary"] == 8
        assert info["n_cross_review"] == 5
        assert set(info["primary"]).isdisjoint(set(info["cross_review"]))
        all_primary.extend(info["primary"])
    assert len(set(all_primary)) == 40
