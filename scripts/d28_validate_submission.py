#!/usr/bin/env python3
"""Validate Day 28 submission artifacts (T1-T6), schemas, git hygiene, and placeholders.

100% offline, zero network calls.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = {
    "T1": ["TEAM.md"],
    "T2": ["ket-qua/metrics_repro.md"],
    "T3": ["ket-qua/slices.md"],
    "T4": ["ket-qua/triage.json", "ket-qua/sample40.json"],
    "T5": ["ket-qua/fixes.csv"],
    "T6": ["report/team/group_report.md", "ket-qua/decision.md", "ket-qua/present.pdf"],
}

EXPECTED_MEMBER_REPORTS = [
    "report/team/2A202603247_TranThanhHung.md",
    "report/team/2A202604040_BuiVanThinh.md",
    "report/team/2A202604045_NguyenXuanViet.md",
    "report/team/2A202604058_TranNguyenPhiLong.md",
    "report/team/2A202604062_PhamPhuNguyenHung.md",
]

VALID_ROOT_CAUSES = {"LBL", "MDL", "SNS", "PRC"}
VALID_FIX_OPS = {"delete_label", "set_size", "set_yaw", "set_class", "merge", "split"}
VALID_SEQS = {f"sequence_0{i}" for i in range(1, 6)}
FIXES_HEADER = ["op", "seq", "track", "a1", "a2", "a3", "a4"]

PLACEHOLDER_PATTERNS = (
    "[PENDING_MEMBER_CONFIRMATION]",
    "MÃ_EPISODE_TRONG_MẪU",
    "sequence_0N",
    "<tên>",
    "TODO",
    "TBD",
)

RESTRICTED_PREFIXES = ("student_pack/", ".work/", "local/", "data/", "gold/")
RESTRICTED_SUFFIXES = (".bin", ".pcd")
RESTRICTED_BASENAMES = {"triage_data.js", "bev_points.js", "bev_points.json"}


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def _is_restricted_path(rel_posix: str) -> bool:
    p = rel_posix.strip().replace("\\", "/")
    if any(p.startswith(pref) for pref in RESTRICTED_PREFIXES):
        return True
    name = Path(p).name
    if name in RESTRICTED_BASENAMES:
        return True
    if any(name.endswith(suf) for suf in RESTRICTED_SUFFIXES):
        return True
    return False


def check_git_restricted(root: Path) -> list[str]:
    errors: list[str] = []
    if not (root / ".git").exists():
        return errors
    for cmd in (["git", "diff", "--cached", "--name-only"], ["git", "ls-files"]):
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            continue
        for line in proc.stdout.splitlines():
            rel = line.strip()
            if rel and _is_restricted_path(rel):
                errors.append(f"Phát hiện tệp cấm trong Git ({' '.join(cmd)}): {rel}")
    return sorted(set(errors))


def validate_sample40(path: Path) -> tuple[list[str], set[str]]:
    errors: list[str] = []
    eps: set[str] = set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{path.name}: lỗi đọc JSON ({exc})"], eps

    sample_list = data.get("sample")
    if not isinstance(sample_list, list):
        return [f"{path.name}: thiếu trường 'sample' dạng list"], eps
    if len(sample_list) != 40:
        errors.append(f"{path.name}: cần đúng 40 episode, hiện có {len(sample_list)}")
    if len(set(sample_list)) != len(sample_list):
        errors.append(f"{path.name}: có episode bị trùng trong 'sample'")
    eps = {str(x) for x in sample_list}
    return errors, eps


def validate_triage(path: Path, sample_eps: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{path.name}: lỗi đọc JSON ({exc})"]

    if not isinstance(data, list):
        return [f"{path.name}: gốc JSON phải là list"]
    if len(data) != 40:
        errors.append(f"{path.name}: cần đúng 40 mục triage, hiện có {len(data)}")

    seen: set[str] = set()
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            errors.append(f"{path.name}[{idx}]: phần tử phải là dict")
            continue
        ep = str(item.get("ep", "")).strip()
        rc = str(item.get("root_cause", "")).strip()
        ev = str(item.get("evidence", "")).strip()
        if not ep:
            errors.append(f"{path.name}[{idx}]: thiếu 'ep'")
        elif ep in seen:
            errors.append(f"{path.name}[{idx}]: trùng mã episode '{ep}'")
        seen.add(ep)

        if rc not in VALID_ROOT_CAUSES:
            errors.append(f"{path.name}[{idx}] ({ep}): root_cause '{rc}' không hợp lệ (chọn {sorted(VALID_ROOT_CAUSES)})")
        if not ev or not re.search(r"\d", ev):
            errors.append(f"{path.name}[{idx}] ({ep}): evidence phải có ít nhất một con số")

    if sample_eps and len(sample_eps) == 40 and seen != sample_eps:
        missing = sorted(sample_eps - seen)
        extra = sorted(seen - sample_eps)
        if missing:
            errors.append(f"{path.name}: thiếu {len(missing)} episode so với sample40.json (vd: {missing[:3]})")
        if extra:
            errors.append(f"{path.name}: thừa {len(extra)} episode không có trong sample40.json (vd: {extra[:3]})")
    return errors


def validate_fixes(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            rows = list(reader)
    except OSError as exc:
        return [f"{path.name}: lỗi đọc CSV ({exc})"]

    if not rows:
        return [f"{path.name}: tệp rỗng"]
    if rows[0] != FIXES_HEADER:
        errors.append(f"{path.name}: header phải là {FIXES_HEADER}, hiện là {rows[0]}")
    data_rows = [r for r in rows[1:] if any(cell.strip() for cell in r)]
    if len(data_rows) > 30:
        errors.append(f"{path.name}: vượt quá 30 thao tác (hiện có {len(data_rows)})")

    for idx, r in enumerate(data_rows, start=2):
        if len(r) != 7:
            errors.append(f"{path.name} dòng {idx}: cần đủ 7 cột, hiện có {len(r)}")
            continue
        op, seq, track = r[0].strip(), r[1].strip(), r[2].strip()
        if op not in VALID_FIX_OPS:
            errors.append(f"{path.name} dòng {idx}: op '{op}' không hợp lệ")
        if seq not in VALID_SEQS:
            errors.append(f"{path.name} dòng {idx}: seq '{seq}' không hợp lệ")
        if not track:
            errors.append(f"{path.name} dòng {idx}: thiếu track ID")
    return errors


def validate_submission(root: Path, mode: str = "final") -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    def report_issue(msg: str, is_draft_ok: bool = False) -> None:
        if mode == "draft" and is_draft_ok:
            warnings.append(msg)
        else:
            errors.append(msg)

    # 1. Check required T1-T6 files
    for stage, rels in REQUIRED_FILES.items():
        for rel in rels:
            p = root / rel
            if not p.is_file():
                report_issue(f"[{stage}] Thiếu tệp bắt buộc: {rel}", is_draft_ok=(stage != "T1"))

    # 2. Check 5 member reports
    for rel in EXPECTED_MEMBER_REPORTS:
        if not (root / rel).is_file():
            report_issue(f"[T6] Thiếu báo cáo cá nhân: {rel}", is_draft_ok=False)

    # 3. Validate sample40.json & triage.json
    sample_eps: set[str] | None = None
    sample_path = root / "ket-qua/sample40.json"
    if sample_path.is_file():
        s_errs, sample_eps = validate_sample40(sample_path)
        errors.extend(s_errs)

    triage_path = root / "ket-qua/triage.json"
    if triage_path.is_file():
        errors.extend(validate_triage(triage_path, sample_eps))

    # 4. Validate fixes.csv
    fixes_path = root / "ket-qua/fixes.csv"
    if fixes_path.is_file():
        errors.extend(validate_fixes(fixes_path))

    # 5. Validate present.pdf non-empty PDF
    pdf_path = root / "ket-qua/present.pdf"
    if pdf_path.is_file():
        raw = pdf_path.read_bytes()
        if len(raw) < 100 or not raw.startswith(b"%PDF-"):
            errors.append("ket-qua/present.pdf: không phải tệp PDF hợp lệ hoặc bị rỗng")

    # 6. Check restricted files in Git
    errors.extend(check_git_restricted(root))

    # 7. Check placeholders
    text_targets = [
        "TEAM.md",
        "ket-qua/metrics_repro.md",
        "ket-qua/slices.md",
        "ket-qua/triage.json",
        "ket-qua/fixes.csv",
        "report/team/group_report.md",
        "ket-qua/decision.md",
        *EXPECTED_MEMBER_REPORTS,
    ]
    for rel in text_targets:
        p = root / rel
        if not p.is_file():
            continue
        content = p.read_text(encoding="utf-8", errors="replace")
        for pat in PLACEHOLDER_PATTERNS:
            if pat in content:
                report_issue(f"Còn placeholder '{pat}' trong {rel}", is_draft_ok=True)

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Kiểm tra toàn vẹn hồ sơ nộp bài Day 28.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Thư mục gốc repo nhóm.")
    parser.add_argument(
        "--mode",
        choices=("draft", "final"),
        default="final",
        help="draft = cho phép thiếu tệp T2-T6/placeholder; final = kiểm tra nghiêm ngặt trước khi tag nop-d28.",
    )
    args = parser.parse_args(argv)

    errors, warnings = validate_submission(args.root, mode=args.mode)
    for w in warnings:
        print(f"[WARN] {w}")
    for e in errors:
        print(f"[FAIL] {e}", file=sys.stderr)

    if errors:
        print(f"Thất bại: {len(errors)} lỗi, {len(warnings)} cảnh báo.", file=sys.stderr)
        return 1

    print(f"Hợp lệ ({args.mode}): 0 lỗi, {len(warnings)} cảnh báo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
