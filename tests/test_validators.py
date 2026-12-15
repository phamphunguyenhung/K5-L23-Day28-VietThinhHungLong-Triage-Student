"""Unit tests for scripts/d28_validate_triage.py and scripts/d28_validate_fixes.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.d28_validate_fixes import main as fixes_main, validate_fixes  # noqa: E402
from scripts.d28_validate_triage import main as triage_main, validate_triage  # noqa: E402


def _write_sample40(path: Path, n: int = 40) -> list[str]:
    eps = [f"01-miss-L{1100 + i}-{i}" for i in range(n)]
    path.write_text(json.dumps(eps), encoding="utf-8")
    return eps


def _write_triage(path: Path, eps: list[str], root_cause: str = "MDL", evidence: str = "pts_med=7, dist=24.5m") -> None:
    rows = [{"ep": ep, "root_cause": root_cause, "evidence": evidence} for ep in eps]
    path.write_text(json.dumps(rows), encoding="utf-8")


# ------------------------------------------------------------ triage validator
def test_validate_triage_pass(tmp_path: Path):
    sample_p = tmp_path / "sample40.json"
    triage_p = tmp_path / "triage.json"
    eps = _write_sample40(sample_p, 40)
    _write_triage(triage_p, eps)
    assert validate_triage(triage_p, sample_p) == []
    assert triage_main(["--triage", str(triage_p), "--sample", str(sample_p)]) == 0


def test_validate_triage_rejects_missing_digit_and_bad_cause(tmp_path: Path):
    sample_p = tmp_path / "sample40.json"
    triage_p = tmp_path / "triage.json"
    eps = _write_sample40(sample_p, 40)
    rows = [{"ep": ep, "root_cause": "MDL", "evidence": "pts_med=5, dist=30m"} for ep in eps]
    rows[0]["evidence"] = "no numbers at all"
    rows[1]["root_cause"] = "UNKNOWN"
    triage_p.write_text(json.dumps(rows), encoding="utf-8")
    errs = validate_triage(triage_p, sample_p)
    assert any("digit" in e for e in errs)
    assert any("root_cause" in e for e in errs)
    assert triage_main(["--triage", str(triage_p), "--sample", str(sample_p)]) == 1


def test_validate_triage_rejects_duplicates_missing_and_extra(tmp_path: Path):
    sample_p = tmp_path / "sample40.json"
    triage_p = tmp_path / "triage.json"
    eps = _write_sample40(sample_p, 40)
    bad_eps = eps[:-1] + [eps[0]]  # duplicate eps[0], missing eps[-1]
    _write_triage(triage_p, bad_eps)
    errs = validate_triage(triage_p, sample_p)
    assert any("duplicate" in e for e in errs)
    assert any("missing" in e for e in errs)


# ------------------------------------------------------------ fixes validator
def test_validate_fixes_pass_all_ops(tmp_path: Path):
    fixes_p = tmp_path / "fixes.csv"
    fixes_p.write_text(
        "\n".join([
            "op,seq,track,a1,a2,a3,a4",
            "delete_label,sequence_01,1101,0,5,,",
            "set_size,sequence_01,1102,4.5,1.9,1.6,",
            "set_yaw,sequence_02,1103,12,1.57,,",
            "set_class,sequence_03,1104,2,,,",
            "merge,sequence_04,1105,1106,,,",
            "split,sequence_05,1107,10,,,",
        ]) + "\n",
        encoding="utf-8",
    )
    res = validate_fixes(fixes_p)
    assert res.errors == []
    assert res.n_rows == 6
    assert fixes_main(["--fixes", str(fixes_p)]) == 0


def test_validate_fixes_rejects_bad_header_and_over_budget(tmp_path: Path):
    fixes_p = tmp_path / "fixes.csv"
    lines = ["op,seq,track,a1,a2,a3"] + [f"set_class,sequence_01,{1100 + i},1,,," for i in range(31)]
    fixes_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    res = validate_fixes(fixes_p)
    assert any("Invalid header" in e for e in res.errors)
    assert any("Too many operations" in e for e in res.errors)
    assert fixes_main(["--fixes", str(fixes_p)]) == 1


def test_validate_fixes_rejects_invalid_params_and_conflicts(tmp_path: Path):
    fixes_p = tmp_path / "fixes.csv"
    fixes_p.write_text(
        "\n".join([
            "op,seq,track,a1,a2,a3,a4",
            "set_size,sequence_01,1101,0,1.9,1.6,",
            "set_yaw,sequence_01,1102,5,nan,,",
            "set_class,sequence_01,1103,6,,,",
            "delete_label,sequence_01,1104,10,5,,",
            "delete_label,sequence_01,1105,2,8,,",
            "delete_label,sequence_01,1105,6,12,,",
            "merge,sequence_02,1106,1106,,,",
            "merge,sequence_02,1107,1108,,,",
            "set_class,sequence_02,1108,1,,,",
        ]) + "\n",
        encoding="utf-8",
    )
    res = validate_fixes(fixes_p)
    assert len(res.errors) >= 7
    assert any("set_size" in e for e in res.errors)
    assert any("set_yaw" in e for e in res.errors)
    assert any("set_class" in e for e in res.errors)
    assert any("invalid range" in e for e in res.errors)
    assert any("overlapping delete range" in e for e in res.errors)
    assert any("itself" in e for e in res.errors)
    assert any("already merged away" in e for e in res.errors)
