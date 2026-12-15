#!/usr/bin/env python3
"""Phân tích cắt lát (Slice Analysis) v1 và v2 (Day 28) hoàn toàn offline.

Dùng evalkit.core (load_seq, match_all, SEQS) với cùng bộ lọc hộp nhãn cho v1 và v2
trên các lát:
  - Khoảng cách BEV: 0-10m, 10-20m, 20-40m, >40m
  - Class: 1..5
  - Hỗ trợ LiDAR (n_points): <8 pts, 8-20 pts, >20 pts
  - Gần khoảng đứt dữ liệu (<= 2 frame quanh seq["gaps"]) vs xa khoảng đứt
  - Sequence (sequence_01..sequence_05) & vị trí frame (0-19, 20-39, 40-59)

Đánh dấu `(ít mẫu: n<30)` cho mọi lát có mẫu số < 30; xác định lát suy giảm nhiều
nhất, lát recall thấp cả hai bản, lát hỗ trợ LiDAR cao, và lát làm thay đổi kết luận.
Xuất ket-qua/slices.md và cập nhật local/summary_ssot.json.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, find_pack, load_seq, match_all  # noqa: E402

SMALL_N_THRESHOLD = 30


def _fmt_pct(val: float | None) -> str:
    if val is None or math.isnan(val):
        return "N/A"
    return f"{val * 100:.1f}%".replace(".", ",")


def _fmt_cell(tp: int, n: int) -> str:
    if n == 0:
        return "N/A (0/0)"
    return f"{_fmt_pct(tp / n)} ({tp}/{n})"


def _fmt_delta_pp(r1: float | None, r2: float | None) -> str:
    if r1 is None or r2 is None or math.isnan(r1) or math.isnan(r2):
        return "N/A"
    d = (r2 - r1) * 100.0
    sign = "+" if d >= 0 else "-"
    return f"{sign}{abs(d):.1f} đpt".replace(".", ",")


def collect_label_records(pack: Path, iou: float = 0.3) -> list[dict]:
    """Thu thập toàn bộ hộp nhãn cùng kết quả khớp v1/v2 và thuộc tính cắt lát."""
    records = []
    for seq_name in SEQS:
        seq_v1 = load_seq(seq_name, pack=pack, v1=True)
        seq_v2 = load_seq(seq_name, pack=pack, v1=False)
        m_v1 = match_all(seq_v1, iou=iou)
        m_v2 = match_all(seq_v2, iou=iou)

        L1, L2 = seq_v1["labels"], seq_v2["labels"]
        if len(L1["id"]) != len(L2["id"]):
            raise ValueError(f"{seq_name}: số lượng nhãn giữa v1 và v2 không khớp")

        gaps = seq_v1["gaps"]
        for i in range(len(L1["id"])):
            frame = int(L1["frame"][i])
            tid = int(L1["id"][i])
            cls = int(L1["cls"][i])
            sup = seq_v1["support"].get(("label", frame, tid))
            n_points = int(sup[0]) if sup is not None else None
            dist = float(sup[1]) if sup is not None else math.hypot(float(L1["box"][i][0]), float(L1["box"][i][1]))
            near_gap = any(abs(frame - g) <= 2 for g in gaps)
            records.append({
                "seq": seq_name,
                "frame": frame,
                "tid": tid,
                "cls": cls,
                "n_points": n_points,
                "dist": dist,
                "near_gap": near_gap,
                "hit_v1": int(m_v1["lab_match"][i] >= 0),
                "hit_v2": int(m_v2["lab_match"][i] >= 0),
            })
    return records


def _slice_specs():
    specs = [
        ("distance", "dist_0_10", "Khoảng cách 0–10 m", "0 <= dist < 10 m (BEV từ tâm hộp nhãn tới xe ego)", lambda r: 0.0 <= r["dist"] < 10.0),
        ("distance", "dist_10_20", "Khoảng cách 10–20 m", "10 <= dist < 20 m (BEV từ tâm hộp nhãn tới xe ego)", lambda r: 10.0 <= r["dist"] < 20.0),
        ("distance", "dist_20_40", "Khoảng cách 20–40 m", "20 <= dist <= 40 m (BEV từ tâm hộp nhãn tới xe ego)", lambda r: 20.0 <= r["dist"] <= 40.0),
        ("distance", "dist_gt_40", "Khoảng cách > 40 m", "dist > 40 m (BEV từ tâm hộp nhãn tới xe ego)", lambda r: r["dist"] > 40.0),
    ]
    for c in range(1, 6):
        specs.append(("class", f"cls_{c}", f"Class {c}", f"cls == {c}", lambda r, c=c: r["cls"] == c))
    specs.extend([
        ("support", "pts_lt_8", "< 8 điểm LiDAR trong hộp", "n_points < 8 (theo cột n_points, src=label của support.csv)", lambda r: r["n_points"] is not None and r["n_points"] < 8),
        ("support", "pts_8_20", "8–20 điểm LiDAR trong hộp", "8 <= n_points <= 20 (theo support.csv, src=label)", lambda r: r["n_points"] is not None and 8 <= r["n_points"] <= 20),
        ("support", "pts_gt_20", "> 20 điểm LiDAR trong hộp", "n_points > 20 (theo support.csv, src=label)", lambda r: r["n_points"] is not None and r["n_points"] > 20),
        ("gap", "near_gap", "Gần khoảng đứt dữ liệu", "trong vòng <= 2 frame quanh một khoảng đứt trong seq[\"gaps\"]", lambda r: r["near_gap"]),
        ("gap", "far_gap", "Xa khoảng đứt dữ liệu", "cách mọi khoảng đứt > 2 frame", lambda r: not r["near_gap"]),
    ])
    for seq_name in SEQS:
        specs.append(("sequence", seq_name, f"Sequence {seq_name[-2:]} ({seq_name})", f"hộp nhãn thuộc {seq_name}", lambda r, s=seq_name: r["seq"] == s))
    specs.extend([
        ("position", "pos_start", "Vị trí đầu sequence (frame 0–19)", "0 <= frame <= 19", lambda r: 0 <= r["frame"] <= 19),
        ("position", "pos_mid", "Vị trí giữa sequence (frame 20–39)", "20 <= frame <= 39", lambda r: 20 <= r["frame"] <= 39),
        ("position", "pos_end", "Vị trí cuối sequence (frame 40–59)", "40 <= frame <= 59", lambda r: 40 <= r["frame"] <= 59),
    ])
    return specs


def compute_slices(records: list[dict]) -> tuple[list[dict], dict]:
    """Tính chỉ số từng lát và tổng hợp các lát nổi bật."""
    tot_n = len(records)
    tot_v1 = sum(r["hit_v1"] for r in records)
    tot_v2 = sum(r["hit_v2"] for r in records)
    pooled = {
        "n_gt": tot_n,
        "tp_v1": tot_v1,
        "tp_v2": tot_v2,
        "recall_v1": (tot_v1 / tot_n) if tot_n else None,
        "recall_v2": (tot_v2 / tot_n) if tot_n else None,
    }
    pooled["delta"] = (
        pooled["recall_v2"] - pooled["recall_v1"]
        if pooled["recall_v1"] is not None and pooled["recall_v2"] is not None
        else None
    )

    slices = []
    for group, key, label, definition, pred in _slice_specs():
        sub = [r for r in records if pred(r)]
        n = len(sub)
        tp1 = sum(r["hit_v1"] for r in sub)
        tp2 = sum(r["hit_v2"] for r in sub)
        r1 = (tp1 / n) if n else None
        r2 = (tp2 / n) if n else None
        delta = (r2 - r1) if (r1 is not None and r2 is not None) else None
        slices.append({
            "group": group,
            "key": key,
            "label": label,
            "definition": definition,
            "n_gt": n,
            "tp_v1": tp1,
            "tp_v2": tp2,
            "recall_v1": r1,
            "recall_v2": r2,
            "delta": delta,
            "small_sample": n < SMALL_N_THRESHOLD,
        })

    non_empty = [s for s in slices if s["n_gt"] > 0]
    sufficient = [s for s in non_empty if not s["small_sample"]] or non_empty

    largest_regression = min(sufficient, key=lambda s: s["delta"]) if sufficient else None
    low_both = min(sufficient, key=lambda s: max(s["recall_v1"], s["recall_v2"])) if sufficient else None
    high_support = next((s for s in slices if s["key"] == "pts_gt_20"), None)

    # Lát làm thay đổi kết luận: đảo chiều xu hướng gộp (v2 >= v1 khi gộp giảm) hoặc lệch lớn nhất khỏi delta gộp
    conclusion_changing = None
    if sufficient and pooled["delta"] is not None:
        reversed_trend = [
            s for s in sufficient
            if (pooled["delta"] < 0 and s["delta"] >= 0) or (pooled["delta"] > 0 and s["delta"] <= 0)
        ]
        if reversed_trend:
            conclusion_changing = max(reversed_trend, key=lambda s: abs(s["delta"] - pooled["delta"]))
        else:
            conclusion_changing = max(sufficient, key=lambda s: abs(s["delta"] - pooled["delta"]))

    highlights = {
        "pooled": pooled,
        "largest_regression": largest_regression["key"] if largest_regression else None,
        "low_both_versions": low_both["key"] if low_both else None,
        "high_support": high_support["key"] if high_support else None,
        "conclusion_changing": conclusion_changing["key"] if conclusion_changing else None,
    }
    return slices, highlights


def _build_note(s: dict) -> str:
    notes = []
    if s["small_sample"]:
        notes.append("(ít mẫu: n<30)")
    if s["delta"] is not None:
        notes.append(f"v2−v1: {_fmt_delta_pp(s['recall_v1'], s['recall_v2'])}")
    return " ".join(notes) if notes else "Không có mẫu"


def render_markdown(team_name: str, slices: list[dict], highlights: dict) -> str:
    by_key = {s["key"]: s for s in slices}
    pooled = highlights["pooled"]

    lines = [
        f"# Cắt lát — Nhóm {team_name}",
        "",
        "Mỗi ô recall ghi cả tỉ lệ và tử số / mẫu số, ví dụ `71,2% (412/579)`. Lát có mẫu số dưới 30 ghi rõ `(ít mẫu: n<30)`. Dùng cùng điều kiện lọc hộp nhãn cho v1 và v2. Một hộp được tính vào tử số khi `lab_match >= 0`.",
        "",
        f"Tổng gộp 5 sequence: v1 `{_fmt_cell(pooled['tp_v1'], pooled['n_gt'])}`, v2 `{_fmt_cell(pooled['tp_v2'], pooled['n_gt'])}` (`{_fmt_delta_pp(pooled['recall_v1'], pooled['recall_v2'])}`).",
        "",
        "| Lát | Định nghĩa | Recall v1 (a/b) | Recall v2 (a/b) | Nhận xét |",
        "| --- | --- | --- | --- | --- |",
    ]
    for s in slices:
        lines.append(
            f"| {s['label']} | {s['definition']} | "
            f"{_fmt_cell(s['tp_v1'], s['n_gt'])} | {_fmt_cell(s['tp_v2'], s['n_gt'])} | {_build_note(s)} |"
        )

    def _fmt_hl(key: str | None, empty_msg: str) -> str:
        if not key or key not in by_key:
            return empty_msg
        s = by_key[key]
        tag = " `(ít mẫu: n<30)`" if s["small_sample"] else ""
        return (
            f"**{s['label']}**{tag}: v1 `{_fmt_cell(s['tp_v1'], s['n_gt'])}` → "
            f"v2 `{_fmt_cell(s['tp_v2'], s['n_gt'])}` (chênh `{_fmt_delta_pp(s['recall_v1'], s['recall_v2'])}`)."
        )

    lines.extend([
        "",
        "## Lát nào suy giảm nhiều nhất từ v1 sang v2?",
        "",
        _fmt_hl(highlights["largest_regression"], "Chưa có dữ liệu."),
        "",
        "## Lát nào có recall thấp ở cả hai bản (khả năng không phải do mô hình)?",
        "",
        _fmt_hl(highlights["low_both_versions"], "Chưa có dữ liệu."),
        "",
        "## Lát có hỗ trợ LiDAR cao (> 20 điểm)",
        "",
        _fmt_hl(highlights["high_support"], "Chưa có dữ liệu."),
        "",
        "## Lát làm thay đổi kết luận (so với xu hướng gộp)",
        "",
        _fmt_hl(highlights["conclusion_changing"], "Chưa có dữ liệu."),
        "",
    ])
    return "\n".join(lines)


def update_ssot(ssot_path: Path, payload: dict) -> None:
    ssot_path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if ssot_path.is_file():
        data = json.loads(ssot_path.read_text(encoding="utf-8"))
    data["slices"] = payload
    ssot_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", help="Đường dẫn tới student_pack/ (mặc định tự tìm hoặc D28_PACK)")
    ap.add_argument("--iou", type=float, default=0.3, help="Ngưỡng BEV IoU (mặc định 0.3)")
    ap.add_argument("--out", default=str(ROOT / "ket-qua" / "slices.md"), help="Tệp Markdown đầu ra")
    ap.add_argument("--ssot", default=str(ROOT / "local" / "summary_ssot.json"), help="Tệp summary_ssot.json")
    ap.add_argument("--team", default="<tên>", help="Tên nhóm hiển thị ở tiêu đề")
    args = ap.parse_args(argv)

    try:
        pack = find_pack(args.pack)
    except FileNotFoundError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    records = collect_label_records(pack, iou=args.iou)
    slices, highlights = compute_slices(records)
    md = render_markdown(args.team, slices, highlights)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")

    update_ssot(
        Path(args.ssot),
        {
            "pack_path": str(pack),
            "iou": args.iou,
            "small_sample_threshold": SMALL_N_THRESHOLD,
            "highlights": highlights,
            "slices": slices,
        },
    )
    print(f"Đã ghi {out_path} và cập nhật {args.ssot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
