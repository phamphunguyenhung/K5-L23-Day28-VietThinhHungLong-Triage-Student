#!/usr/bin/env python3
"""Offline dry-run validator for ket-qua/fixes.csv and LiDAR-first LBL candidate ranker."""
from __future__ import annotations

import argparse
import csv
import math
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, find_pack, load_seq, wrap  # noqa: E402

EXPECTED_HEADER = ["op", "seq", "track", "a1", "a2", "a3", "a4"]
VALID_OPS = frozenset({"delete_label", "set_size", "set_yaw", "set_class", "merge", "split"})
VALID_SEQS = frozenset(SEQS)
MAX_OPS = 30
SPLIT_ID_BASE = 30000


def _parse_int(val: str) -> int | None:
    s = val.strip()
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    if not math.isfinite(f) or not f.is_integer():
        return None
    # Reject strings like "1.5" or "nan"; allow "12" or "12.0" only if integer-valued
    if "." in s and not s.rstrip("0").endswith("."):
        return None
    return int(f)


def _parse_float(val: str) -> float | None:
    s = val.strip()
    if not s:
        return None
    try:
        f = float(s)
    except ValueError:
        return None
    return f if math.isfinite(f) else None


@dataclass
class ValidationResult:
    errors: list[str]
    warnings: list[str]
    n_rows: int
    used_pack: bool


