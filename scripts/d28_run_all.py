#!/usr/bin/env python3
"""Day 28 offline pipeline entrypoint.

Runs the full analysis and report generation sequence when student_pack is present:
  1. d28_reproduce_metrics.py
  2. d28_slice_analysis.py
  3. d28_temporal_analysis.py
  4. d28_episode_evidence.py
  5. d28_weighted_recall.py
  6. d28_build_report.py

Exits cleanly with a clear message if student_pack is missing.
100% offline, zero network calls.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = Path(__file__).resolve().parent

PIPELINE_SCRIPTS = (
    "d28_reproduce_metrics.py",
    "d28_slice_analysis.py",
    "d28_temporal_analysis.py",
    "d28_episode_evidence.py",
    "d28_weighted_recall.py",
    "d28_build_report.py",
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def resolve_pack(pack_arg: str | None) -> Path:
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from evalkit import find_pack

    return find_pack(pack_arg)


def run_pipeline(
    pack_path: Path,
    group_code: str = "VIETTHINHHUNGLONG",
    scripts_dir: Path = SCRIPTS_DIR,
    root_dir: Path = ROOT,
) -> int:
    missing_scripts = [name for name in PIPELINE_SCRIPTS if not (scripts_dir / name).is_file()]
    if missing_scripts:
        print(
            "Thiếu script trong pipeline: " + ", ".join(missing_scripts),
            file=sys.stderr,
        )
        return 1

    env = os.environ.copy()
    env["D28_PACK"] = str(pack_path)
    env["D28_GROUP_CODE"] = group_code
    env["PYTHONUTF8"] = "1"

    total = len(PIPELINE_SCRIPTS)
    for idx, name in enumerate(PIPELINE_SCRIPTS, start=1):
        script_path = scripts_dir / name
        print(f"[{idx}/{total}] Chạy {name}...")
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(root_dir),
            env=env,
        )
        if proc.returncode != 0:
            print(f"Lỗi tại {name} (exit code {proc.returncode}). Dừng pipeline.", file=sys.stderr)
            return proc.returncode

    print("Hoàn tất toàn bộ pipeline Day 28.")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Chạy toàn bộ pipeline Day 28 (100% offline).")
    parser.add_argument(
        "--pack",
        default=None,
        help="Đường dẫn tới thư mục student_pack/ (mặc định tự tìm hoặc qua biến D28_PACK).",
    )
    parser.add_argument(
        "--group-code",
        default="VIETTHINHHUNGLONG",
        help="Mã nhóm dùng cho evalkit (mặc định: VIETTHINHHUNGLONG).",
    )
    args = parser.parse_args(argv)

    try:
        pack_path = resolve_pack(args.pack)
    except FileNotFoundError as exc:
        print(
            f"Không tìm thấy student_pack: {exc}\n"
            "Vui lòng giải nén student_pack/ vào thư mục gốc dự án hoặc truyền --pack / D28_PACK.",
            file=sys.stderr,
        )
        return 1

    print(f"Đã tìm thấy student_pack tại: {pack_path}")
    return run_pipeline(pack_path=pack_path, group_code=args.group_code)


if __name__ == "__main__":
    raise SystemExit(main())
