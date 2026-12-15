#!/usr/bin/env python3
"""Offline validator for ket-qua/triage.json against ket-qua/sample40.json."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VALID_ROOT_CAUSES = frozenset({"MDL", "LBL", "SNS", "PRC"})
EXPECTED_SAMPLE_COUNT = 40
DIGIT_RE = re.compile(r"\d+")


def _load_json(path: Path) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc


def extract_sample_eps(sample_data: object) -> list[str]:
    """Extract episode IDs from sample40.json (list or evalkit dict with 'sample')."""
    if isinstance(sample_data, dict) and isinstance(sample_data.get("sample"), list):
        sample_data = sample_data["sample"]
    if not isinstance(sample_data, list):
        raise ValueError("sample40.json must be a JSON array or an object with 'sample' array.")
    eps: list[str] = []
    for idx, item in enumerate(sample_data):
        if isinstance(item, str):
            ep = item.strip()
        elif isinstance(item, dict) and isinstance(item.get("ep"), str):
            ep = item["ep"].strip()
        else:
            raise ValueError(f"sample40.json[{idx}] must be an episode string or dict with 'ep'.")
        if not ep:
            raise ValueError(f"sample40.json[{idx}] has an empty episode ID.")
        eps.append(ep)
    return eps


def validate_triage(triage_path: Path, sample_path: Path) -> list[str]:
    """Return a list of validation error strings; empty list means valid."""
    errors: list[str] = []

    try:
        sample_raw = _load_json(sample_path)
        sample_eps = extract_sample_eps(sample_raw)
    except ValueError as exc:
        return [str(exc)]

    if len(sample_eps) != EXPECTED_SAMPLE_COUNT:
        errors.append(
            f"sample40.json must contain exactly {EXPECTED_SAMPLE_COUNT} episodes, found {len(sample_eps)}."
        )
    sample_seen: set[str] = set()
    sample_dups: list[str] = []
    for ep in sample_eps:
        if ep in sample_seen:
            sample_dups.append(ep)
        sample_seen.add(ep)
    if sample_dups:
        errors.append(f"sample40.json contains duplicate episode(s): {', '.join(sorted(set(sample_dups)))}.")

    try:
        triage_raw = _load_json(triage_path)
    except ValueError as exc:
        errors.append(str(exc))
        return errors

    if not isinstance(triage_raw, list):
        errors.append("triage.json must be a JSON array.")
        return errors

    if len(triage_raw) != EXPECTED_SAMPLE_COUNT:
        errors.append(
            f"triage.json must contain exactly {EXPECTED_SAMPLE_COUNT} entries, found {len(triage_raw)}."
        )

    triage_eps: list[str] = []
    triage_seen: set[str] = set()
    triage_dups: set[str] = set()

    for idx, item in enumerate(triage_raw):
        if not isinstance(item, dict):
            errors.append(f"triage.json[{idx}] must be a JSON object.")
            continue

        ep = item.get("ep")
        if not isinstance(ep, str) or not ep.strip():
            errors.append(f"triage.json[{idx}] missing non-empty 'ep' string.")
        else:
            ep = ep.strip()
            triage_eps.append(ep)
            if ep in triage_seen:
                triage_dups.add(ep)
            triage_seen.add(ep)

        rc = item.get("root_cause")
        if not isinstance(rc, str) or rc not in VALID_ROOT_CAUSES:
            errors.append(
                f"triage.json[{idx}] ({ep or '?'}): invalid root_cause {rc!r}; "
                f"expected one of {sorted(VALID_ROOT_CAUSES)}."
            )

        ev = item.get("evidence")
        if not isinstance(ev, str) or not ev.strip():
            errors.append(f"triage.json[{idx}] ({ep or '?'}): 'evidence' must be a non-empty string.")
        elif not DIGIT_RE.search(ev):
            errors.append(
                f"triage.json[{idx}] ({ep or '?'}): 'evidence' must contain at least one numeric digit (\\d+)."
            )

    if triage_dups:
        errors.append(f"triage.json contains duplicate episode(s): {', '.join(sorted(triage_dups))}.")

    missing = sorted(sample_seen - triage_seen)
    extra = sorted(triage_seen - sample_seen)
    if missing:
        errors.append(f"triage.json is missing {len(missing)} episode(s) from sample40.json: {', '.join(missing[:10])}" + (" ..." if len(missing) > 10 else ""))
    if extra:
        errors.append(f"triage.json has {len(extra)} extra episode(s) not in sample40.json: {', '.join(extra[:10])}" + (" ..." if len(extra) > 10 else ""))

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate ket-qua/triage.json against ket-qua/sample40.json.")
    parser.add_argument("--triage", type=Path, default=Path("ket-qua/triage.json"), help="Path to triage.json")
    parser.add_argument("--sample", type=Path, default=Path("ket-qua/sample40.json"), help="Path to sample40.json")
    args = parser.parse_args(argv)

    errors = validate_triage(args.triage, args.sample)
    if errors:
        print(f"FAIL: {len(errors)} validation error(s) in {args.triage}:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"PASS: {args.triage} matches {args.sample} (40/40 episodes, valid root_cause & numeric evidence).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
