#!/usr/bin/env python3
"""Render Day 28 group report, decision doc, and 5+1 slide 16:9 PDF from summary_ssot.json.

100% offline, zero network calls, zero hardcoded VinFast metrics.
"""
from __future__ import annotations

import argparse
import json
import sys
import textwrap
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
        return f"{tp}/{total}"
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


def _wrap(text: str, width: int = 88) -> str:
    return "\n".join(textwrap.wrap(str(text), width=width)) if text else ""


def render_present_pdf_matplotlib(ssot: dict[str, Any], out_pdf: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    plt.rcParams["font.family"] = "DejaVu Sans"

    team_name = ssot.get("team_name", "VietThinhHungLong")
    group_code = ssot.get("group_code", "VIETTHINHHUNGLONG")

    metrics = ssot.get("metrics", {})
    v1 = metrics.get("v1", {}).get("pooled", metrics.get("v1", {}))
    v2 = metrics.get("v2", {}).get("pooled", metrics.get("v2", {}))
    per_seq_v1 = metrics.get("v1", {}).get("per_seq", {})
    per_seq_v2 = metrics.get("v2", {}).get("per_seq", {})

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

    def new_slide(title: str, subtitle: str, page_num: str):
        fig = plt.figure(figsize=(13.333, 7.5), facecolor="#F8FAFC")
        ax = fig.add_axes([0.04, 0.06, 0.92, 0.84])
        ax.axis("off")
        fig.text(0.04, 0.93, title, fontsize=20, fontweight="bold", color="#0F172A")
        fig.text(0.04, 0.89, subtitle, fontsize=11, color="#475569")
        fig.text(0.96, 0.025, f"{team_name} ({group_code}) | Slide {page_num}", fontsize=9, color="#64748B", ha="right")
        return fig, ax

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    with PdfPages(out_pdf) as pdf:
        # Slide 1: Overview & Reproduced Metrics (v1 vs v2)
        fig, ax = new_slide(
            f"Day 28 Error Triage — {team_name}",
            "1. Tái lập chỉ số gộp & theo sequence (v1 vs v2, BEV IoU >= 0.3)",
            "1/5",
        )
        v1_rc = _fmt_pct(v1.get("tp"), v1.get("n_gt"), v1.get("recall"))
        v2_rc = _fmt_pct(v2.get("tp"), v2.get("n_gt"), v2.get("recall"))
        v1_pr = _fmt_pct(v1.get("tp"), v1.get("n_pred"), v1.get("precision"))
        v2_pr = _fmt_pct(v2.get("tp"), v2.get("n_pred"), v2.get("precision"))
        summary_box = (
            f"Recall gộp: v1 = {v1_rc} ({_fmt_ratio(v1.get('tp'), v1.get('n_gt'))})  →  "
            f"v2 = {v2_rc} ({_fmt_ratio(v2.get('tp'), v2.get('n_gt'))})  ({_delta_pp(v1.get('tp'), v1.get('n_gt'), v2.get('tp'), v2.get('n_gt'))})\n"
            f"Precision gộp: v1 = {v1_pr} ({_fmt_ratio(v1.get('tp'), v1.get('n_pred'))})  →  "
            f"v2 = {v2_pr} ({_fmt_ratio(v2.get('tp'), v2.get('n_pred'))})\n"
            f"IDSW: v1 = {v1.get('idsw', 'N/A')}  →  v2 = {v2.get('idsw', 'N/A')}   |   "
            f"Frag: v1 = {v1.get('frag', 'N/A')}  →  v2 = {v2.get('frag', 'N/A')}"
        )
        ax.text(0.0, 0.92, summary_box, fontsize=12, va="top", color="#0F172A",
                bbox=dict(boxstyle="round,pad=0.6", facecolor="#FFFFFF", edgecolor="#CBD5E1"))

        seq_lines = ["So sánh theo sequence (Recall v1 → v2):"]
        seqs = sorted(set(per_seq_v1.keys()) | set(per_seq_v2.keys()))
        if seqs:
            for s in seqs[:6]:
                s1 = per_seq_v1.get(s, {})
                s2 = per_seq_v2.get(s, {})
                seq_lines.append(
                    f"  • {s}: v1={_fmt_pct(s1.get('tp'), s1.get('n_gt'), s1.get('recall'))} ({_fmt_ratio(s1.get('tp'), s1.get('n_gt'))}) "
                    f"→ v2={_fmt_pct(s2.get('tp'), s2.get('n_gt'), s2.get('recall'))} ({_fmt_ratio(s2.get('tp'), s2.get('n_gt'))}), "
                    f"IDSW: {s1.get('idsw', 'N/A')}→{s2.get('idsw', 'N/A')}"
                )
        else:
            seq_lines.append("  • Chưa có dữ liệu per_seq trong summary_ssot.json.")
        ax.text(0.0, 0.58, "\n".join(seq_lines), fontsize=11.5, va="top", color="#1E293B", linespacing=1.6)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 2: Slices & Temporal Analysis
        fig, ax = new_slide(
            "2. Phân tích cắt lát & theo thời gian",
            "Các lát dữ liệu làm đảo chiều kết luận, vị trí sequence và khoảng đứt ego",
            "2/5",
        )
        slice_lines = ["Các lát tiêu biểu (a/b):"]
        if slices:
            for sl in slices[:6]:
                slice_lines.append(
                    f"  • {sl.get('name', 'Slice')}: v1={_fmt_pct(sl.get('v1_tp'), sl.get('v1_gt'))} ({_fmt_ratio(sl.get('v1_tp'), sl.get('v1_gt'))}) "
                    f"vs v2={_fmt_pct(sl.get('v2_tp'), sl.get('v2_gt'))} ({_fmt_ratio(sl.get('v2_tp'), sl.get('v2_gt'))}) — {sl.get('note', '')}"
                )
        else:
            slice_lines.append("  • Chưa có dữ liệu lát trong summary_ssot.json.")
        ax.text(0.0, 0.94, "\n".join(slice_lines), fontsize=11, va="top", color="#0F172A", linespacing=1.5)

        temp_box = (
            f"Phân tích thời gian & khoảng đứt dữ liệu:\n"
            f"• Vị trí trong sequence: {_wrap(temporal.get('sequence_position', 'Chưa có dữ liệu.'), 95)}\n"
            f"• Khoảng đứt ego/timestamp: {_wrap(temporal.get('ego_gaps', 'Chưa có dữ liệu.'), 95)}"
        )
        ax.text(0.0, 0.38, temp_box, fontsize=11, va="top", color="#1E293B", linespacing=1.5,
                bbox=dict(boxstyle="round,pad=0.6", facecolor="#FFFFFF", edgecolor="#CBD5E1"))
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 3: Root Cause Triage (40 episodes)
        fig, ax = new_slide(
            "3. Phân loại nguyên nhân gốc (Mẫu 40 episode)",
            "Phân bổ MDL / LBL / SNS / PRC và giới hạn quy phần suy giảm recall",
            "3/5",
        )
        cats = ["MDL", "LBL", "SNS", "PRC"]
        vals = [int(triage_counts.get(c, 0)) for c in cats]
        ax_bar = fig.add_axes([0.06, 0.25, 0.38, 0.52])
        bars = ax_bar.bar(cats, vals, color=["#2563EB", "#D97706", "#059669", "#7C3AED"])
        ax_bar.set_title("Số episode theo nguyên nhân (n=40)", fontsize=12, fontweight="bold")
        ax_bar.set_ylim(0, max(vals + [10]) * 1.25)
        for b, val in zip(bars, vals):
            ax_bar.text(b.get_x() + b.get_width() / 2, val + 0.4, str(val), ha="center", fontweight="bold")

        ev_lines = ["Bằng chứng định lượng nổi bật:"]
        highlights = triage.get("evidence_highlights", [])
        if highlights:
            for h in highlights[:5]:
                ev_lines.append(f"• {_wrap(str(h), 58)}")
        else:
            ev_lines.append("• Xem chi tiết 40/40 episode trong ket-qua/triage.json.")
        ev_lines.append("")
        ev_lines.append(f"Lưu ý quy phần: {_wrap(triage.get('attribution_note', ''), 58)}")
        ax.text(0.48, 0.88, "\n".join(ev_lines), fontsize=10.5, va="top", color="#0F172A", linespacing=1.45)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 4: Fixes & Weighted Recall
        fig, ax = new_slide(
            "4. Sửa nhãn trung thực & Recall có trọng số theo class",
            "Thao tác dựa trên LiDAR (≤ 30) và so sánh recall có trọng số vs recall thường",
            "4/5",
        )
        fixes_text = (
            f"Sửa nhãn (ket-qua/fixes.csv):\n"
            f"• Số thao tác: {fixes.get('n_ops', 'N/A')} / 30\n"
            f"• Căn cứ LiDAR: {_wrap(fixes.get('lidar_basis', 'Chưa có dữ liệu.'), 90)}\n"
            f"• Phản hồi chất lượng: {fixes.get('coach_recovery_score', 'Chờ coach chấm sau mốc 110.')}"
        )
        ax.text(0.0, 0.94, fixes_text, fontsize=11, va="top", color="#0F172A", linespacing=1.5,
                bbox=dict(boxstyle="round,pad=0.6", facecolor="#FFFFFF", edgecolor="#CBD5E1"))

        wr_text = (
            f"Recall có trọng số theo class (cùng bộ trọng số cho v1 và v2):\n"
            f"• Lý do chọn trọng số: {_wrap(wr.get('rationale', 'Chưa có dữ liệu.'), 90)}\n"
            f"• v1 Weighted Recall: {_fmt_pct(wr_v1.get('matched_weight'), wr_v1.get('total_weight'), wr_v1.get('weighted_recall'))} "
            f"({wr_v1.get('matched_weight', 'N/A')}/{wr_v1.get('total_weight', 'N/A')}) | IDSW riêng: {v1.get('idsw', wr_v1.get('idsw', 'N/A'))}\n"
            f"• v2 Weighted Recall: {_fmt_pct(wr_v2.get('matched_weight'), wr_v2.get('total_weight'), wr_v2.get('weighted_recall'))} "
            f"({wr_v2.get('matched_weight', 'N/A')}/{wr_v2.get('total_weight', 'N/A')}) | IDSW riêng: {v2.get('idsw', wr_v2.get('idsw', 'N/A'))}\n"
            f"• So với recall thường: {_wrap(wr.get('comparison_note', ''), 90)}"
        )
        ax.text(0.0, 0.48, wr_text, fontsize=11, va="top", color="#1E293B", linespacing=1.5,
                bbox=dict(boxstyle="round,pad=0.6", facecolor="#FFFFFF", edgecolor="#CBD5E1"))
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 5: Findings & Decision
        fig, ax = new_slide(
            "5. Phát hiện chính, Khuyến nghị & Quyết định",
            f"Quyết định tổng thể: {decision.get('overall', 'Hold')}",
            "5/5",
        )
        f_lines = ["Phát hiện & Khuyến nghị ưu tiên:"]
        if findings:
            for idx, item in enumerate(findings[:4], start=1):
                f_lines.append(
                    f"  {idx}. [{item.get('priority', 'Med')}] {item.get('root_cause', '')}: "
                    f"{_wrap(item.get('evidence', ''), 75)} → {_wrap(item.get('recommendation', ''), 75)}"
                )
        else:
            f_lines.append("  • Chưa có phát hiện trong summary_ssot.json.")
        ax.text(0.0, 0.94, "\n".join(f_lines), fontsize=10.5, va="top", color="#0F172A", linespacing=1.45)

        dec_box = (
            f"QUYẾT ĐỊNH: {decision.get('overall', 'Hold')}\n"
            f"Điều kiện / việc cần làm: {_wrap(decision.get('condition', 'N/A'), 90)}"
        )
        ax.text(0.0, 0.25, dec_box, fontsize=12, fontweight="bold", va="top", color="#0F172A",
                bbox=dict(boxstyle="round,pad=0.7", facecolor="#E0F2FE", edgecolor="#0284C7"))
        pdf.savefig(fig)
        plt.close(fig)

        # Slide +1: Bonus CVAT Features & Demo
        fig, ax = new_slide(
            "+1. Phần nâng cao: Đề xuất & Demo tính năng CVAT",
            "Điểm cộng (+4 danh sách tính năng, +6 hiện thực offline trong src/tinh-nang/)",
            "+1 (Bonus)",
        )
        if bonus:
            b_lines = [
                f"• Danh sách đề xuất (`ket-qua/cvat_features.md`): {bonus.get('n_features', 'N/A')} tính năng.",
                f"• Tính năng đã hiện thực: {bonus.get('implemented_name', 'Chưa thực hiện')}",
                f"• Lệnh chạy (≤ 5 dòng): {bonus.get('run_command', 'N/A')}",
                f"• Hiệu quả trước/sau: {bonus.get('before_after', 'N/A')}",
            ]
        else:
            b_lines = [
                "• Không thực hiện phần nâng cao hoặc chưa có dữ liệu bonus trong summary_ssot.json.",
                "• Theo RUBRIC.md, không làm phần nâng cao không bị trừ điểm trong thang 100.",
            ]
        ax.text(0.0, 0.88, "\n".join(b_lines), fontsize=12, va="top", color="#0F172A", linespacing=1.8)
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
    parser = argparse.ArgumentParser(description="Render báo cáo nhóm, decision.md và present.pdf từ summary_ssot.json.")
    parser.add_argument("--ssot", type=Path, default=ROOT / "ket-qua" / "summary_ssot.json")
    parser.add_argument("--group-report", type=Path, default=ROOT / "report" / "team" / "group_report.md")
    parser.add_argument("--decision", type=Path, default=ROOT / "ket-qua" / "decision.md")
    parser.add_argument("--pdf", type=Path, default=ROOT / "ket-qua" / "present.pdf")
    args = parser.parse_args(argv)
    return build_reports(args.ssot, args.group_report, args.decision, args.pdf)


if __name__ == "__main__":
    raise SystemExit(main())
