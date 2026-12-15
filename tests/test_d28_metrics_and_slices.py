"""Unit tests cho scripts/d28_reproduce_metrics.py và scripts/d28_slice_analysis.py (dữ liệu giả lập)."""
import csv
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS  # noqa: E402
from scripts import d28_reproduce_metrics, d28_slice_analysis  # noqa: E402


def _write_csv(path: Path, header: list[str], rows: list[list]):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def _make_synthetic_pack(tmp_path: Path, with_report: bool = True) -> Path:
    pack = tmp_path / "mock_pack"
    pack.mkdir()
    n_frames = 60
    ts = [i * 100 for i in range(n_frames)]

    for seq_idx, seq_name in enumerate(SEQS):
        sdir = pack / seq_name
        sdir.mkdir()
        # Đặt khoảng đứt dữ liệu ở frame 25 cho sequence_01
        T_list = [None if (i == 0 or (seq_idx == 0 and i == 25)) else [[1, 0, 0], [0, 1, 0]] for i in range(n_frames)]
        (sdir / "ego.json").write_text(
            json.dumps({"timestamps_ms": ts, "T": T_list}),
            encoding="utf-8",
        )

        lab_rows = []
        v1_rows = []
        v2_rows = []
        sup_rows = []

        # Tạo 35 hộp nhãn trên các frame đầu/giữa/cuối để có cả lát >= 30 và lát < 30
        frames_to_use = [2, 10, 18, 24, 26, 30, 35, 42, 50, 55]
        tid_counter = 100 * (seq_idx + 1)
        for k, f in enumerate(frames_to_use):
            for sub in range(4 if k < 8 else 2):
                tid = tid_counter + sub
                cls_id = (sub % 5) + 1
                # Đa dạng khoảng cách: 5m, 15m, 25m, 45m
                dist_x = [5.0, 15.0, 25.0, 45.0][sub % 4]
                n_pts = [4, 12, 30, 25][sub % 4]
                lab_rows.append([f, ts[f], tid, dist_x, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0, cls_id])
                sup_rows.append(["label", f, tid, n_pts, dist_x])

                # v1 khớp hầu hết (trừ cls 5 ở xa)
                if not (cls_id == 5 and dist_x > 40):
                    v1_rows.append([f, ts[f], 900 + sub, dist_x, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0, cls_id, 0.9])
                    sup_rows.append(["pred_v1", f, 900 + sub, n_pts, dist_x])

                # v2 bỏ sót nhiều hơn ở dist 25m (sub == 2) và đổi pred_id ở frame 35
                if sub != 2 and not (cls_id == 5 and dist_x > 40):
                    pid = 800 + sub + (10 if f >= 35 else 0)
                    # lệch x=1.6 để iou=0.429 (>= 0.3 nhưng < 0.5) ở sub == 1
                    dx = 1.6 if sub == 1 else 0.0
                    v2_rows.append([f, ts[f], pid, dist_x + dx, 0.0, 0.0, 4.0, 2.0, 1.5, 0.0, cls_id, 0.85])
                    sup_rows.append(["pred", f, pid, n_pts, dist_x + dx])

        _write_csv(
            sdir / "labels.csv",
            ["frame", "timestamp", "track_id", "x", "y", "z", "l", "w", "h", "yaw", "cls"],
            lab_rows,
        )
        _write_csv(
            sdir / "predictions_v1.csv",
            ["frame", "timestamp", "pred_id", "x", "y", "z", "l", "w", "h", "yaw", "cls", "score"],
            v1_rows,
        )
        _write_csv(
            sdir / "predictions.csv",
            ["frame", "timestamp", "pred_id", "x", "y", "z", "l", "w", "h", "yaw", "cls", "score"],
            v2_rows,
        )
        _write_csv(
            sdir / "support.csv",
            ["src", "frame", "id", "n_points", "dist"],
            sup_rows,
        )

    if with_report:
        rep = {
            "versions": {
                "v1": {"pooled": {"recall": 0.95, "precision": 0.98, "idsw": 0, "frag": 2}},
                "v2": {"pooled": {"recall": 0.70, "precision": 0.95, "idsw": 5, "frag": 8}},
            }
        }
        (pack / "model_report.json").write_text(json.dumps(rep), encoding="utf-8")

    return pack


