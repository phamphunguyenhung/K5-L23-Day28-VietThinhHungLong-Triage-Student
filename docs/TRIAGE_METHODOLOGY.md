# Triage Methodology: Quantitative Root-Cause Classification (Day 28)

## 1. Purpose and Core Principles

This document defines the quantitative, multi-signal methodology for classifying error episodes into one of four root causes:

- **`MDL` (Model):** Limitations or failures of the 3D object detector/tracker (missed detections despite sufficient LiDAR evidence, false positives on background/clutter, class confusion, heading/size regression errors, or tracker ID switches).
- **`LBL` (Label):** Ground-truth annotation errors in `labels.csv` (missing annotations on clear LiDAR objects, ghost/spurious boxes with near-zero LiDAR support, wrong class/size/yaw, or broken/merged label tracks).
- **`SNS` (Sensor):** Physical sensor limitations (extreme range sparsity, heavy occlusion, low LiDAR point return `pts_med` / `pts_min`, or motion/return degradation).
- **`PRC` (Process / Data Pipeline):** Temporal or data-pipeline artifacts (sequence gaps `near_gap == True` where `ego[k]` is `None`, timestamp discontinuities, coordinate/ego-motion synchronization issues, or systemic annotation/ingest pipeline rules).

### Non-Negotiable Rules
1. **Multi-Signal Requirement:** Every classification MUST be supported by **at least two independent quantitative signals** (e.g., `pts_med` + `dist` + `score`, or `lab_size_jump` + `pts_med` + `iou`).
2. **No Single-Signal Shortcuts:** Never assign `root_cause` solely by episode `type` (e.g., assuming all `id` episodes are `MDL`, all `miss` are `MDL`, or all `fp` are `MDL`).
3. **Numeric Evidence Mandate:** Every `evidence` string in `ket-qua/triage.json` MUST contain at least one numeric digit (`\d+`) and cite the measured values used for the decision.
4. **Honesty in Label Repair:** Label fixes (`fixes.csv`) are derived strictly from LiDAR point-cloud geometry and track consistency, never by matching `v2` predictions.

---

## 2. Available Quantitative Signals (`evalkit/episodes.py`)

| Signal | Field | Definition & Diagnostic Role |
| :--- | :--- | :--- |
| LiDAR Support | `pts_med`, `pts_min` | Median / minimum LiDAR points inside the 3D box across episode frames. Separates real objects (`pts_med >= 5`) from ghost labels or extreme sensor sparsity (`pts_med <= 2`). |
| Distance | `dist` | Median distance (m) from ego vehicle. Contextualizes point sparsity (`dist > 50 m` naturally lowers `pts_med`). |
| Ego / Data Gap | `near_gap` | `True` if any episode frame is within `±1` frame of a missing ego-pose gap (`ego[k] is None`). Strong indicator of `PRC` for `id`/`miss` episodes. |
| Model Confidence | `score` | Mean prediction confidence (`0.0–1.0`). Low `score` (`< 0.35`) with high `pts_med` points to `MDL`; high `score` (`>= 0.50`) on an `fp` with high `pts_med` strongly suggests `LBL` (unlabeled object). |
| BEV IoU | `iou` | Mean BEV IoU of matched `(label, pred)` pairs (`>= 0.3` threshold). Moderate IoU (`0.3–0.5`) with large `lab_size_jump` or `lab_yaw_jump` points to `LBL` vs steady box geometry pointing to `MDL`. |
| Label Stability | `lab_size_jump`, `lab_yaw_jump` | Max frame-to-frame jump in `l*w` (`m²`) or `yaw` (`deg`) on the label track in `[f0-2, f1+2]`. Abrupt jumps (`lab_size_jump > 1.5 m²` or `lab_yaw_jump > 45°`) indicate `LBL`. |
| Kinematics & Track | `speed`, `track_len`, `n_frames` | Ego-compensated speed (`m/s`), total track length, and episode duration. Short `track_len` (`<= 3`) or static `fp` with `pts_med == 0` helps separate `LBL`/`MDL`. |
| Co-occurrence | `co_eps` | Count of overlapping episodes in the same sequence. High `co_eps` near `near_gap` indicates systemic `PRC` rather than isolated `MDL`. |

---

## 3. Multi-Signal Quantitative Decision Checklist

Use **at least 2 independent signals** from the table below before assigning a `root_cause`.

### A. `miss` (Label box has no matched prediction, `side = L`)
| Candidate Cause | Primary Quantitative Signals | Secondary Confirming Signals |
| :--- | :--- | :--- |
| **`SNS` (Sensor)** | `pts_med <= 2` (or `pts_min == 0`) AND `dist >= 45 m` | `n_frames <= 3` at track birth/death; `near_gap == False`; low point density in BEV. |
| **`LBL` (Label)** | `pts_med <= 1` AND `dist < 35 m` (ghost/empty box) **OR** `lab_size_jump > 2.0 m²` / `lab_yaw_jump > 60°` causing IoU `< 0.3` | `track_len <= 3` or label box drifts away from LiDAR cluster in BEV. |
| **`PRC` (Process)** | `near_gap == True` AND (`co_eps >= 2` or episode starts/ends at gap boundary) | `pts_med >= 5` and `dist < 45 m` (object clearly visible in LiDAR, dropped during gap/sync). |
| **`MDL` (Model)** | `pts_med >= 5` AND `dist < 45 m` AND `near_gap == False` | `lab_size_jump <= 1.0 m²`, `lab_yaw_jump <= 20°`; object is well-supported in LiDAR but missed by detector. |

