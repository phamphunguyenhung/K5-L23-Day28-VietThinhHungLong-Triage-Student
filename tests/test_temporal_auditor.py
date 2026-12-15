# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: agent-09
# @created: 2026-12-15
# @expires: never
"""Unit tests for 3D Temporal Label Quality Auditor using synthetic in-memory data."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

AUDITOR_PATH = ROOT / "src" / "tinh-nang" / "temporal_label_auditor.py"
_spec = importlib.util.spec_from_file_location("temporal_label_auditor", AUDITOR_PATH)
assert _spec is not None and _spec.loader is not None
auditor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(auditor)


def _make_seq(
    frames: list[int],
    track_ids: list[int],
    boxes: list[list[float]],
    support: dict[tuple[str, int, int], tuple[int, float]] | None = None,
    gaps: list[int] | None = None,
    n_frames: int = 10,
    name: str = "synthetic_seq",
) -> dict:
    f_arr = np.array(frames, dtype=int)
    return {
        "name": name,
        "version": "v2",
        "n_frames": n_frames,
        "ts": [i * 100 for i in range(n_frames)],
        "ego": [None if (i == 0 or (gaps and i in gaps)) else np.eye(3) for i in range(n_frames)],
        "gaps": gaps or [],
        "labels": {
            "frame": f_arr,
            "ts": f_arr * 100,
            "id": np.array(track_ids, dtype=int),
            "box": np.array(boxes, dtype=float),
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
        "support": support or {},
        "pred_src": "pred",
    }


def test_detects_size_jump_above_1_3x():
    seq = _make_seq(
        frames=[0, 1, 2],
        track_ids=[1, 1, 1],
        boxes=[
            [10.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0],
            [11.0, 0.0, 0.0, 5.6, 2.0, 1.5, 0.0],  # 1.4x jump > 1.3x
            [12.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0],  # 1.4x jump back
        ],
    )
    report = auditor.audit_sequences([seq])
    size_jumps = [a for a in report["anomalies"] if a["kind"] == "size_jump"]
    assert len(size_jumps) == 2
    assert size_jumps[0]["ratio"] >= 1.39
    assert report["flagged_tracks"] == 1
    assert report["total_boxes_scanned"] == 3


def test_detects_yaw_flip_above_90_deg_and_ignores_small_turn():
    seq = _make_seq(
        frames=[0, 1, 2],
        track_ids=[7, 7, 7],
        boxes=[
            [10.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.1],
            [11.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.3],            # ~11.5 deg (ok)
            [12.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.3 + math.pi],  # 180 deg flip
        ],
    )
    report = auditor.audit_sequences([seq])
    yaw_flips = [a for a in report["anomalies"] if a["kind"] == "yaw_flip"]
    assert len(yaw_flips) == 1
    assert yaw_flips[0]["frame"] == 2
    assert yaw_flips[0]["dyaw_deg"] > 90.0


def test_detects_low_support_below_8_pts_only():
    seq = _make_seq(
        frames=[0, 1, 2],
        track_ids=[3, 3, 3],
        boxes=[
            [10.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0],
            [11.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0],
            [12.0, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0],
        ],
        support={
            ("label", 0, 3): (12, 10.0),  # ok
            ("label", 1, 3): (7, 11.0),   # < 8 pts -> flag
            ("label", 2, 3): (0, 12.0),   # 0 pts -> flag
        },
    )
    report = auditor.audit_sequences([seq])
    low_sup = [a for a in report["anomalies"] if a["kind"] == "low_support"]
    assert [a["frame"] for a in low_sup] == [1, 2]
    assert [a["n_points"] for a in low_sup] == [7, 0]


def test_detects_gap_discontinuity_near_ego_gap():
    seq = _make_seq(
        frames=[1, 2, 5, 6],
        track_ids=[9, 9, 9, 9],
        boxes=[[10.0 + f, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0] for f in [1, 2, 5, 6]],
        gaps=[4],
        n_frames=8,
    )
    report = auditor.audit_sequences([seq])
    gap_anoms = [a for a in report["anomalies"] if a["kind"] == "gap_discontinuity"]
    assert len(gap_anoms) >= 1
    assert any(a["frame"] == 5 for a in gap_anoms)


def test_enforces_30_op_budget_and_dry_run_resolves_anomalies():
    # Create 40 distinct tracks with size jumps and yaw flips (> 30 anomalies)
    frames, tids, boxes = [], [], []
    for t in range(1, 41):
        frames.extend([0, 1, 2])
        tids.extend([t, t, t])
        boxes.extend([
            [10.0, float(t), 0.0, 4.0, 2.0, 1.5, 0.0],
            [11.0, float(t), 0.0, 6.0, 2.0, 1.5, 0.0],       # size jump
            [12.0, float(t), 0.0, 4.0, 2.0, 1.5, math.pi],   # yaw flip
        ])
    seq = _make_seq(frames=frames, track_ids=tids, boxes=boxes, n_frames=5)
    report = auditor.audit_sequences([seq], max_ops=30)

    assert report["runtime_ms"] >= 0.0
    assert report["total_boxes_scanned"] == 120
    assert report["flagged_tracks"] == 40
    assert len(report["repair_candidates"]) == 30
    dry = report["dry_run_validation"]
    assert dry["valid"] is True
    assert dry["ops_planned"] == 30
    assert dry["anomalies_resolved"] > 0

    # Oversized candidate list must be rejected by dry_run_repairs
    bad_dry = auditor.dry_run_repairs([seq], report["repair_candidates"], max_ops=10)
    assert bad_dry["valid"] is False