def validate_fixes(fixes_path: Path, pack_path: Path | None = None) -> ValidationResult:
    """Validate fixes.csv syntax, parameter bounds, duplicates/conflicts, and pack state."""
    errors: list[str] = []
    warnings: list[str] = []

    if not fixes_path.is_file():
        return ValidationResult([f"File not found: {fixes_path}"], [], 0, False)

    try:
        raw_text = fixes_path.read_text(encoding="utf-8")
    except OSError as exc:
        return ValidationResult([f"Cannot read {fixes_path}: {exc}"], [], 0, False)

    if raw_text.startswith("\ufeff"):
        errors.append("fixes.csv must be UTF-8 without BOM.")
        raw_text = raw_text.lstrip("\ufeff")

    rows_all = list(csv.reader(raw_text.splitlines()))
    if not rows_all:
        return ValidationResult(["fixes.csv is empty; expected header op,seq,track,a1,a2,a3,a4."], [], 0, False)

    header = [c.strip() for c in rows_all[0]]
    if header != EXPECTED_HEADER:
        errors.append(f"Invalid header {header!r}; expected exact {EXPECTED_HEADER!r}.")

    data_rows = [r for r in rows_all[1:] if any(c.strip() for c in r)]
    if len(data_rows) > MAX_OPS:
        errors.append(f"Too many operations: {len(data_rows)} > max {MAX_OPS}.")

    # Optional student_pack loading for stateful track & frame validation
    resolved_pack: Path | None = None
    try:
        resolved_pack = find_pack(pack_path)
    except FileNotFoundError:
        resolved_pack = None

    seq_tracks: dict[str, dict[int, set[int]]] = {}
    seq_nframes: dict[str, int] = {}
    if resolved_pack is not None:
        for s in SEQS:
            seq_data = load_seq(s, resolved_pack, v1=False)
            seq_nframes[s] = seq_data["n_frames"]
            tr_map: dict[int, set[int]] = defaultdict(set)
            L = seq_data["labels"]
            for f, tid in zip(L["frame"], L["id"]):
                tr_map[int(tid)].add(int(f))
            seq_tracks[s] = dict(tr_map)

    # Stateless conflict tracking (always active, even without student_pack)
    seen_exact: set[tuple[str, ...]] = set()
    seen_set_size: set[tuple[str, int]] = set()
    seen_set_class: set[tuple[str, int]] = set()
    seen_set_yaw: set[tuple[str, int, int]] = set()
    delete_ranges: dict[tuple[str, int], list[tuple[int, int]]] = defaultdict(list)
    merged_away: set[tuple[str, int]] = set()

    for idx, raw_row in enumerate(data_rows, start=1):
        row_label = f"Row {idx}"
        if len(raw_row) != 7:
            errors.append(f"{row_label}: expected 7 columns, got {len(raw_row)}.")
            continue

        op, seq, track_s, a1, a2, a3, a4 = [c.strip() for c in raw_row]
        exact_key = (op, seq, track_s, a1, a2, a3, a4)
        if exact_key in seen_exact:
            errors.append(f"{row_label}: duplicate operation {exact_key}.")
        seen_exact.add(exact_key)

        if op not in VALID_OPS:
            errors.append(f"{row_label}: invalid op {op!r}; expected one of {sorted(VALID_OPS)}.")
            continue

        if seq not in VALID_SEQS:
            errors.append(f"{row_label}: invalid seq {seq!r}; expected one of {SEQS}.")
            continue

        track = _parse_int(track_s)
        if track is None:
            errors.append(f"{row_label}: track {track_s!r} must be an integer.")
            continue

        if (seq, track) in merged_away:
            errors.append(f"{row_label}: track {track} in {seq} was already merged away by an earlier row.")

        tracks = seq_tracks.get(seq)
        n_frames = seq_nframes.get(seq)
        if tracks is not None and track not in tracks:
            errors.append(f"{row_label}: label track {track} does not exist in {seq} (at this step).")
            continue

        if op == "delete_label":
            f_from = _parse_int(a1)
            f_to = f_from if a2 == "" else _parse_int(a2)
            if f_from is None or f_to is None:
                errors.append(f"{row_label} (delete_label): a1 (f_from) and a2 (f_to) must be integers.")
                continue
            if f_from < 0 or f_to < f_from:
                errors.append(f"{row_label} (delete_label): invalid range [{f_from}, {f_to}] (require 0 <= f_from <= f_to).")
                continue
            if a3 or a4:
                warnings.append(f"{row_label} (delete_label): unexpected extra args a3={a3!r}, a4={a4!r}.")
            for prev_a, prev_b in delete_ranges[(seq, track)]:
                if not (f_to < prev_a or f_from > prev_b):
                    errors.append(
                        f"{row_label} (delete_label): overlapping delete range [{f_from}, {f_to}] with [{prev_a}, {prev_b}] on track {track}."
                    )
                    break
            delete_ranges[(seq, track)].append((f_from, f_to))
            if tracks is not None and n_frames is not None:
                if f_to >= n_frames:
                    errors.append(f"{row_label} (delete_label): f_to={f_to} >= n_frames={n_frames}.")
                    continue
                frames = tracks[track]
                if not any(f_from <= f <= f_to for f in frames):
                    errors.append(f"{row_label} (delete_label): track {track} has no frames in [{f_from}, {f_to}].")
                    continue
                remaining = {f for f in frames if f < f_from or f > f_to}
                if remaining:
                    tracks[track] = remaining
                else:
                    del tracks[track]

        elif op == "set_size":
            vals = [_parse_float(a1), _parse_float(a2), _parse_float(a3)]
            if any(v is None or v <= 0.0 for v in vals):
                errors.append(f"{row_label} (set_size): a1, a2, a3 (l, w, h) must be finite floats > 0.")
                continue
            if any(v > 25.0 for v in vals if v is not None):
                warnings.append(f"{row_label} (set_size): dimension > 25 m in {vals}.")
            if a4:
                warnings.append(f"{row_label} (set_size): unexpected extra arg a4={a4!r}.")
            if (seq, track) in seen_set_size:
                errors.append(f"{row_label} (set_size): conflicting/duplicate set_size on ({seq}, {track}).")
            seen_set_size.add((seq, track))

        elif op == "set_yaw":
            frame = _parse_int(a1)
            yaw = _parse_float(a2)
            if frame is None or frame < 0:
                errors.append(f"{row_label} (set_yaw): a1 (frame) must be an integer >= 0.")
                continue
            if yaw is None:
                errors.append(f"{row_label} (set_yaw): a2 (yaw) must be a finite float (rad).")
                continue
            if abs(yaw) > 2.0 * math.pi:
                warnings.append(f"{row_label} (set_yaw): yaw={yaw} rad is outside [-2*pi, 2*pi].")
            if a3 or a4:
                warnings.append(f"{row_label} (set_yaw): unexpected extra args a3={a3!r}, a4={a4!r}.")
            if (seq, track, frame) in seen_set_yaw:
                errors.append(f"{row_label} (set_yaw): duplicate set_yaw on ({seq}, {track}, frame={frame}).")
            seen_set_yaw.add((seq, track, frame))
            if tracks is not None and n_frames is not None:
                if frame >= n_frames:
                    errors.append(f"{row_label} (set_yaw): frame={frame} >= n_frames={n_frames}.")
                elif frame not in tracks[track]:
                    errors.append(f"{row_label} (set_yaw): track {track} has no box at frame {frame}.")

        elif op == "set_class":
            cls_id = _parse_int(a1)
            if cls_id is None or not (1 <= cls_id <= 5):
                errors.append(f"{row_label} (set_class): a1 (class) must be an integer in 1..5.")
                continue
            if a2 or a3 or a4:
                warnings.append(f"{row_label} (set_class): unexpected extra args.")
            if (seq, track) in seen_set_class:
                errors.append(f"{row_label} (set_class): conflicting/duplicate set_class on ({seq}, {track}).")
            seen_set_class.add((seq, track))

        elif op == "merge":
            other = _parse_int(a1)
            if other is None:
                errors.append(f"{row_label} (merge): a1 must be an integer track ID.")
                continue
            if other == track:
                errors.append(f"{row_label} (merge): cannot merge track {track} with itself.")
                continue
            if (seq, other) in merged_away:
                errors.append(f"{row_label} (merge): source track {other} was already merged away.")
                continue
            if a2 or a3 or a4:
                warnings.append(f"{row_label} (merge): unexpected extra args.")
            merged_away.add((seq, other))
            if tracks is not None:
                if other not in tracks:
                    errors.append(f"{row_label} (merge): source track {other} does not exist in {seq}.")
                    continue
                overlap = tracks[track] & tracks[other]
                if overlap:
                    errors.append(
                        f"{row_label} (merge): tracks {track} and {other} have {len(overlap)} overlapping frame(s), e.g. {sorted(overlap)[:5]}."
                    )
                    continue
                tracks[track] = tracks[track] | tracks[other]
                del tracks[other]

        elif op == "split":
            frame = _parse_int(a1)
            if frame is None or frame < 0:
                errors.append(f"{row_label} (split): a1 (frame) must be an integer >= 0.")
                continue
            if a2 or a3 or a4:
                warnings.append(f"{row_label} (split): unexpected extra args.")
            new_id = SPLIT_ID_BASE + idx
            if tracks is not None and n_frames is not None:
                if frame >= n_frames:
                    errors.append(f"{row_label} (split): frame={frame} >= n_frames={n_frames}.")
                    continue
                frames = tracks[track]
                before = {f for f in frames if f < frame}
                after = {f for f in frames if f >= frame}
                if not before or not after:
                    errors.append(f"{row_label} (split): split frame {frame} must lie strictly inside track {track}.")
                    continue
                tracks[track] = before
                tracks[new_id] = tracks.get(new_id, set()) | after

    return ValidationResult(errors, warnings, len(data_rows), resolved_pack is not None)