### B. `fp` (Prediction box has no matched label, `side = P`)
| Candidate Cause | Primary Quantitative Signals | Secondary Confirming Signals |
| :--- | :--- | :--- |
| **`LBL` (Label)** | `pts_med >= 5` AND `score >= 0.45` AND clear object cluster in BEV | `n_frames >= 3`, `dist < 50 m`, `near_gap == False` (real object omitted by annotator). |
| **`MDL` (Model)** | `pts_med <= 2` (background/clutter) **OR** (`score < 0.35` AND `n_frames <= 2`) | Duplicate/offset box near an already-labeled track (`co_eps >= 1`) with IoU `< 0.3`. |
| **`SNS` (Sensor)** | `pts_med <= 2` AND `dist >= 50 m` with sparse/multipath returns | Transient `n_frames == 1–2` at extreme range or rain/ground-clutter return. |
| **`PRC` (Process)** | `near_gap == True` AND `pts_med >= 5` AND `co_eps >= 2` | Label track truncated at gap boundary while prediction continues across the gap. |

### C. `id` (Track ID switch on label `L` or prediction `P`)
| Candidate Cause | Primary Quantitative Signals | Secondary Confirming Signals |
| :--- | :--- | :--- |
| **`PRC` (Process)** | `near_gap == True` within `±1` frame of switch | `co_eps >= 2`; multiple tracks switch IDs at the exact same gap frame. |
| **`LBL` (Label)** | `side == "P"` (multiple `other_ids` on a continuous pred track) AND `pts_med >= 5` AND `near_gap == False` | Label track was split/fragmented into 2+ IDs with gapless LiDAR continuity (`track_len` short on one fragment). |
| **`MDL` (Model)** | `side == "L"` (continuous label track matched to multiple pred IDs) AND `near_gap == False` | `pts_med >= 5`, `lab_size_jump <= 1.0 m²`, `lab_yaw_jump <= 20°`; tracker dropped/re-initialized pred ID. |
| **`SNS` (Sensor)** | `pts_min <= 1` at the switch frame AND `dist >= 40 m` | Brief occlusion/dropout (`1–2` frames) caused tracker coasting timeout. |

### D. `cls` / `yaw` / `size` (Matched pair with attribute disagreement, `side = L`)
| Candidate Cause | Primary Quantitative Signals | Secondary Confirming Signals |
| :--- | :--- | :--- |
| **`LBL` (Label)** | `lab_size_jump > 1.5 m²` (for `size`) OR `lab_yaw_jump > 45°` (for `yaw`) OR `lab_lwh` violates physical class bounds (for `cls`) | `pts_med >= 5` and BEV LiDAR point extent matches `pred_lwh` / opposite orientation rather than `lab_lwh`. |
| **`MDL` (Model)** | `lab_size_jump <= 1.0 m²` AND `lab_yaw_jump <= 20°` AND `pts_med >= 5` | `score < 0.50` or `iou` in `0.30–0.55`; label track is temporally consistent while `pred_lwh`/`pred_cls` fluctuates. |
| **`SNS` (Sensor)** | `pts_med <= 3` AND `dist >= 45 m` | Sparse L-shape/partial LiDAR return makes heading (`180°` flip) or full length (`l`) ambiguous for both model and annotator. |
| **`PRC` (Process)** | `near_gap == True` OR systematic class/coordinate offset across `co_eps >= 2` | Attribute flips immediately across a sequence gap or ego-frame reset. |

---

## 4. Tie-Breaking Rule (When Two Causes Are Plausible)

When two hypotheses both satisfy at least one signal and cannot be completely separated from summary statistics alone:

1. **Select the Provisional `root_cause`:**
   - If `near_gap == True` and `co_eps >= 2`, prefer **`PRC`** as provisional (systemic pipeline/gap effect takes precedence over isolated model/sensor failure).
   - Else if `pts_med <= 2` and `dist >= 45 m`, prefer **`SNS`** as provisional (insufficient physical evidence to blame `MDL` or `LBL` fairly).
   - Else if `lab_size_jump > 1.5 m²` or `lab_yaw_jump > 45°` or (`type == "fp"` and `pts_med >= 5` and `score >= 0.45`), prefer **`LBL`** as provisional.
   - Otherwise, prefer **`MDL`** as provisional.

2. **Mandatory `evidence` Documentation for Ties:**
   You MUST record **all three** elements in the `evidence` string:
   - **Observed numeric signals** (at least 2 numbers, e.g., `pts_med=4, dist=46.2m, score=0.38`).
   - **Alternative plausible cause** (e.g., `alt: SNS vs MDL`).
   - **Distinguishing check** needed to resolve the tie (e.g., `check BEV point spread at f=24-27 to verify occlusion vs detector miss`).

**Example Tie-Break Evidence:**
> `"pts_med=3, dist=47.5m, n_frames=4, near_gap=False; provisional SNS (alt: MDL) — distinguishing test: inspect BEV cluster density at frames 18-21 to separate partial occlusion (SNS) from low-confidence miss (MDL)."`
