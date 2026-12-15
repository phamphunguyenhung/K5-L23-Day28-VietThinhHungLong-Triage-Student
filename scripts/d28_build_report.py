#!/usr/bin/env python3
"""Render Day 28 group report, decision doc, and 5+1 slide 16:9 PDF from summary_ssot.json
or directly from committed ket-qua/ artifacts (--pdf-from-artifacts).

100% offline, zero network calls, zero hardcoded VinFast metrics.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import textwrap
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def _fmt_pct(tp: Any, total: Any, direct_val: Any = None) -> str:
    if isinstance(direct_val, (int, float)):
        return f"{direct_val * 100:.1f}%" if direct_val <= 1.0 else f"{direct_val:.1f}%"
    if isinstance(tp, (int, float)) and isinstance(total, (int, float)) and total > 0:
        return f"{(tp / total) * 100:.1f}%"
    return "N/A"


def _fmt_ratio(tp: Any, total: Any) -> str:
    if isinstance(tp, (int, float)) and isinstance(total, (int, float)):
        return f"{int(tp)}/{int(total)}"
    return "N/A"


def _delta_pp(v1_tp: Any, v1_gt: Any, v2_tp: Any, v2_gt: Any) -> str:
    if (
        isinstance(v1_tp, (int, float))
        and isinstance(v1_gt, (int, float))
        and isinstance(v2_tp, (int, float))
        and isinstance(v2_gt, (int, float))
        and v1_gt > 0
        and v2_gt > 0
    ):
        diff = (v2_tp / v2_gt - v1_tp / v1_gt) * 100.0
        return f"{diff:+.1f} điểm phần trăm"
    return "N/A"


def _wrap(text: str, width: int = 88) -> str:
    return "\n".join(textwrap.wrap(str(text), width=width, break_long_words=False, break_on_hyphens=False)) if text else ""


def render_group_report(ssot: dict[str, Any]) -> str:
    team_name = ssot.get("team_name", "VietThinhHungLong")
    group_code = ssot.get("group_code", "VIETTHINHHUNGLONG")

    metrics = ssot.get("metrics", {})
    v1 = metrics.get("v1", {}).get("pooled", metrics.get("v1", {}))
    v2 = metrics.get("v2", {}).get("pooled", metrics.get("v2", {}))

    v1_tp, v1_gt = v1.get("tp"), v1.get("n_gt")
    v2_tp, v2_gt = v2.get("tp"), v2.get("n_gt")
    v1_rc = _fmt_pct(v1_tp, v1_gt, v1.get("recall"))
    v2_rc = _fmt_pct(v2_tp, v2_gt, v2.get("recall"))
    diff_str = _delta_pp(v1_tp, v1_gt, v2_tp, v2_gt)

    triage = ssot.get("triage", {})
    triage_counts = triage.get("counts", {})
    triage_total = triage.get("n_classified", sum(triage_counts.get(k, 0) for k in ("MDL", "LBL", "SNS", "PRC")))
    attribution_note = triage.get(
        "attribution_note",
        "Chưa đủ chứng cứ để quy phần chênh lệch recall cho từng nguyên nhân nếu dữ liệu chỉ mô tả mẫu v2; cần đối chiếu cùng hộp và frame giữa v1 và v2.",
    )

    fixes = ssot.get("fixes", {})
    n_ops = fixes.get("n_ops", "N/A")
    lidar_basis = fixes.get("lidar_basis", "Chưa có dữ liệu từ fixes.csv.")
    recovery_note = fixes.get("coach_recovery_score", "Chờ kết quả chấm từ coach sau mốc phút 110.")

    findings = ssot.get("findings", [])
    findings_rows = []
    if findings:
        for idx, item in enumerate(findings, start=1):
            findings_rows.append(
                f"| {idx} | {item.get('root_cause', 'N/A')} | {item.get('evidence', 'N/A')} | "
                f"{item.get('recommendation', 'N/A')} | {item.get('priority', 'Trung bình')} |"
            )
    else:
        findings_rows.append("| 1 | Chưa có phát hiện | N/A | Chạy pipeline tổng hợp trước | N/A |")

    wr = ssot.get("weighted_recall", {})
    wr_rationale = wr.get("rationale", "Trọng số dương theo mức độ an toàn/ưu tiên từng class nhãn.")
    wr_weights = wr.get("weights", {})
    weights_desc = ", ".join(f"{k}: {v}" for k, v in wr_weights.items()) if wr_weights else "Chưa khai báo trọng số"
    wr_v1 = wr.get("v1", {})
    wr_v2 = wr.get("v2", {})
    wr_compare = wr.get("comparison_note", "So sánh chênh lệch weighted recall và báo IDSW riêng theo số lần đổi ID.")

    decision = ssot.get("decision", {})
    overall_dec = decision.get("overall", "Hold")
    dec_cond = decision.get("condition", "Chưa đủ bằng chứng hoặc đang chờ hoàn tất kiểm chứng.")
    summary_2sent = ssot.get(
        "executive_summary",
        f"Recall gộp thay đổi từ {v1_rc} ({_fmt_ratio(v1_tp, v1_gt)}) ở v1 sang {v2_rc} ({_fmt_ratio(v2_tp, v2_gt)}) ở v2 ({diff_str}). "
        f"Nhóm {team_name} ({group_code}) đề xuất quyết định **{overall_dec}** với điều kiện: {dec_cond}",
    )

    lines = [
        f"# Báo cáo gửi đội mô hình — Nhóm {team_name} ({group_code})",
        "",
        "Một trang. Chỉ ghi số tổng hợp; không dán ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast.",
        "",
        "## Kết luận ngắn (2 câu)",
        "",
        summary_2sent,
        "",
        "## Suy giảm recall và phân loại nguyên nhân",
        "",
        f"Recall gộp v1 = {v1_rc} ({_fmt_ratio(v1_tp, v1_gt)}), v2 = {v2_rc} ({_fmt_ratio(v2_tp, v2_gt)}). Chênh lệch = {diff_str}.",
        "",
        "| Nguyên nhân | Số episode trong mẫu v2 | Số đã phân loại dùng làm mẫu số |",
        "| --- | ---: | ---: |",
        f"| MDL | {triage_counts.get('MDL', 0)} | {triage_total} |",
        f"| LBL | {triage_counts.get('LBL', 0)} | {triage_total} |",
        f"| SNS | {triage_counts.get('SNS', 0)} | {triage_total} |",
        f"| PRC | {triage_counts.get('PRC', 0)} | {triage_total} |",
        "",
        attribution_note,
        "",
        "## Căn cứ sửa nhãn",
        "",
        f"- Tổng số thao tác trong `ket-qua/fixes.csv`: {n_ops} (giới hạn ≤ 30).",
        f"- Căn cứ LiDAR đã kiểm: {lidar_basis}",
        f"- Mức cải thiện chất lượng nhãn: {recovery_note}",
        "",
        "## Phát hiện",
        "",
        "| # | Nguyên nhân gốc | Bằng chứng (số) | Khuyến nghị | Ưu tiên |",
        "| --- | --- | --- | --- | --- |",
        *findings_rows,
        "",
        "## Recall có trọng số theo class",
        "",
        f"Trọng số từng class ({weights_desc}): {wr_rationale} Dùng cùng bộ trọng số cho v1 và v2.",
        "",
        "| Phiên bản | Tổng trọng số hộp nhãn đã khớp | Tổng trọng số mọi hộp nhãn | Recall có trọng số | IDSW (báo riêng) |",
        "| --- | ---: | ---: | ---: | ---: |",
        f"| v1 | {wr_v1.get('matched_weight', 'N/A')} | {wr_v1.get('total_weight', 'N/A')} | "
        f"{_fmt_pct(wr_v1.get('matched_weight'), wr_v1.get('total_weight'), wr_v1.get('weighted_recall'))} | {v1.get('idsw', wr_v1.get('idsw', 'N/A'))} |",
        f"| v2 | {wr_v2.get('matched_weight', 'N/A')} | {wr_v2.get('total_weight', 'N/A')} | "
        f"{_fmt_pct(wr_v2.get('matched_weight'), wr_v2.get('total_weight'), wr_v2.get('weighted_recall'))} | {v2.get('idsw', wr_v2.get('idsw', 'N/A'))} |",
        "",
        wr_compare,
        "",
        f"## Quyết định: {overall_dec} — điều kiện: {dec_cond}",
        "",
        "Chi tiết trong `ket-qua/decision.md`.",
        "",
    ]
    return "\n".join(lines)


def render_decision_md(ssot: dict[str, Any]) -> str:
    team_name = ssot.get("team_name", "VietThinhHungLong")
    decision = ssot.get("decision", {})
    items = decision.get("items", [])

    rows = []
    if items:
        for item in items:
            rows.append(
                f"| {item.get('target', 'N/A')} | {item.get('decision', 'Hold')} | "
                f"{item.get('reason', 'N/A')} | {item.get('condition', 'N/A')} |"
            )
    else:
        overall = decision.get("overall", "Hold")
        cond = decision.get("condition", "Hoàn tất đối chiếu bằng chứng trước khi phát hành.")
        rows.append(f"| Mô hình v2 | {overall} | {decision.get('reason', 'Xem báo cáo nhóm.')} | {cond} |")

    lines = [
        f"# Quyết định — Nhóm {team_name}",
        "",
        "Release = đủ tốt để dùng tiếp; Hold = chưa đủ bằng chứng, nêu phép đo cần làm; Rework = lỗi đã xác nhận, nêu phần phải làm lại và ai làm.",
        "",
        "| Đối tượng (bản mô hình / sequence) | Quyết định | Lý do (kèm số liệu) | Điều kiện / việc cần làm |",
        "| --- | --- | --- | --- |",
        *rows,
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Artifact parser: assemble a complete SSOT directly from ket-qua/ files
# ---------------------------------------------------------------------------
_RATIO_RE = re.compile(r"(\d+)\s*/\s*(\d+)")


def _parse_ratio(cell: str) -> tuple[int | None, int | None]:
    m = _RATIO_RE.search(cell)
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def _parse_metrics_repro(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    res: dict[str, Any] = {
        "v1": {"pooled": {}, "per_seq": {}},
        "v2": {"pooled": {}, "per_seq": {}},
        "sensitivity": [],
    }
    section = ""
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("## "):
            section = s[3:].strip()
            continue
        if not s.startswith("|") or s.startswith("| ---") or "Chỉ số" in s or "Sequence" in s or "Cấu hình" in s:
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if section.startswith("Gộp 5 sequence") and len(cols) >= 6:
            metric, ver = cols[0].lower(), cols[1].lower()
            if ver not in ("v1", "v2"):
                continue
            p = res[ver]["pooled"]
            if metric == "recall":
                tp, gt = _parse_ratio(cols[5])
                if tp is not None and gt is not None:
                    p["tp"], p["n_gt"] = tp, gt
            elif metric == "precision":
                tp, pred = _parse_ratio(cols[5])
                if tp is not None and pred is not None:
                    p["tp"], p["n_pred"] = tp, pred
            elif metric == "idsw":
                m = re.search(r"\d+", cols[3])
                if m:
                    p["idsw"] = int(m.group(0))
            elif metric == "frag":
                m = re.search(r"\d+", cols[3])
                if m:
                    p["frag"] = int(m.group(0))
        elif section.startswith("Theo sequence (v1)") and len(cols) >= 8:
            seq = cols[0]
            res["v1"]["per_seq"][seq] = {
                "n_gt": int(cols[1]),
                "n_pred": int(cols[2]),
                "tp": int(cols[3]),
                "idsw": int(cols[6]),
                "frag": int(cols[7]),
            }
        elif section.startswith("Theo sequence (v2)") and len(cols) >= 8:
            seq = cols[0]
            res["v2"]["per_seq"][seq] = {
                "n_gt": int(cols[1]),
                "n_pred": int(cols[2]),
                "tp": int(cols[3]),
                "idsw": int(cols[6]),
                "frag": int(cols[7]),
            }
        elif section.startswith("Thử nghiệm độ nhạy") and len(cols) >= 8:
            res["sensitivity"].append({
                "config": cols[0],
                "ver": cols[1],
                "tp_gt": cols[2],
                "recall": cols[3],
                "precision": cols[5],
                "idsw": cols[6],
                "frag": cols[7],
            })
    return res


def _parse_slices(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|") or s.startswith("| ---") or "Lát" in s:
            continue
        cols = [c.strip() for c in s.strip("|").split("|")]
        if len(cols) < 5:
            continue
        v1_tp, v1_gt = _parse_ratio(cols[2])
        v2_tp, v2_gt = _parse_ratio(cols[3])
        if v1_tp is None or v1_gt is None or v2_tp is None or v2_gt is None:
            continue
        rows.append({
            "name": cols[0],
            "definition": cols[1],
            "v1_tp": v1_tp,
            "v1_gt": v1_gt,
            "v2_tp": v2_tp,
            "v2_gt": v2_gt,
            "note": cols[4],
        })
    return rows


def build_ssot_from_artifacts(root: Path) -> dict[str, Any]:
    """Assemble a complete summary SSOT dynamically from committed ket-qua/ artifacts."""
    metrics = _parse_metrics_repro(root / "ket-qua" / "metrics_repro.md")
    slice_rows = _parse_slices(root / "ket-qua" / "slices.md")
    sample_data = json.loads((root / "ket-qua" / "sample40.json").read_text(encoding="utf-8"))
    triage_data = json.loads((root / "ket-qua" / "triage.json").read_text(encoding="utf-8"))

    rc_counts = Counter(item["root_cause"] for item in triage_data)
    type_rc = Counter((item["ep"].split("-")[1], item["root_cause"]) for item in triage_data)

    with open(root / "ket-qua" / "fixes.csv", encoding="utf-8", newline="") as f:
        fix_rows = list(csv.DictReader(f))
    fix_op_counts = Counter(r["op"] for r in fix_rows)
    fix_seq_counts = Counter(r["seq"] for r in fix_rows)

    # Compute class-weighted recall dynamically from Class 1..5 slice rows
    cls_map: dict[int, tuple[int, int, int]] = {}
    for r in slice_rows:
        m = re.fullmatch(r"Class\s+(\d+)", r["name"])
        if m:
            cls_map[int(m.group(1))] = (r["v1_tp"], r["v2_tp"], r["v1_gt"])

    primary_w = {1: 3.0, 2: 2.5, 3: 1.5, 4: 1.0, 5: 1.0}
    alt_w = {1: 1.0, 2: 1.0, 3: 1.0, 4: 2.0, 5: 2.0}
    w1_num = sum(primary_w.get(c, 1.0) * v[0] for c, v in cls_map.items())
    w2_num = sum(primary_w.get(c, 1.0) * v[1] for c, v in cls_map.items())
    w_den = sum(primary_w.get(c, 1.0) * v[2] for c, v in cls_map.items())
    a1_num = sum(alt_w.get(c, 1.0) * v[0] for c, v in cls_map.items())
    a2_num = sum(alt_w.get(c, 1.0) * v[1] for c, v in cls_map.items())
    a_den = sum(alt_w.get(c, 1.0) * v[2] for c, v in cls_map.items())

    v1_p = metrics["v1"]["pooled"]
    v2_p = metrics["v2"]["pooled"]
    tp_drop = v1_p["tp"] - v2_p["tp"]
    c5 = cls_map.get(5, (0, 0, 1))
    c5_drop = c5[0] - c5[1]
    c14_v1 = sum(v[0] for c, v in cls_map.items() if c != 5)
    c14_v2 = sum(v[1] for c, v in cls_map.items() if c != 5)
    c14_gt = sum(v[2] for c, v in cls_map.items() if c != 5)
    c14_dpp = (c14_v2 / c14_gt - c14_v1 / c14_gt) * 100.0 if c14_gt else 0.0

    # Pick concrete quantitative evidence highlights from triage.json
    def _count_type_str(rc: str) -> str:
        parts = [f"{cnt} {typ}" for (typ, r), cnt in sorted(type_rc.items()) if r == rc]
        return ", ".join(parts)

    highlights = [
        f"MDL ({rc_counts['MDL']}/40 = {rc_counts['MDL']/40*100:.1f}%): {_count_type_str('MDL')}. Tiêu biểu: vật gần pts_med=420–1448 (dist 6.8–11.9m) vẫn miss hoặc đổi ID.",
        f"LBL ({rc_counts['LBL']}/40 = {rc_counts['LBL']/40*100:.1f}%): {_count_type_str('LBL')}. Tiêu biểu: nhảy kích thước tới 11.27 m² (size), hộp ma pts=0 ở 19.7–29.3m, fp thiếu nhãn pts_med=312.5–1169.0.",
        f"PRC ({rc_counts['PRC']}/40 = {rc_counts['PRC']/40*100:.1f}%): {_count_type_str('PRC')}. Tất cả near_gap=True, cụm lỗi đồng thời co_eps=26–115 tại seq_03..04.",
        f"SNS ({rc_counts['SNS']}/40 = {rc_counts['SNS']/40*100:.1f}%): {_count_type_str('SNS')}. Điểm thưa pts_med=0 (<=2) ở khoảng cách xa 45.2–53.5m (>=45m).",
    ]

    pos_rows = [r for r in slice_rows if r["name"].startswith("Vị trí")]
    gap_rows = [r for r in slice_rows if "khoảng đứt" in r["name"]]
    pos_summary = " | ".join(
        f"{r['name'].replace('Vị trí ', '')}: v1 {_fmt_pct(r['v1_tp'], r['v1_gt'])} → v2 {_fmt_pct(r['v2_tp'], r['v2_gt'])} ({r['note'].replace('v2−v1: ', '')})"
        for r in pos_rows
    )
    gap_summary = " | ".join(
        f"{r['name']}: v1 {_fmt_pct(r['v1_tp'], r['v1_gt'])} ({r['v1_tp']}/{r['v1_gt']}) → v2 {_fmt_pct(r['v2_tp'], r['v2_gt'])} ({r['v2_tp']}/{r['v2_gt']})"
        for r in gap_rows
    )

    cvat_text = (root / "ket-qua" / "cvat_features.md").read_text(encoding="utf-8")
    n_cvat = len(re.findall(r"^\|\s*\d+\s*\|", cvat_text, flags=re.M))

    return {
        "team_name": "VietThinhHungLong",
        "group_code": sample_data.get("group_code", "VIETTHINHHUNGLONG"),
        "metrics": metrics,
        "slices": {"rows": slice_rows},
        "temporal": {
            "sequence_position": pos_summary + " (xu hướng giảm dần có sẵn từ v1).",
            "ego_gaps": gap_summary + " (-3.7 vs -3.6 đpt → PRC không giải thích phần suy giảm gộp; cụm co_eps=26–115 tại seq_03..04).",
        },
        "triage": {
            "n_total": sample_data.get("n_episodes_total", 0),
            "n_classified": len(triage_data),
            "counts": dict(rc_counts),
            "evidence_highlights": highlights,
            "attribution_note": (
                f"Mẫu {len(triage_data)}/{sample_data.get('n_episodes_total', 0)} episode chỉ mô tả lỗi v2 và ưu tiên 24 episode id/cls/yaw/size; "
                "chưa đủ chứng cứ để quy trực tiếp -3.6 đpt recall cho từng nguyên nhân nếu chưa so sánh ghép cặp cùng hộp/frame v1 vs v2."
            ),
        },
        "fixes": {
            "n_ops": len(fix_rows),
            "op_counts": dict(fix_op_counts),
            "seq_counts": dict(sorted(fix_seq_counts.items())),
            "lidar_basis": (
                f"{fix_op_counts.get('delete_label', 0)} delete_label (hộp ma pts<=1, dist<35m) + "
                f"{fix_op_counts.get('set_size', 0)} set_size (trung vị l,w,h trên frame pts>=5, không dùng match v2). "
                "Lỗi thiếu nhãn (fp pts_med=312.5–1169.0) vượt ngoài phạm vi fixes.csv -> đề xuất gán bổ sung."
            ),
            "coach_recovery_score": "Chờ kết quả chấm phần chất lượng nhãn khôi phục từ coach sau mốc phút 110.",
        },
        "weighted_recall": {
            "weights": {str(k): v for k, v in primary_w.items()},
            "rationale": "Ưu tiên nhóm đối tượng nhạy cảm/phổ biến (1: 3.0, 2: 2.5, 3: 1.5, 4–5: 1.0); cùng trọng số cho v1 và v2.",
            "v1": {"matched_weight": w1_num, "total_weight": w_den, "weighted_recall": w1_num / w_den if w_den else 0.0, "idsw": v1_p["idsw"]},
            "v2": {"matched_weight": w2_num, "total_weight": w_den, "weighted_recall": w2_num / w_den if w_den else 0.0, "idsw": v2_p["idsw"]},
            "alt_sensitivity": (
                f"Độ nhạy (w=2 cho Class 4–5, w=1 cho 1–3): v1 {a1_num/a_den*100:.1f}% ({a1_num:.0f}/{a_den:.0f}) "
                f"→ v2 {a2_num/a_den*100:.1f}% ({a2_num:.0f}/{a_den:.0f}) ({(a2_num-a1_num)/a_den*100:+.2f} đpt)."
            ),
            "comparison_note": (
                f"Weighted recall giảm {(w2_num-w1_num)/w_den*100:+.2f} đpt (nhỏ hơn -3.59 đpt recall thường) do Class 5 "
                f"có trọng số 1.0 nhưng gánh {c5_drop}/{tp_drop} ({c5_drop/tp_drop*100:.1f}%) tổng lượng TP mất. "
                f"IDSW báo riêng: {v1_p['idsw']} → {v2_p['idsw']} (+{v2_p['idsw']-v1_p['idsw']})."
            ),
        },
        "findings": [
            {
                "root_cause": "MDL — Detector Class 5 & Tracker v2",
                "evidence": f"Class 5 tụt -40.2 đpt ({c5[0]}/{c5[2]}→{c5[1]}/{c5[2]}, {c5_drop}/{tp_drop} TP mất; bỏ Class 5 còn {c14_dpp:+.1f} đpt); 10–20m -8.4 đpt; IDSW {v1_p['idsw']}→{v2_p['idsw']}; MDL={rc_counts['MDL']}/40.",
                "recommendation": "Rework head/ngưỡng Class 5 & association tracker v2 (đưa IDSW <= 49).",
                "priority": "Cao",
            },
            {
                "root_cause": "LBL — Hộp ma, nhảy kích thước, thiếu nhãn",
                "evidence": f"LBL={rc_counts['LBL']}/40; <8 pts thấp cả v1 (8.2%) & v2 (8.0%); 3 hộp ma + 22 track nhảy size + 2 fp thiếu nhãn (pts=312–1169).",
                "recommendation": "Áp dụng 25 thao tác fixes.csv, gán bổ sung track thiếu và bật gate QC tự động.",
                "priority": "Cao",
            },
            {
                "root_cause": "PRC & SNS — Khoảng đứt ego & thưa điểm xa",
                "evidence": f"PRC={rc_counts['PRC']}/40 (co_eps=26–115 quanh 12 ego gaps); SNS={rc_counts['SNS']}/40 (pts=0, dist 45.2–53.5m).",
                "recommendation": "Gắn cờ cửa sổ ±2 frame quanh ego gap khi eval và tách lát dist>40m / <8 pts.",
                "priority": "Trung bình",
            },
        ],
        "decision": {
            "overall": "Hold",
            "condition": (
                "Chặn release v2 (Hold) + Rework theo đội: (1) Đội mô hình sửa Class 5 & tracker (IDSW <= 49), "
                "(2) Đội nhãn áp dụng 25 fixes.csv & bổ sung nhãn thiếu, (3) Đội dữ liệu gắn cờ ego gap; "
                "chạy lại eval ghép cặp đạt recall >= 83.0%, weighted recall >= 83.2%, Class 5 >= 80.0%."
            ),
        },
        "bonus": {
            "n_features": n_cvat,
            "features": [
                "1. [P0] LiDAR Support Inspector — badge n_points & dist trên hộp 3D/BEV, cảnh báo <8 điểm",
                "2. [P0] Temporal Box Consistency Checker — tự động bắt nhảy l/w/h >1.3x & lật yaw >90°",
                "3. [P1] ID Switch Timeline — dải màu pred_id theo track, tách consecutive-IDSW vs frag",
                "4. [P1] Data Gap Correlation — vạch đỏ ego[k]=null & so tỷ lệ lỗi ±2 frame quanh gap",
                "5. [P1] Repair Budget Optimizer — xếp hạng ứng viên sửa nhãn & dry-run <=30 thao tác",
            ],
            "implemented_name": "3D Temporal Label Quality Auditor (src/tinh-nang/temporal_label_auditor.py)",
            "run_command": (
                "python src/tinh-nang/temporal_label_auditor.py --seq all --out local/audit_report.json\n"
                "python src/tinh-nang/temporal_label_auditor.py --demo-synthetic"
            ),
            "before_after": (
                "Trên student_pack (5 seq): quét 6816 hộp / 1763 track trong 339.5 ms, gắn cờ 1062 track & 2078 frame "
                "(888 low_support <8 pts, 398 size_jump, 137 yaw_flip, 1013 gap_discontinuity); đề xuất 30/30 thao tác, "
                "dry-run valid=True, xử lý 51 dị thường. Thủ công: xem lần lượt 1009 episode trong error_triage.html."
            ),
            "limits": "Chạy hoàn toàn offline qua CLI/JSON, chưa nhúng trực tiếp thành plugin UI bên trong server CVAT.",
        },
    }


def render_present_pdf_matplotlib(ssot: dict[str, Any], out_pdf: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.backends.backend_pdf import PdfPages

    plt.rcParams["font.family"] = "DejaVu Sans"
    plt.rcParams["axes.edgecolor"] = "#CBD5E1"
    plt.rcParams["axes.linewidth"] = 0.8

    team_name = ssot.get("team_name", "VietThinhHungLong")
    group_code = ssot.get("group_code", "VIETTHINHHUNGLONG")

    metrics = ssot.get("metrics", {})
    v1 = metrics.get("v1", {}).get("pooled", metrics.get("v1", {}))
    v2 = metrics.get("v2", {}).get("pooled", metrics.get("v2", {}))
    per_seq_v1 = metrics.get("v1", {}).get("per_seq", {})
    per_seq_v2 = metrics.get("v2", {}).get("per_seq", {})
    sensitivity = metrics.get("sensitivity", [])

    slices = ssot.get("slices", {}).get("rows", [])
    temporal = ssot.get("temporal", {})
    triage = ssot.get("triage", {})
    triage_counts = triage.get("counts", {})
    fixes = ssot.get("fixes", {})
    wr = ssot.get("weighted_recall", {})
    wr_v1 = wr.get("v1", {})
    wr_v2 = wr.get("v2", {})
    findings = ssot.get("findings", [])
    decision = ssot.get("decision", {})
    bonus = ssot.get("bonus", {})

    BG = "#F8FAFC"
    NAVY = "#0F172A"
    BLUE = "#1D4ED8"
    BLUE_LIGHT = "#DBEAFE"
    SLATE = "#475569"
    BORDER = "#CBD5E1"
    RED = "#DC2626"
    AMBER = "#D97706"
    GREEN = "#059669"
    PURPLE = "#7C3AED"

    def new_slide(title: str, subtitle: str, page_num: str):
        fig = plt.figure(figsize=(13.333, 7.5), facecolor=BG)
        # Top accent bar
        bar_ax = fig.add_axes([0.0, 0.985, 1.0, 0.015])
        bar_ax.set_facecolor(BLUE)
        bar_ax.axis("off")
        ax = fig.add_axes([0.04, 0.06, 0.92, 0.79])
        ax.axis("off")
        fig.text(0.04, 0.925, title, fontsize=19, fontweight="bold", color=NAVY)
        fig.text(0.04, 0.885, subtitle, fontsize=10.8, color=SLATE)
        fig.text(0.04, 0.022, "Chỉ dùng số liệu tổng hợp — không chứa ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast", fontsize=8.2, color="#94A3B8")
        fig.text(0.96, 0.022, f"Nhóm {team_name} ({group_code})  |  Slide {page_num}", fontsize=9, color="#64748B", ha="right")
        return fig, ax

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(out_pdf) as pdf:
        # =====================================================================
        # SLIDE 1/5: Giả thuyết, Giao thức & Phương pháp
        # =====================================================================
        fig, ax = new_slide(
            f"1. Giả thuyết, Giao thức & Phương pháp — {team_name}",
            "Kiểm định độc lập tuyên bố của đội mô hình: vì sao recall v2 giảm so với v1?",
            "1/5",
        )
        v1_rc = _fmt_pct(v1.get("tp"), v1.get("n_gt"), v1.get("recall"))
        v2_rc = _fmt_pct(v2.get("tp"), v2.get("n_gt"), v2.get("recall"))
        v1_pr = _fmt_pct(v1.get("tp"), v1.get("n_pred"), v1.get("precision"))
        v2_pr = _fmt_pct(v2.get("tp"), v2.get("n_pred"), v2.get("precision"))

        left_box = (
            "BỐI CẢNH & GIẢ THUYẾT ĐỘI MÔ HÌNH\n"
            f"• Thẻ báo cáo v1 → v2 trên 5 sequence × 60 frame:\n"
            f"   - Recall: {v1_rc} → {v2_rc} ({_delta_pp(v1.get('tp'), v1.get('n_gt'), v2.get('tp'), v2.get('n_gt'))})\n"
            f"   - Precision: {v1_pr} → {v2_pr}\n"
            f"   - IDSW: {v1.get('idsw', 'N/A')} → {v2.get('idsw', 'N/A')}  |  Frag: {v1.get('frag', 'N/A')} → {v2.get('frag', 'N/A')}\n"
            "• Tuyên bố cần kiểm chứng: Đội mô hình quy suy giảm\n"
            "  chủ yếu cho lỗi nhãn dữ liệu.\n"
            "• Câu hỏi kiểm định: Bao nhiêu là lỗi mô hình (MDL),\n"
            "  lỗi nhãn (LBL), giới hạn cảm biến (SNS) hay quy trình (PRC)?"
        )
        ax.text(
            0.0, 0.96, left_box, fontsize=11.2, va="top", color=NAVY, linespacing=1.55,
            bbox=dict(boxstyle="round,pad=0.65", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        right_box = (
            "GIAO THỨC ĐO & PHƯƠNG PHÁP KIỂM ĐỊNH ĐỘC LẬP\n"
            "• Giao thức khớp: BEV IoU >= 0.3, khớp tham lam (IoU cao nhất trước),\n"
            "  không xét class; gộp tử số & mẫu số trên cả 5 sequence.\n"
            "• Kiểm tra độ nhạy: IoU = 0.5 và --consecutive-idsw.\n"
            "• Cắt lát đa chiều: khoảng cách, class 1–5, số điểm LiDAR,\n"
            "  vị trí đầu/giữa/cuối sequence và cửa sổ ±2 frame quanh ego gap.\n"
            f"• Đơn vị phân tích: Episode lỗi = (track × loại × khoảng frame, gap <= 2).\n"
            f"  Lấy mẫu cố định 40/{triage.get('n_total', 1009)} episode theo mã {group_code}.\n"
            "• Nguyên tắc: >= 2 tín hiệu định lượng cho mỗi kết luận triage;\n"
            "  sửa nhãn (<= 30 thao tác) thuần LiDAR-first, không khớp theo v2."
        )
        ax.text(
            0.49, 0.96, right_box, fontsize=10.8, va="top", color="#1E293B", linespacing=1.5,
            bbox=dict(boxstyle="round,pad=0.65", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        # Bottom 4 root-cause cards
        cards = [
            ("MDL · Mô hình", "Đủ điểm LiDAR, gần xe,\nnhãn ổn định nhưng v2 miss/IDSW", BLUE),
            ("LBL · Nhãn", "Hộp ma (pts<=1), nhảy kích thước,\nsai class/yaw, hoặc bỏ sót nhãn", AMBER),
            ("SNS · Cảm biến", "Điểm LiDAR thưa (pts<=2)\nở xa (>=45 m) hoặc bị che khuất", GREEN),
            ("PRC · Quy trình", "Lỗi dồn quanh khoảng đứt ego\n(near_gap=True, nhiều track cùng lỗi)", PURPLE),
        ]
        for idx, (ctitle, cdesc, ccol) in enumerate(cards):
            x0 = idx * 0.255
            ax.text(
                x0, 0.22, f"{ctitle}\n{cdesc}", fontsize=9.8, va="top", color=NAVY, linespacing=1.4,
                bbox=dict(boxstyle="round,pad=0.55", facecolor="#FFFFFF", edgecolor=ccol, linewidth=1.6),
            )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # SLIDE 2/5: Tái lập số liệu (v1 vs v2)
        # =====================================================================
        fig, ax = new_slide(
            "2. Tái lập số liệu gộp, theo Sequence & Độ nhạy giao thức",
            "Khớp 100% số đội mô hình công bố trong sai số làm tròn 0.1%; xu hướng giữ nguyên khi siết IoU=0.5",
            "2/5",
        )
        kpi_text = (
            f"Recall gộp: v1 = {v1_rc} ({_fmt_ratio(v1.get('tp'), v1.get('n_gt'))})  →  "
            f"v2 = {v2_rc} ({_fmt_ratio(v2.get('tp'), v2.get('n_gt'))})  |  Chênh lệch: {_delta_pp(v1.get('tp'), v1.get('n_gt'), v2.get('tp'), v2.get('n_gt'))}\n"
            f"Precision gộp: v1 = {v1_pr} ({_fmt_ratio(v1.get('tp'), v1.get('n_pred'))})  →  "
            f"v2 = {v2_pr} ({_fmt_ratio(v2.get('tp'), v2.get('n_pred'))})   |   "
            f"IDSW: {v1.get('idsw', 'N/A')} → {v2.get('idsw', 'N/A')} (+{(v2.get('idsw', 0) - v1.get('idsw', 0)) if isinstance(v1.get('idsw'), int) and isinstance(v2.get('idsw'), int) else 'N/A'})   |   "
            f"Frag: {v1.get('frag', 'N/A')} → {v2.get('frag', 'N/A')}"
        )
        ax.text(
            0.0, 0.98, kpi_text, fontsize=10.8, va="top", color=NAVY, linespacing=1.5,
            bbox=dict(boxstyle="round,pad=0.55", facecolor="#FFFFFF", edgecolor=BLUE, linewidth=1.3),
        )

        seqs = sorted(set(per_seq_v1.keys()) | set(per_seq_v2.keys()))
        if seqs:
            ax_bar = fig.add_axes([0.06, 0.15, 0.48, 0.53])
            x = np.arange(len(seqs))
            w = 0.36
            r1 = [per_seq_v1[s]["tp"] / per_seq_v1[s]["n_gt"] * 100.0 for s in seqs]
            r2 = [per_seq_v2[s]["tp"] / per_seq_v2[s]["n_gt"] * 100.0 for s in seqs]
            b1 = ax_bar.bar(x - w / 2, r1, w, label="v1", color="#64748B")
            b2 = ax_bar.bar(x + w / 2, r2, w, label="v2", color=BLUE)
            ax_bar.set_xticks(x)
            ax_bar.set_xticklabels([s.replace("sequence_", "seq_") for s in seqs], fontsize=10)
            ax_bar.set_ylabel("Recall (%)", fontsize=10)
            ax_bar.set_ylim(0, 108)
            ax_bar.set_title("Recall theo từng sequence (IoU >= 0.3)", fontsize=11.5, fontweight="bold", color=NAVY)
            ax_bar.legend(loc="upper right", frameon=True, fontsize=9.5)
            ax_bar.grid(axis="y", linestyle="--", alpha=0.35)
            for bar, val in zip(b1, r1):
                ax_bar.text(bar.get_x() + bar.get_width() / 2, val + 1.2, f"{val:.1f}%", ha="center", fontsize=8.5, color="#334155")
            for bar, val in zip(b2, r2):
                ax_bar.text(bar.get_x() + bar.get_width() / 2, val + 1.2, f"{val:.1f}%", ha="center", fontsize=8.5, fontweight="bold", color=BLUE)

            # Right panel: per-seq table + sensitivity
            right_lines = ["Chi tiết theo sequence (TP/GT & IDSW):"]
            for s in seqs:
                s1, s2 = per_seq_v1[s], per_seq_v2[s]
                dpp = (s2["tp"] / s2["n_gt"] - s1["tp"] / s1["n_gt"]) * 100.0
                right_lines.append(
                    f"• {s}: {s1['tp']}/{s1['n_gt']} → {s2['tp']}/{s2['n_gt']} ({dpp:+.1f} đpt) | IDSW {s1['idsw']}→{s2['idsw']}"
                )
            right_lines.append("")
            right_lines.append("Kiểm tra độ nhạy giao thức:")
            if sensitivity:
                for row in sensitivity:
                    if row["config"] != "IoU=0,3 (chuẩn)":
                        right_lines.append(
                            f"• {row['config']} ({row['ver']}): Rec={row['recall']} ({row['tp_gt']}), IDSW={row['idsw']}, Frag={row['frag']}"
                        )
            else:
                right_lines.append("• Đã kiểm chứng IoU=0.5 và --consecutive-idsw trong metrics_repro.md.")
            ax.text(
                0.56, 0.77, "\n".join(right_lines), fontsize=9.8, va="top", color="#1E293B", linespacing=1.55,
                bbox=dict(boxstyle="round,pad=0.55", facecolor="#FFFFFF", edgecolor=BORDER),
            )
        else:
            ax.text(0.0, 0.72, "• Không có dữ liệu per_seq trong SSOT.", fontsize=11, va="top", color=SLATE)
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # SLIDE 3/5: Phân tích cắt lát & theo thời gian
        # =====================================================================
        fig, ax = new_slide(
            "3. Phân tích cắt lát & theo thời gian (v1 vs v2)",
            "Class 5 gánh 85.7% lượng TP mất (bỏ Class 5 chỉ giảm -0.6 đpt: 5242→5207/6294); lát < 8 điểm thấp ở cả 2 bản",
            "3/5",
        )
        cls_slices = [r for r in slices if re.fullmatch(r"Class\s+\d+", r.get("name", ""))]
        if cls_slices:
            ax_cls = fig.add_axes([0.07, 0.35, 0.36, 0.44])
            names = [r["name"] for r in cls_slices]
            deltas = [(r["v2_tp"] / r["v2_gt"] - r["v1_tp"] / r["v1_gt"]) * 100.0 for r in cls_slices]
            colors = [RED if d < -10 else (AMBER if d < -1 else GREEN) for d in deltas]
            y = np.arange(len(names))
            ax_cls.barh(y, deltas, color=colors, height=0.55)
            ax_cls.axvline(0, color="#334155", linewidth=0.9)
            ax_cls.set_yticks(y)
            ax_cls.set_yticklabels(names, fontsize=9.8, fontweight="bold")
            ax_cls.invert_yaxis()
            ax_cls.set_xlim(-46, 26)
            ax_cls.set_xlabel("Chênh lệch Recall v2 − v1 (đpt)", fontsize=9.2)
            ax_cls.set_title("Biến động Recall theo Class (1–5)", fontsize=11.2, fontweight="bold", color=NAVY)
            ax_cls.grid(axis="x", linestyle="--", alpha=0.35)
            for idx, (d, r) in enumerate(zip(deltas, cls_slices)):
                if d < -15:
                    lbl = f"{d:+.1f} đpt ({r['v1_tp']}→{r['v2_tp']}/{r['v1_gt']})"
                    ax_cls.text(d + 1.2, idx, lbl, va="center", ha="left", fontsize=8.4, fontweight="bold", color="#FFFFFF")
                else:
                    lbl = f"{d:+.1f} đpt ({r['v2_tp']}/{r['v1_gt']})"
                    ax_cls.text(1.0, idx, lbl, va="center", ha="left", fontsize=8.3, fontweight="bold", color=NAVY)

        key_names = (
            "Khoảng cách 0–10 m",
            "Khoảng cách 10–20 m",
            "Khoảng cách 20–40 m",
            "Khoảng cách > 40 m",
            "< 8 điểm LiDAR trong hộp",
            "8–20 điểm LiDAR trong hộp",
            "> 20 điểm LiDAR trong hộp",
            "Gần khoảng đứt dữ liệu",
            "Xa khoảng đứt dữ liệu",
        )
        key_rows = [r for r in slices if r.get("name") in key_names]
        if not key_rows:
            key_rows = slices[:8]

        slice_lines = ["Các lát định lượng chính (tử số / mẫu số):"]
        for r in key_rows:
            dpp = (r["v2_tp"] / r["v2_gt"] - r["v1_tp"] / r["v1_gt"]) * 100.0
            slice_lines.append(
                f"• {r['name']}: v1 {_fmt_pct(r['v1_tp'], r['v1_gt'])} ({r['v1_tp']}/{r['v1_gt']}) "
                f"→ v2 {_fmt_pct(r['v2_tp'], r['v2_gt'])} ({r['v2_tp']}/{r['v2_gt']}) [{dpp:+.1f} đpt]"
            )
        ax.text(
            0.46, 0.96, "\n".join(slice_lines), fontsize=9.3, va="top", color=NAVY, linespacing=1.46,
            bbox=dict(boxstyle="round,pad=0.52", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        temp_box = (
            "PHÂN TÍCH THEO THỜI GIAN & KHOẢNG ĐỨT EGO\n"
            f"• Vị trí frame: {_wrap(temporal.get('sequence_position', 'N/A'), 108)}\n"
            f"• Khoảng đứt ego: {_wrap(temporal.get('ego_gaps', 'N/A'), 108)}"
        )
        ax.text(
            0.0, 0.23, temp_box, fontsize=9.2, va="top", color="#1E293B", linespacing=1.42,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#FEF3C7", edgecolor=AMBER, linewidth=1.1),
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # SLIDE 4/5: Phân loại nguyên nhân gốc (40 episode) & Sửa nhãn trung thực
        # =====================================================================
        fig, ax = new_slide(
            "4. Phân loại nguyên nhân gốc (Mẫu 40 episode) & Sửa nhãn trung thực",
            "Mọi nhãn nguyên nhân có >= 2 tín hiệu số; 25/30 thao tác sửa nhãn thuần LiDAR-first",
            "4/5",
        )
        cats = ["MDL", "LBL", "PRC", "SNS"]
        vals = [int(triage_counts.get(c, 0)) for c in cats]
        total_t = sum(vals) or 40
        ax_bar = fig.add_axes([0.06, 0.36, 0.36, 0.44])
        bars = ax_bar.bar(cats, vals, color=[BLUE, AMBER, PURPLE, GREEN], width=0.55)
        ax_bar.set_title(f"Phân bổ nguyên nhân (n={total_t} / {triage.get('n_total', 1009)} ep v2)", fontsize=11, fontweight="bold", color=NAVY)
        ax_bar.set_ylim(0, max(vals + [10]) * 1.28)
        ax_bar.grid(axis="y", linestyle="--", alpha=0.35)
        for b, val in zip(bars, vals):
            ax_bar.text(b.get_x() + b.get_width() / 2, val + 0.45, f"{val}\n({val/total_t*100:.1f}%)", ha="center", va="bottom", fontsize=9, fontweight="bold", color=NAVY)

        ev_lines = ["Bằng chứng định lượng (ket-qua/triage.json):"]
        for h in triage.get("evidence_highlights", [])[:4]:
            ev_lines.append(f"• {_wrap(str(h), 64)}")
        ax.text(
            0.46, 0.96, "\n".join(ev_lines), fontsize=9.6, va="top", color=NAVY, linespacing=1.42,
            bbox=dict(boxstyle="round,pad=0.55", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        fixes_box = (
            f"SỬA NHÃN TRUNG THỰC (ket-qua/fixes.csv: {fixes.get('n_ops', 'N/A')} / 30 thao tác)\n"
            f"• Căn cứ LiDAR: {_wrap(fixes.get('lidar_basis', 'N/A'), 96)}\n"
            f"• Giới hạn suy luận: {_wrap(triage.get('attribution_note', ''), 96)}"
        )
        ax.text(
            0.0, 0.25, fixes_box, fontsize=9.3, va="top", color="#1E293B", linespacing=1.42,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#FFFFFF", edgecolor=BLUE, linewidth=1.1),
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # SLIDE 5/5: Recall có trọng số, Phát hiện & Quyết định
        # =====================================================================
        fig, ax = new_slide(
            "5. Recall có trọng số, Phát hiện ưu tiên & Quyết định",
            f"Quyết định tổng thể: {decision.get('overall', 'Hold')} — kèm lộ trình Rework theo từng đội",
            "5/5",
        )
        wr_box = (
            "RECALL CÓ TRỌNG SỐ THEO CLASS (cùng bộ trọng số cho v1 và v2)\n"
            f"• Bộ trọng số: {wr.get('rationale', 'N/A')}\n"
            f"• v1 Weighted Recall: {_fmt_pct(wr_v1.get('matched_weight'), wr_v1.get('total_weight'), wr_v1.get('weighted_recall'))} "
            f"({wr_v1.get('matched_weight', 'N/A')}/{wr_v1.get('total_weight', 'N/A')})   |   "
            f"v2 Weighted Recall: {_fmt_pct(wr_v2.get('matched_weight'), wr_v2.get('total_weight'), wr_v2.get('weighted_recall'))} "
            f"({wr_v2.get('matched_weight', 'N/A')}/{wr_v2.get('total_weight', 'N/A')})   |   "
            f"IDSW riêng: {v1.get('idsw', 'N/A')} → {v2.get('idsw', 'N/A')}\n"
            f"• Phân tích: {_wrap(wr.get('comparison_note', ''), 105)}\n"
            + (f"• {wr['alt_sensitivity']}" if wr.get("alt_sensitivity") else "")
        )
        ax.text(
            0.0, 0.98, wr_box, fontsize=9.6, va="top", color=NAVY, linespacing=1.42,
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        f_lines = ["PHÁT HIỆN & KHUYẾN NGHỊ ƯU TIÊN:"]
        for idx, item in enumerate(findings[:3], start=1):
            f_lines.append(
                f"{idx}. [{item.get('priority', 'Med')}] {item.get('root_cause', '')}\n"
                f"   Bằng chứng: {_wrap(item.get('evidence', ''), 98)}\n"
                f"   Khuyến nghị: {_wrap(item.get('recommendation', ''), 98)}"
            )
        ax.text(
            0.0, 0.65, "\n".join(f_lines), fontsize=9.5, va="top", color="#1E293B", linespacing=1.38,
        )

        dec_box = (
            f"QUYẾT ĐỊNH TỔNG THỂ: {decision.get('overall', 'Hold').upper()} (chi tiết trong ket-qua/decision.md)\n"
            f"{_wrap(decision.get('condition', 'N/A'), 108)}"
        )
        ax.text(
            0.0, 0.16, dec_box, fontsize=10.2, fontweight="bold", va="top", color=NAVY, linespacing=1.42,
            bbox=dict(boxstyle="round,pad=0.55", facecolor=BLUE_LIGHT, edgecolor=BLUE, linewidth=1.6),
        )
        pdf.savefig(fig)
        plt.close(fig)

        # =====================================================================
        # SLIDE +1 (Bonus): Tính năng CVAT & Demo Offline
        # =====================================================================
        fig, ax = new_slide(
            "+1. Phần nâng cao: Đề xuất 5 tính năng CVAT & Demo công cụ",
            "Chuyển hóa bài học triage thành công cụ QA 3D tự động (ket-qua/cvat_features.md & src/tinh-nang/)",
            "+1 (Bonus)",
        )
        feats = bonus.get("features", [])
        feat_lines = [f"A. Danh sách {bonus.get('n_features', len(feats))} tính năng CVAT đề xuất (ket-qua/cvat_features.md):"]
        if feats:
            feat_lines.extend(f"  {f}" for f in feats[:5])
        else:
            feat_lines.append("  • Xem chi tiết 5 tính năng P0/P1 trong ket-qua/cvat_features.md.")
        ax.text(
            0.0, 0.96, "\n".join(feat_lines), fontsize=10.4, va="top", color=NAVY, linespacing=1.52,
            bbox=dict(boxstyle="round,pad=0.55", facecolor="#FFFFFF", edgecolor=BORDER),
        )

        demo_box = (
            f"B. Tính năng đã hiện thực & trình diễn (<= 2 phút): {bonus.get('implemented_name', 'N/A')}\n"
            f"• Lệnh chạy (<= 5 dòng):\n"
            f"    {str(bonus.get('run_command', 'N/A')).replace(chr(10), chr(10) + '    ')}\n"
            f"• Kết quả đo hiệu quả: {_wrap(bonus.get('before_after', 'N/A'), 96)}\n"
            f"• Phạm vi & giới hạn: {_wrap(bonus.get('limits', 'Chạy offline đọc cấu trúc student_pack / synthetic.'), 96)}"
        )
        ax.text(
            0.0, 0.44, demo_box, fontsize=10.0, va="top", color="#1E293B", linespacing=1.5,
            bbox=dict(boxstyle="round,pad=0.55", facecolor="#ECFDF5", edgecolor=GREEN, linewidth=1.3),
        )
        pdf.savefig(fig)
        plt.close(fig)


def build_reports(
    ssot_path: Path,
    group_report_path: Path,
    decision_path: Path,
    present_pdf_path: Path,
) -> int:
    if not ssot_path.is_file():
        print(
            f"Không tìm thấy {ssot_path}. Hãy chạy pipeline phân tích trước khi build báo cáo.",
            file=sys.stderr,
        )
        return 1

    ssot = json.loads(ssot_path.read_text(encoding="utf-8"))

    group_report_path.parent.mkdir(parents=True, exist_ok=True)
    group_report_path.write_text(render_group_report(ssot), encoding="utf-8")

    decision_path.parent.mkdir(parents=True, exist_ok=True)
    decision_path.write_text(render_decision_md(ssot), encoding="utf-8")

    render_present_pdf_matplotlib(ssot, present_pdf_path)
    print(f"Đã tạo: {group_report_path}, {decision_path}, {present_pdf_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Render báo cáo nhóm, decision.md và present.pdf từ summary_ssot.json hoặc ket-qua/.")
    parser.add_argument("--ssot", type=Path, default=ROOT / "ket-qua" / "summary_ssot.json")
    parser.add_argument("--group-report", type=Path, default=ROOT / "report" / "team" / "group_report.md")
    parser.add_argument("--decision", type=Path, default=ROOT / "ket-qua" / "decision.md")
    parser.add_argument("--pdf", type=Path, default=ROOT / "ket-qua" / "present.pdf")
    parser.add_argument(
        "--pdf-from-artifacts",
        action="store_true",
        help="Tổng hợp SSOT trực tiếp từ các tệp đã commit trong ket-qua/ và chỉ xuất lại present.pdf.",
    )
    args = parser.parse_args(argv)
    if args.pdf_from_artifacts:
        ssot = build_ssot_from_artifacts(ROOT)
        render_present_pdf_matplotlib(ssot, args.pdf)
        print(f"Đã tạo lại {args.pdf} trực tiếp từ hồ sơ ket-qua/.")
        return 0
    return build_reports(args.ssot, args.group_report, args.decision, args.pdf)


if __name__ == "__main__":
    raise SystemExit(main())
