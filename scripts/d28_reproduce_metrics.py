#!/usr/bin/env python3
"""Tái lập chỉ số v1 và v2 (Day 28) hoàn toàn offline bằng evalkit.core.

Tính chỉ số gộp 5 sequence và từng sequence cho v1, v2 tại:
  - iou=0.3, consecutive_idsw=False (giao thức chuẩn)
  - iou=0.5, consecutive_idsw=False (kiểm tra độ nhạy ngưỡng IoU)
  - iou=0.3, consecutive_idsw=True  (kiểm tra độ nhạy cách đếm IDSW)

So sánh với student_pack/model_report.json (nếu có) hoặc baseline công bố,
tính chênh lệch tuyệt đối và tương đối, xuất ket-qua/metrics_repro.md và
cập nhật local/summary_ssot.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, count_seq, find_pack, load_seq, match_all, summarize  # noqa: E402

# Baseline công bố công khai từ templates/metrics_repro.md (dùng khi model_report.json thiếu trường)
PUBLISHED_BASELINE = {
    "v1": {"recall": 0.834, "precision": 0.968, "idsw": 49, "frag": 207},
    "v2": {"recall": 0.798, "precision": 0.959, "idsw": 94, "frag": 225},
}


def _fmt_pct(val: float) -> str:
    return f"{val * 100:.1f}%".replace(".", ",")


def _fmt_signed_pp(delta: float) -> str:
    sign = "+" if delta >= 0 else "-"
    return f"{sign}{abs(delta) * 100:.1f} đpt".replace(".", ",")


def _fmt_signed_int(delta: int) -> str:
    return f"{delta:+d}"


def _fmt_rel(delta: float, base: float) -> str:
    if base == 0:
        return "N/A"
    rel = delta / base * 100.0
    sign = "+" if rel >= 0 else "-"
    return f"{sign}{abs(rel):.1f}%".replace(".", ",")


def _load_baseline(pack: Path) -> tuple[dict, str]:
    report_path = pack / "model_report.json"
    if report_path.is_file():
        rep = json.loads(report_path.read_text(encoding="utf-8"))
        versions = rep.get("versions", {})
        baseline = {}
        for ver in ("v1", "v2"):
            pooled = versions.get(ver, {}).get("pooled", {})
            baseline[ver] = {
                k: pooled.get(k, PUBLISHED_BASELINE[ver][k])
                for k in ("recall", "precision", "idsw", "frag")
            }
        return baseline, str(report_path)
    return {ver: dict(vals) for ver, vals in PUBLISHED_BASELINE.items()}, "published_baseline"


def evaluate_protocol(pack: Path, iou: float, consecutive_idsw: bool) -> dict:
    """Tính chỉ số gộp và theo sequence cho cả v1 và v2 tại một cấu hình giao thức."""
    out = {}
    for ver, is_v1 in (("v1", True), ("v2", False)):
        items = []
        per_seq = {}
        for seq_name in SEQS:
            seq = load_seq(seq_name, pack=pack, v1=is_v1)
            matched = match_all(seq, iou=iou)
            items.append((seq, matched))
            cnt = count_seq(seq, matched, consecutive_idsw=consecutive_idsw)
            cnt["recall"] = cnt["tp"] / cnt["n_gt"] if cnt["n_gt"] else float("nan")
            cnt["precision"] = cnt["tp"] / cnt["n_pred"] if cnt["n_pred"] else float("nan")
            per_seq[seq_name] = cnt
        pooled = summarize(items, consecutive_idsw=consecutive_idsw)
        out[ver] = {"pooled": pooled, "per_seq": per_seq}
    return out


def compute_deltas(std_res: dict, baseline: dict) -> dict:
    """Tính chênh lệch tuyệt đối và tương đối giữa kết quả đo (IoU=0.3) và baseline."""
    deltas = {}
    for ver in ("v1", "v2"):
        got = std_res[ver]["pooled"]
        pub = baseline[ver]
        ver_d = {}
        for k in ("recall", "precision", "idsw", "frag"):
            abs_d = got[k] - pub[k]
            rel_d = (abs_d / pub[k]) if pub[k] != 0 else None
            ver_d[k] = {
                "published": pub[k],
                "measured": got[k],
                "abs_delta": abs_d,
                "rel_delta": rel_d,
            }
        deltas[ver] = ver_d
    return deltas


def _explain_delta(metric: str, ver: str, abs_d: float, std_res: dict, iou05_res: dict, consec_res: dict) -> str:
    if metric in ("recall", "precision"):
        if abs(abs_d) < 0.0015:
            return "Khớp công bố trong sai số làm tròn 0,1% (IoU=0,3, tham lam)."
        alt = iou05_res[ver]["pooled"][metric]
        return f"Lệch so với công bố; thử IoU=0,5 cho {_fmt_pct(alt)}."
    if metric == "idsw":
        if abs_d == 0:
            return "Khớp công bố; đếm mọi lần đổi pred ID trên track nhãn."
        consec_val = consec_res[ver]["pooled"]["idsw"]
        return f"Đếm không liền kề; nếu chỉ đếm frame liền kề (--consecutive-idsw) = {consec_val}."
    if abs_d == 0:
        return "Khớp công bố; tổng (số đoạn khớp - 1) trên các track nhãn."
    return f"Tổng (số đoạn khớp - 1); IoU=0,5 cho {iou05_res[ver]['pooled']['frag']}."


def render_markdown(
    team_name: str,
    std_res: dict,
    iou05_res: dict,
    consec_res: dict,
    deltas: dict,
) -> str:
    lines = [
        f"# Tái lập số liệu — Nhóm {team_name}",
        "",
        "Lệnh đã chạy (dán nguyên văn):",
        "",
        "```",
        "python -m evalkit --metrics all --v1",
        "python -m evalkit --metrics all",
        "python -m evalkit --metrics all --v1 --iou 0.5",
        "python -m evalkit --metrics all --iou 0.5",
        "python -m evalkit --metrics all --v1 --consecutive-idsw",
        "python -m evalkit --metrics all --consecutive-idsw",
        "```",
        "",
        "## Gộp 5 sequence",
        "",
        "| Chỉ số | Bản | Đội mô hình công bố | Nhóm đo | Chênh lệch | Tử số / mẫu số | Giải thích chênh lệch |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    rows_spec = [
        ("Recall", "recall", True),
        ("Precision", "precision", True),
        ("IDSW", "idsw", False),
        ("Frag", "frag", False),
    ]
    for label, key, is_pct in rows_spec:
        for ver in ("v1", "v2"):
            d = deltas[ver][key]
            pooled = std_res[ver]["pooled"]
            if is_pct:
                pub_s = _fmt_pct(d["published"])
                got_s = _fmt_pct(d["measured"])
                diff_s = f"{_fmt_signed_pp(d['abs_delta'])} (rel {_fmt_rel(d['abs_delta'], d['published'])})"
                num_den = f"{pooled['tp']}/{pooled['n_gt']}" if key == "recall" else f"{pooled['tp']}/{pooled['n_pred']}"
            else:
                pub_s = str(int(d["published"]))
                got_s = str(int(d["measured"]))
                diff_s = f"{_fmt_signed_int(int(d['abs_delta']))} (rel {_fmt_rel(d['abs_delta'], d['published'])})"
                rule = "đổi pred ID trên track nhãn (kể cả cách quãng)" if key == "idsw" else "tổng (số đoạn khớp − 1) trên track nhãn"
                num_den = f"{int(d['measured'])} ({rule})"
            expl = _explain_delta(key, ver, d["abs_delta"], std_res, iou05_res, consec_res)
            lines.append(f"| {label} | {ver} | {pub_s} | {got_s} | {diff_s} | {num_den} | {expl} |")

    lines.extend([
        "",
        "Recall = TP / số hộp nhãn. Precision = TP / số hộp dự đoán. IDSW và Frag là số đếm sự kiện, ghi số đếm và cách đếm vào cột bằng chứng.",
        "",
    ])

    for ver in ("v1", "v2"):
        lines.extend([
            f"## Theo sequence ({ver})",
            "",
            "| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ])
        for seq_name in SEQS:
            c = std_res[ver]["per_seq"][seq_name]
            rc = f"{_fmt_pct(c['recall'])} ({c['tp']}/{c['n_gt']})"
            pr = f"{_fmt_pct(c['precision'])} ({c['tp']}/{c['n_pred']})"
            lines.append(
                f"| {seq_name} | {c['n_gt']} | {c['n_pred']} | {c['tp']} | {rc} | {pr} | {c['idsw']} | {c['frag']} |"
            )
        lines.append("")

    lines.extend([
        "## Thử nghiệm độ nhạy (IoU = 0,5 & `--consecutive-idsw`)",
        "",
        "| Cấu hình | Bản | TP/GT | Recall | TP/Pred | Precision | IDSW | Frag |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for cfg_name, res in (
        ("IoU=0,3 (chuẩn)", std_res),
        ("IoU=0,5", iou05_res),
        ("IoU=0,3 + consecutive-idsw", consec_res),
    ):
        for ver in ("v1", "v2"):
            p = res[ver]["pooled"]
            lines.append(
                f"| {cfg_name} | {ver} | {p['tp']}/{p['n_gt']} | {_fmt_pct(p['recall'])} | "
                f"{p['tp']}/{p['n_pred']} | {_fmt_pct(p['precision'])} | {p['idsw']} | {p['frag']} |"
            )

    lines.extend([
        "",
        "## Giao thức đã kiểm",
        "",
        "- Ngưỡng IoU: `0,3` (chuẩn công bố); đã kiểm thêm `0,5`.",
        "- Cách khớp: Tham lam theo BEV IoU cao nhất trước (`evalkit.core.match_boxes`).",
        "- Có xét class không: Không (khớp hình học BEV 2D, bỏ qua `z`, `h` và `cls`).",
        "- Cách gộp sequence: Cộng tử số và mẫu số trên 5 sequence rồi mới chia (`evalkit.core.summarize`).",
        "- Nếu có số không khớp công bố: Đối chiếu hai phép thử `IoU=0,5` và `--consecutive-idsw` ở bảng độ nhạy phía trên.",
        "",
    ])
    return "\n".join(lines)


def update_ssot(ssot_path: Path, payload: dict) -> None:
    ssot_path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    if ssot_path.is_file():
        data = json.loads(ssot_path.read_text(encoding="utf-8"))
    data["metrics_repro"] = payload
    ssot_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", help="Đường dẫn tới student_pack/ (mặc định tự tìm hoặc D28_PACK)")
    ap.add_argument("--out", default=str(ROOT / "ket-qua" / "metrics_repro.md"), help="Tệp Markdown đầu ra")
    ap.add_argument("--ssot", default=str(ROOT / "local" / "summary_ssot.json"), help="Tệp summary_ssot.json")
    ap.add_argument("--team", default="<tên>", help="Tên nhóm hiển thị ở tiêu đề")
    args = ap.parse_args(argv)

    try:
        pack = find_pack(args.pack)
    except FileNotFoundError as exc:
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    baseline, baseline_src = _load_baseline(pack)
    std_res = evaluate_protocol(pack, iou=0.3, consecutive_idsw=False)
    iou05_res = evaluate_protocol(pack, iou=0.5, consecutive_idsw=False)
    consec_res = evaluate_protocol(pack, iou=0.3, consecutive_idsw=True)
    deltas = compute_deltas(std_res, baseline)

    md = render_markdown(args.team, std_res, iou05_res, consec_res, deltas)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")

    update_ssot(
        Path(args.ssot),
        {
            "pack_path": str(pack),
            "baseline_source": baseline_src,
            "iou_0_3": std_res,
            "iou_0_5": iou05_res,
            "consecutive_idsw": consec_res,
            "deltas": deltas,
        },
    )
    print(f"Đã ghi {out_path} và cập nhật {args.ssot}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