def test_reproduce_metrics_end_to_end(tmp_path):
    pack = _make_synthetic_pack(tmp_path, with_report=True)
    out_md = tmp_path / "ket-qua" / "metrics_repro.md"
    ssot = tmp_path / "local" / "summary_ssot.json"

    rc = d28_reproduce_metrics.main([
        "--pack", str(pack),
        "--out", str(out_md),
        "--ssot", str(ssot),
        "--team", "TEST",
    ])
    assert rc == 0
    assert out_md.is_file()
    text = out_md.read_text(encoding="utf-8")
    assert "# Tái lập số liệu — Nhóm TEST" in text
    assert "## Gộp 5 sequence" in text
    assert "## Theo sequence (v1)" in text
    assert "## Theo sequence (v2)" in text
    assert "IoU=0,5" in text
    assert "consecutive-idsw" in text

    data = json.loads(ssot.read_text(encoding="utf-8"))
    assert "metrics_repro" in data
    mr = data["metrics_repro"]
    assert mr["iou_0_3"]["v1"]["pooled"]["n_gt"] > 0
    assert mr["iou_0_5"]["v2"]["pooled"]["tp"] < mr["iou_0_3"]["v2"]["pooled"]["tp"]
    assert "abs_delta" in mr["deltas"]["v1"]["recall"]
    assert "rel_delta" in mr["deltas"]["v1"]["recall"]


def test_reproduce_metrics_fallback_baseline_and_missing_pack(tmp_path):
    pack = _make_synthetic_pack(tmp_path, with_report=False)
    out_md = tmp_path / "m.md"
    ssot = tmp_path / "s.json"
    rc = d28_reproduce_metrics.main(["--pack", str(pack), "--out", str(out_md), "--ssot", str(ssot)])
    assert rc == 0
    data = json.loads(ssot.read_text(encoding="utf-8"))
    assert data["metrics_repro"]["baseline_source"] == "published_baseline"

    missing_rc = d28_reproduce_metrics.main(["--pack", str(tmp_path / "nope")])
    assert missing_rc != 0


def test_slice_analysis_end_to_end_and_preserves_ssot(tmp_path):
    pack = _make_synthetic_pack(tmp_path, with_report=True)
    out_metrics = tmp_path / "ket-qua" / "metrics_repro.md"
    out_slices = tmp_path / "ket-qua" / "slices.md"
    ssot = tmp_path / "local" / "summary_ssot.json"

    assert d28_reproduce_metrics.main(["--pack", str(pack), "--out", str(out_metrics), "--ssot", str(ssot)]) == 0
    rc = d28_slice_analysis.main([
        "--pack", str(pack),
        "--out", str(out_slices),
        "--ssot", str(ssot),
        "--team", "TEST",
    ])
    assert rc == 0
    assert out_slices.is_file()
    text = out_slices.read_text(encoding="utf-8")
    assert "# Cắt lát — Nhóm TEST" in text
    assert "(ít mẫu: n<30)" in text
    assert "## Lát nào suy giảm nhiều nhất từ v1 sang v2?" in text
    assert "## Lát nào có recall thấp ở cả hai bản" in text
    assert "## Lát có hỗ trợ LiDAR cao" in text
    assert "## Lát làm thay đổi kết luận" in text

    data = json.loads(ssot.read_text(encoding="utf-8"))
    # Phải giữ nguyên metrics_repro khi cập nhật slices
    assert "metrics_repro" in data
    assert "slices" in data
    hl = data["slices"]["highlights"]
    assert hl["largest_regression"] is not None
    assert hl["low_both_versions"] is not None
    assert hl["high_support"] == "pts_gt_20"
    assert hl["conclusion_changing"] is not None

    keys = {s["key"] for s in data["slices"]["slices"]}
    for expected in (
        "dist_0_10", "dist_10_20", "dist_20_40", "dist_gt_40",
        "cls_1", "cls_2", "cls_3", "cls_4", "cls_5",
        "pts_lt_8", "pts_8_20", "pts_gt_20",
        "near_gap", "far_gap",
        "sequence_01", "sequence_05",
        "pos_start", "pos_mid", "pos_end",
    ):
        assert expected in keys

    missing_rc = d28_slice_analysis.main(["--pack", str(tmp_path / "nope")])
    assert missing_rc != 0