def suggest_candidates(pack_path: Path | None, limit: int = 30) -> int:
    """Rank likely LBL repair candidates by affected frames per budget unit using intrinsic LiDAR/label signals only."""
    try:
        resolved_pack = find_pack(pack_path)
    except FileNotFoundError as exc:
        print(f"ERROR: --suggest-candidates requires student_pack ({exc})", file=sys.stderr)
        return 1

    candidates: list[dict[str, object]] = []
    for s in SEQS:
        seq = load_seq(s, resolved_pack, v1=False)
        L = seq["labels"]
        sup = seq["support"]
        gaps = set(seq["gaps"])

        by_track: dict[int, list[int]] = defaultdict(list)
        for row_idx, tid in enumerate(L["id"]):
            by_track[int(tid)].append(row_idx)

        for tid, rows in by_track.items():
            rows.sort(key=lambda r: int(L["frame"][r]))
            frames = [int(L["frame"][r]) for r in rows]
            boxes = L["box"][rows]
            pts = [sup.get(("label", f, tid), (0, 999.0))[0] for f in frames]
            dists = [sup.get(("label", f, tid), (0, 999.0))[1] for f in frames]

            # 1. Ghost/empty boxes at close/mid range (delete_label candidate)
            empty_frames = [f for f, p, d in zip(frames, pts, dists) if p <= 1 and d < 35.0]
            if len(empty_frames) >= 2:
                candidates.append({
                    "seq": s,
                    "op": "delete_label",
                    "track": tid,
                    "args": f"{empty_frames[0]}..{empty_frames[-1]}",
                    "affected": len(empty_frames),
                    "signal": f"pts<=1 at dist<35m for {len(empty_frames)}/{len(frames)} frames",
                })

            # 2. Abrupt size jump on label track (set_size candidate)
            areas = [float(b[3] * b[4]) for b in boxes]
            if len(areas) >= 2:
                max_area_jump = max(abs(b - a) for a, b in zip(areas[:-1], areas[1:]))
                if max_area_jump > 1.5:
                    candidates.append({
                        "seq": s,
                        "op": "set_size",
                        "track": tid,
                        "args": "verify l,w,h in LiDAR",
                        "affected": len(frames),
                        "signal": f"lab_size_jump={max_area_jump:.2f}m^2 across {len(frames)} frames",
                    })

            # 3. Abrupt yaw jump away from ego gaps (set_yaw candidate)
            yaws = [float(b[6]) for b in boxes]
            yaw_jump_frames = []
            for k in range(1, len(yaws)):
                if frames[k] in gaps or (frames[k] - 1) in gaps:
                    continue
                deg = abs(math.degrees(float(wrap(yaws[k] - yaws[k - 1]))))
                if deg > 45.0:
                    yaw_jump_frames.append((frames[k], deg))
            if yaw_jump_frames:
                max_deg = max(d for _, d in yaw_jump_frames)
                candidates.append({
                    "seq": s,
                    "op": "set_yaw",
                    "track": tid,
                    "args": f"f={yaw_jump_frames[0][0]}",
                    "affected": 1,
                    "signal": f"lab_yaw_jump={max_deg:.1f}deg (non-gap)",
                })

    candidates.sort(key=lambda c: (-int(c["affected"]), str(c["seq"]), int(c["track"])))
    print("NOTE: Ranked by affected frames per budget unit using intrinsic label + LiDAR signals ONLY (never v2 match).")
    print("      Verify every candidate against raw LiDAR points in error_triage.html before editing fixes.csv.")
    print(f"{'Rank':>4}  {'Seq':<11}  {'Op':<12}  {'Track':>6}  {'Frames/Op':>9}  {'Args':<22}  Signal")
    for rank, c in enumerate(candidates[:limit], start=1):
        print(
            f"{rank:>4}  {c['seq']:<11}  {c['op']:<12}  {c['track']:>6}  {c['affected']:>9}  {str(c['args']):<22}  {c['signal']}"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dry-run validator for ket-qua/fixes.csv.")
    parser.add_argument("--fixes", type=Path, default=Path("ket-qua/fixes.csv"), help="Path to fixes.csv")
    parser.add_argument("--pack", type=Path, default=None, help="Optional path to student_pack/")
    parser.add_argument(
        "--suggest-candidates",
        action="store_true",
        help="Rank LBL candidates by affected frames per budget unit (requires student_pack; never uses v2 match).",
    )
    parser.add_argument("--limit", type=int, default=30, help="Max candidates to display in --suggest-candidates mode.")
    args = parser.parse_args(argv)

    if args.suggest_candidates:
        return suggest_candidates(args.pack, limit=args.limit)

    res = validate_fixes(args.fixes, args.pack)
    for w in res.warnings:
        print(f"WARN: {w}", file=sys.stderr)
    if res.errors:
        print(f"FAIL: {len(res.errors)} error(s) in {args.fixes} (rows={res.n_rows}, pack={res.used_pack}):", file=sys.stderr)
        for err in res.errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    pack_note = "with student_pack" if res.used_pack else "offline syntax/conflict check only (student_pack absent)"
    print(f"PASS: {args.fixes} ({res.n_rows}/{MAX_OPS} ops, {pack_note}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
