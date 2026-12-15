"""Offline unit tests for Day 28 orchestration, report builder, and validator scripts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import d28_build_report
import d28_run_all
import d28_validate_submission


def test_run_all_missing_pack(tmp_path: Path, capsys) -> None:
    rc = d28_run_all.main(["--pack", str(tmp_path / "nonexistent_pack")])
    assert rc == 1
    captured = capsys.readouterr()
    assert "student_pack" in captured.err


def test_build_report_missing_ssot(tmp_path: Path) -> None:
    rc = d28_build_report.build_reports(
        tmp_path / "missing.json",
        tmp_path / "group_report.md",
        tmp_path / "decision.md",
        tmp_path / "present.pdf",
    )
    assert rc == 1


def test_build_report_renders_all_outputs(tmp_path: Path) -> None:
    ssot = {
        "team_name": "VietThinhHungLong",
        "group_code": "VIETTHINHHUNGLONG",
        "metrics": {
            "v1": {"pooled": {"tp": 80, "n_gt": 100, "n_pred": 90, "idsw": 2, "frag": 3}},
            "v2": {"pooled": {"tp": 70, "n_gt": 100, "n_pred": 85, "idsw": 5, "frag": 4}},
        },
        "slices": {
            "rows": [
                {"name": "Xa > 40m", "v1_tp": 20, "v1_gt": 40, "v2_tp": 12, "v2_gt": 40, "note": "Giảm mạnh ở xa"}
            ]
        },
        "temporal": {"sequence_position": "Đầu sequence ổn định.", "ego_gaps": "Có 2 khoảng đứt > 200ms."},
        "triage": {
            "n_classified": 40,
            "counts": {"MDL": 18, "LBL": 10, "SNS": 8, "PRC": 4},
            "evidence_highlights": ["18/40 episode MDL có trung vị >= 12 điểm LiDAR."],
        },
        "fixes": {"n_ops": 12, "lidar_basis": "Kiểm tra trực tiếp cụm điểm LiDAR trên 12 track."},
        "weighted_recall": {
            "weights": {"1": 3.0, "2": 2.0},
            "rationale": "Ưu tiên người đi bộ và xe gần.",
            "v1": {"matched_weight": 150.0, "total_weight": 200.0},
            "v2": {"matched_weight": 130.0, "total_weight": 200.0},
            "comparison_note": "Chênh lệch weighted recall giảm 10.0 điểm phần trăm.",
        },
        "findings": [
            {
                "root_cause": "MDL",
                "evidence": "18/40 episode",
                "recommendation": "Huấn luyện bổ sung mẫu xa > 40m",
                "priority": "Cao",
            }
        ],
        "decision": {
            "overall": "Hold",
            "condition": "Bổ sung kiểm chứng trên lát xa > 40m.",
            "items": [
                {"target": "Mô hình v2", "decision": "Hold", "reason": "Recall giảm 10.0 điểm", "condition": "Kiểm tra lại ngưỡng"}
            ],
        },
    }
    ssot_path = tmp_path / "summary_ssot.json"
    ssot_path.write_text(json.dumps(ssot, ensure_ascii=False), encoding="utf-8")

    gr_path = tmp_path / "group_report.md"
    dec_path = tmp_path / "decision.md"
    pdf_path = tmp_path / "present.pdf"

    rc = d28_build_report.build_reports(ssot_path, gr_path, dec_path, pdf_path)
    assert rc == 0
    assert "80/100" in gr_path.read_text(encoding="utf-8")
    assert "70/100" in gr_path.read_text(encoding="utf-8")
    assert "Hold" in dec_path.read_text(encoding="utf-8")
    assert pdf_path.is_file()
    assert pdf_path.read_bytes().startswith(b"%PDF-")


def _create_valid_repo(tmp_path: Path) -> None:
    (tmp_path / "TEAM.md").write_text("VIETTHINHHUNGLONG\n", encoding="utf-8")
    (tmp_path / "ket-qua").mkdir(parents=True, exist_ok=True)
    (tmp_path / "report" / "team").mkdir(parents=True, exist_ok=True)

    (tmp_path / "ket-qua/metrics_repro.md").write_text("v1: 80/100\nv2: 70/100\n", encoding="utf-8")
    (tmp_path / "ket-qua/slices.md").write_text("slice 1: 10/20\n", encoding="utf-8")
    (tmp_path / "report/team/group_report.md").write_text("Báo cáo hoàn chỉnh.\n", encoding="utf-8")
    (tmp_path / "ket-qua/decision.md").write_text("Hold\n", encoding="utf-8")
    (tmp_path / "ket-qua/present.pdf").write_bytes(b"%PDF-1.4\n" + b"0" * 200)

    eps = [f"01-miss-L{i}-1" for i in range(40)]
    (tmp_path / "ket-qua/sample40.json").write_text(
        json.dumps({"group_code": "VIETTHINHHUNGLONG", "sample": eps}), encoding="utf-8"
    )
    triage = [{"ep": ep, "root_cause": "MDL", "evidence": "trung vị 12 điểm LiDAR"} for ep in eps]
    (tmp_path / "ket-qua/triage.json").write_text(json.dumps(triage, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "ket-qua/fixes.csv").write_text(
        "op,seq,track,a1,a2,a3,a4\nset_size,sequence_01,101,4.5,1.9,1.6,\n", encoding="utf-8"
    )
    for rel in d28_validate_submission.EXPECTED_MEMBER_REPORTS:
        (tmp_path / rel).write_text("Đã hoàn thành phần việc và kiểm chứng 40/40.\n", encoding="utf-8")


def test_validate_submission_final_pass(tmp_path: Path) -> None:
    _create_valid_repo(tmp_path)
    errors, warnings = d28_validate_submission.validate_submission(tmp_path, mode="final")
    assert errors == []
    assert warnings == []


def test_validate_submission_rejects_placeholders_and_bad_triage(tmp_path: Path) -> None:
    _create_valid_repo(tmp_path)
    member_file = tmp_path / d28_validate_submission.EXPECTED_MEMBER_REPORTS[0]
    member_file.write_text("[PENDING_MEMBER_CONFIRMATION]\n", encoding="utf-8")

    # Draft mode warns on placeholder, final mode fails
    errs_draft, warns_draft = d28_validate_submission.validate_submission(tmp_path, mode="draft")
    assert errs_draft == []
    assert len(warns_draft) == 1

    errs_final, _ = d28_validate_submission.validate_submission(tmp_path, mode="final")
    assert any("PENDING_MEMBER_CONFIRMATION" in e for e in errs_final)

    # Bad fixes count (>30)
    rows = ["op,seq,track,a1,a2,a3,a4"] + [f"set_size,sequence_01,{i},4,2,1," for i in range(31)]
    (tmp_path / "ket-qua/fixes.csv").write_text("\n".join(rows), encoding="utf-8")
    errs_fix, _ = d28_validate_submission.validate_submission(tmp_path, mode="final")
    assert any("30" in e for e in errs_fix)
