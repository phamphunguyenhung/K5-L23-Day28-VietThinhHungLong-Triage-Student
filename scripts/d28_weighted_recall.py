# @status: ACTIVE_SSOT
# @ttl: permanent
# @owner: agent-08
# @created: 2026-12-15
# @expires: never
"""Compute per-class and safety-weighted recall for Day 28 (v1 vs v2).

100% offline, zero network/API calls, zero hardcoded VinFast metrics.
Keeps IDSW strictly separate from recall and uses identical positive weights
for both v1 and v2 across default and sensitivity schemes.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evalkit.core import SEQS, find_pack, load_seq, match_all, summarize  # noqa: E402

DEFAULT_SAFETY_WEIGHTS: dict[int, float] = {
    0: 1.0,  # Vehicle / Car (baseline)
    1: 3.0,  # Pedestrian / VRU (highest safety criticality)
    2: 2.5,  # Cyclist / Motorcyclist (VRU)
    3: 1.5,  # Truck / Bus / Large vehicle
}

SENSITIVITY_SCHEMES: dict[str, dict[int, float]] = {
    "safety_grounded": dict(DEFAULT_SAFETY_WEIGHTS),
    "uniform": {},  # 1.0 for every observed class
    "vru_heavy": {0: 1.0, 1: 4.0, 2: 3.0, 3: 1.5},
    "heavy_vehicle": {0: 1.0, 1: 2.5, 2: 2.0, 3: 2.0},
}


def compute_class_counts(items: list[tuple[dict[str, Any], dict[str, Any]]]) -> dict[int, dict[str, Any]]:
    """Pool TP_c and N_c across sequences for each GT class."""
    counts: dict[int, dict[str, int]] = {}
    for seq, match in items:
        labels = seq["labels"]
        lab_match = match["lab_match"]
        cls_arr = np.asarray(labels["cls"], dtype=int)
        for c in np.unique(cls_arr):
            cid = int(c)
            mask = cls_arr == cid
            n_gt = int(mask.sum())
            tp = int((lab_match[mask] >= 0).sum())
            entry = counts.setdefault(cid, {"tp": 0, "n_gt": 0})
            entry["tp"] += tp
            entry["n_gt"] += n_gt

    out: dict[int, dict[str, Any]] = {}
    for cid in sorted(counts):
        tp = counts[cid]["tp"]
        n_gt = counts[cid]["n_gt"]
        out[cid] = {
            "tp": tp,
            "n_gt": n_gt,
            "recall": (tp / n_gt) if n_gt > 0 else float("nan"),
        }
    return out


def resolve_weights(classes: list[int], base_weights: dict[int, float]) -> dict[str, float]:
    """Resolve strictly positive weights for all observed classes."""
    resolved: dict[str, float] = {}
    for cid in sorted(classes):
        w = float(base_weights.get(cid, 1.0))
        if not math.isfinite(w) or w <= 0.0:
            raise ValueError(f"Weight for class {cid} must be finite and > 0, got {w}")
        resolved[str(cid)] = w
    return resolved


def compute_weighted_recall(
    per_class: dict[int, dict[str, Any]],
    weights: dict[int, float],
) -> dict[str, Any]:
    """Compute weighted numerator, weighted denominator, and weighted recall."""
    resolved = resolve_weights(list(per_class.keys()), weights)
    w_num = 0.0
    w_den = 0.0
    for cid, stats in per_class.items():
        w = resolved[str(cid)]
        w_num += w * float(stats["tp"])
        w_den += w * float(stats["n_gt"])
    w_recall = (w_num / w_den) if w_den > 0.0 else float("nan")
    return {
        "weights": resolved,
        "weighted_numerator": round(w_num, 6),
        "weighted_denominator": round(w_den, 6),
        "weighted_recall": w_recall,
    }


def _evaluate_single_version(
    items: list[tuple[dict[str, Any], dict[str, Any]]],
    weights: dict[int, float],
    consecutive_idsw: bool,
) -> dict[str, Any]:
    pooled = summarize(items, consecutive_idsw=consecutive_idsw)
    per_class = compute_class_counts(items)
    weighted = compute_weighted_recall(per_class, weights)
    return {
        "unweighted": {
            "tp": pooled["tp"],
            "n_gt": pooled["n_gt"],
            "n_pred": pooled["n_pred"],
            "recall": pooled["recall"],
            "precision": pooled["precision"],
            "idsw": pooled["idsw"],
            "frag": pooled["frag"],
        },
        "per_class": {str(k): v for k, v in per_class.items()},
        "weighted": weighted,
    }


def evaluate_versions(
    v1_items: list[tuple[dict[str, Any], dict[str, Any]]],
    v2_items: list[tuple[dict[str, Any], dict[str, Any]]],
    weights: dict[int, float] | None = None,
    consecutive_idsw: bool = False,
) -> dict[str, Any]:
    """Evaluate v1 and v2 with identical positive weights + sensitivity analysis."""
    active_weights = dict(DEFAULT_SAFETY_WEIGHTS if weights is None else weights)
    v1_res = _evaluate_single_version(v1_items, active_weights, consecutive_idsw)
    v2_res = _evaluate_single_version(v2_items, active_weights, consecutive_idsw)

    # Ensure identical class-weight mapping across v1 and v2
    all_classes = sorted(
        {int(c) for c in v1_res["per_class"]} | {int(c) for c in v2_res["per_class"]}
    )
    shared_weights = resolve_weights(all_classes, active_weights)
    v1_res["weighted"] = compute_weighted_recall(
        {int(k): v for k, v in v1_res["per_class"].items()},
        {int(k): v for k, v in shared_weights.items()},
    )
    v2_res["weighted"] = compute_weighted_recall(
        {int(k): v for k, v in v2_res["per_class"].items()},
        {int(k): v for k, v in shared_weights.items()},
    )

    delta_unweighted_pp = (v2_res["unweighted"]["recall"] - v1_res["unweighted"]["recall"]) * 100.0
    delta_weighted_pp = (
        v2_res["weighted"]["weighted_recall"] - v1_res["weighted"]["weighted_recall"]
    ) * 100.0

    sensitivity: dict[str, Any] = {}
    v1_pc = {int(k): v for k, v in v1_res["per_class"].items()}
    v2_pc = {int(k): v for k, v in v2_res["per_class"].items()}
    for scheme_name, scheme_weights in SENSITIVITY_SCHEMES.items():
        w_map = resolve_weights(all_classes, scheme_weights)
        w_int = {int(k): v for k, v in w_map.items()}
        s_v1 = compute_weighted_recall(v1_pc, w_int)
        s_v2 = compute_weighted_recall(v2_pc, w_int)
        s_delta_pp = (s_v2["weighted_recall"] - s_v1["weighted_recall"]) * 100.0
        sensitivity[scheme_name] = {
            "weights": w_map,
            "v1_weighted_recall": s_v1["weighted_recall"],
            "v2_weighted_recall": s_v2["weighted_recall"],
            "delta_weighted_pp": round(s_delta_pp, 4),
            "delta_vs_unweighted_pp": round(s_delta_pp - delta_unweighted_pp, 4),
        }

    return {
        "versions": {"v1": v1_res, "v2": v2_res},
        "comparison": {
            "delta_unweighted_pp": round(delta_unweighted_pp, 4),
            "delta_weighted_pp": round(delta_weighted_pp, 4),
            "delta_shift_pp": round(delta_weighted_pp - delta_unweighted_pp, 4),
            "idsw_v1": v1_res["unweighted"]["idsw"],
            "idsw_v2": v2_res["unweighted"]["idsw"],
            "delta_idsw": v2_res["unweighted"]["idsw"] - v1_res["unweighted"]["idsw"],
        },
        "sensitivity": sensitivity,
    }


def _build_synthetic_demo() -> tuple[
    list[tuple[dict[str, Any], dict[str, Any]]],
    list[tuple[dict[str, Any], dict[str, Any]]],
]:
    """Deterministic in-memory synthetic sequences for offline smoke testing."""
    def make_seq(name: str, v1: bool) -> dict[str, Any]:
        # 4 frames, 4 GT boxes (cls 0, 0, 1, 2)
        gt_boxes = np.array([
            [10.0, 0.0, 0.0, 4.2, 1.9, 1.5, 0.0],
            [20.0, 2.0, 0.0, 4.2, 1.9, 1.5, 0.0],
            [8.0, -1.5, 0.0, 0.8, 0.7, 1.7, 0.0],
            [15.0, 3.0, 0.0, 1.8, 0.8, 1.6, 0.0],
        ], dtype=float)
        labels = {
            "frame": np.array([0, 1, 2, 3], dtype=int),
            "ts": np.array([0, 100, 200, 300], dtype=np.int64),
            "id": np.array([1, 1, 2, 3], dtype=int),
            "box": gt_boxes,
            "cls": np.array([0, 0, 1, 2], dtype=int),
        }
        if v1:
            # v1 misses cls 2 (idx 3)
            pred_idx = [0, 1, 2]
            pred_ids = [10, 10, 20]
        else:
            # v2 hits cls 0,0,2 but misses cls 1 (pedestrian) and switches pred_id on track 1
            pred_idx = [0, 1, 3]
            pred_ids = [10, 11, 30]
        preds = {
            "frame": labels["frame"][pred_idx],
            "ts": labels["ts"][pred_idx],
            "id": np.array(pred_ids, dtype=int),
            "box": gt_boxes[pred_idx],
            "cls": labels["cls"][pred_idx],
            "score": np.full(len(pred_idx), 0.9, dtype=float),
        }
        return {
            "name": name,
            "version": "v1" if v1 else "v2",
            "n_frames": 4,
            "ts": [0, 100, 200, 300],
            "ego": [None, np.eye(3), np.eye(3), np.eye(3)],
            "gaps": [],
            "labels": labels,
            "preds": preds,
            "support": {},
            "pred_src": "pred_v1" if v1 else "pred",
        }

    v1_items = [(s := make_seq("synthetic_01", True), match_all(s, 0.3))]
    v2_items = [(s := make_seq("synthetic_01", False), match_all(s, 0.3))]
    return v1_items, v2_items


def _parse_weights_arg(raw: str | None) -> dict[int, float] | None:
    if raw is None:
        return None
    p = Path(raw)
    data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else json.loads(raw)
    return {int(k): float(v) for k, v in data.items()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack", help="Path to student_pack/ (or set D28_PACK)")
    ap.add_argument("--iou", type=float, default=0.3, help="BEV IoU threshold (default 0.3)")
    ap.add_argument("--consecutive-idsw", action="store_true", help="Count only consecutive-frame IDSW")
    ap.add_argument("--weights", help="JSON dict or path mapping class ID -> positive weight")
    ap.add_argument("--out", default="local/summary_ssot.json", help="Output JSON path")
    ap.add_argument("--demo-synthetic", action="store_true", help="Run on synthetic in-memory demo (no student_pack)")
    args = ap.parse_args(argv)

    custom_weights = _parse_weights_arg(args.weights)

    if args.demo_synthetic:
        v1_items, v2_items = _build_synthetic_demo()
        data_source = "synthetic_demo"
        seq_names = ["synthetic_01"]
    else:
        try:
            pack_dir = find_pack(args.pack)
        except FileNotFoundError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            print("Hint: pass --demo-synthetic for offline unit verification without student_pack/.", file=sys.stderr)
            return 2
        v1_items, v2_items = [], []
        for seq_name in SEQS:
            s1 = load_seq(seq_name, pack=pack_dir, v1=True)
            s2 = load_seq(seq_name, pack=pack_dir, v1=False)
            v1_items.append((s1, match_all(s1, args.iou)))
            v2_items.append((s2, match_all(s2, args.iou)))
        data_source = str(pack_dir)
        seq_names = list(SEQS)

    result = evaluate_versions(
        v1_items,
        v2_items,
        weights=custom_weights,
        consecutive_idsw=args.consecutive_idsw,
    )
    payload = {
        "protocol": {
            "data_source": data_source,
            "seqs": seq_names,
            "iou": args.iou,
            "consecutive_idsw": args.consecutive_idsw,
        },
        **result,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    v1_w = payload["versions"]["v1"]["weighted"]
    v2_w = payload["versions"]["v2"]["weighted"]
    cmp = payload["comparison"]
    print(f"Saved weighted recall summary -> {out_path}")
    print(
        f"v1: unweighted={payload['versions']['v1']['unweighted']['recall']:.4f}, "
        f"weighted={v1_w['weighted_recall']:.4f} "
        f"(num={v1_w['weighted_numerator']:.2f}, den={v1_w['weighted_denominator']:.2f}), "
        f"IDSW={cmp['idsw_v1']}"
    )
    print(
        f"v2: unweighted={payload['versions']['v2']['unweighted']['recall']:.4f}, "
        f"weighted={v2_w['weighted_recall']:.4f} "
        f"(num={v2_w['weighted_numerator']:.2f}, den={v2_w['weighted_denominator']:.2f}), "
        f"IDSW={cmp['idsw_v2']}"
    )
    print(
        f"Delta (v2 - v1): unweighted={cmp['delta_unweighted_pp']:+.2f} pp, "
        f"weighted={cmp['delta_weighted_pp']:+.2f} pp, "
        f"shift={cmp['delta_shift_pp']:+.2f} pp, delta_IDSW={cmp['delta_idsw']:+d}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
