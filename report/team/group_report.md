# Báo cáo gửi đội mô hình — Nhóm VietThinhHungLong (VIETTHINHHUNGLONG)

Một trang. Chỉ ghi số tổng hợp; không dán ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast.

## Kết luận ngắn (2 câu)

Recall gộp 5 sequence giảm từ **83,4% (`5683/6816`)** ở v1 xuống **79,8% (`5438/6816`)** ở v2 (**`-3,6` điểm phần trăm**, mất ròng `245` hộp TP), precision giảm từ **96,8% (`5683/5869`)** xuống **95,9% (`5438/5673`)**, đồng thời **IDSW tăng gần gấp đôi từ `49` lên `94`** (`+45`) và **Frag tăng từ `207` lên `225`** (`+18`), bác bỏ kết luận quy hoàn toàn suy giảm cho nhãn dữ liệu vì riêng **Class 5** tụt `-40,2` đpt (`441/522` → `231/522`, chiếm **`210/245 = 85,7%`** tổng lượng TP mất; bỏ Class 5 thì Class 1–4 chỉ giảm `-0,6` đpt từ `5242/6294` xuống `5207/6294`) và **`MDL` chiếm `20/40`** episode mẫu. Nhóm đề xuất quyết định **Hold** đối với việc phát hành v2 (kèm **Rework** từng phần cho đội mô hình, đội nhãn và pipeline dữ liệu) cho tới khi khắc phục tụt recall Class 5 và tracker association (`IDSW <= 49`), đánh giá lại trên bộ nhãn đã làm sạch (`ket-qua/fixes.csv`) và đạt weighted recall `>= 83,2%`.

## Suy giảm recall và phân loại nguyên nhân

Recall gộp v1 = **83,4% (`5683/6816`)**, v2 = **79,8% (`5438/6816`)**. Chênh lệch = **`-3,6` điểm phần trăm** (`-3,59` đpt chính xác; giữ nguyên xu hướng khi đổi ngưỡng lên `IoU = 0,5`: `82,1% (5598/6816)` → `78,6% (5359/6816)`, `-3,5` đpt).

| Nguyên nhân | Số episode trong mẫu v2 | Số đã phân loại dùng làm mẫu số | Phân bổ theo loại episode trong mẫu |
| --- | ---: | ---: | --- |
| **MDL** | 20 | 40 | `14 id`, `3 miss`, `3 yaw` |
| **LBL** | 11 | 40 | `3 cls`, `3 miss`, `2 fp`, `2 id`, `1 size` |
| **SNS** | 3 | 40 | `3 miss` (`pts_med <= 2`, `dist >= 45 m`) |
| **PRC** | 6 | 40 | `3 miss`, `2 fp`, `1 size` (`near_gap = True`) |

**Giới hạn suy luận:** Mẫu 40/1009 episode chỉ mô tả lỗi của **v2** và được lấy mẫu có ưu tiên (tối đa `24` episode thuộc nhóm `id/cls/yaw/size`, sau đó ưu tiên `miss/fp` dài `>= 3` frame), nên **chưa đủ chứng cứ để quy trực tiếp tỷ trọng phần chênh lệch `-3,6` đpt recall v1 → v2 cho từng nguyên nhân** từ tỷ lệ `20 : 11 : 3 : 6`. Muốn tách định lượng phần đóng góp ròng vào mức sụt giảm recall, cần so sánh ghép cặp trên cùng hộp nhãn và cùng frame giữa v1 và v2 (có kiểm soát trọng số lấy mẫu) rồi chạy lại đánh giá sau khi áp dụng bản sửa nhãn.

## Căn cứ sửa nhãn

- **Tổng số thao tác trong `ket-qua/fixes.csv`:** `25 / 30` thao tác (tuân thủ giới hạn `<= 30`, phân bổ trên 5 sequence: `seq_01: 9`, `seq_02: 5`, `seq_03: 4`, `seq_04: 5`, `seq_05: 2`; `0` lỗi định dạng/xung đột khi kiểm tra dry-run).
- **Căn cứ LiDAR đã kiểm (không dùng match của v2):**
  - **Thao tác `#1–#3` (`3` lệnh `delete_label`):** Xóa các đoạn hộp nhãn ma không có cụm điểm LiDAR (`pts <= 1`) ở khoảng cách gần–trung (`dist < 35 m`, trên `sequence_01`, `sequence_03`, `sequence_04`).
  - **Thao tác `#4–#25` (`22` lệnh `set_size`):** Chuẩn hóa kích thước `(l, w, h)` cho các track có hiện tượng nhảy diện tích nhãn đột ngột (`lab_size_jump >= 1,55 m²`, có track nhảy tới `11,27 m²`) bằng trung vị kích thước tính trên các frame của chính track có mật độ LiDAR tin cậy (`pts >= 5`).
- **Lỗi nhãn chưa sửa được bằng `fixes.csv` (đề xuất gán lại trên CVAT):** Các vật thể thật có mật độ LiDAR cao nhưng bị thiếu hộp nhãn (`2` episode `fp` gán `LBL` trong mẫu có `pts_med = 312,5–1169,0`, `score = 0,95–0,97`, `dist = 10,6–25,3 m`), vì tập thao tác `fixes.csv` không hỗ trợ thêm mới hộp nhãn; các trường hợp sai class/lật yaw cần QC bổ sung theo điểm LiDAR.
- **Mức cải thiện chất lượng nhãn:** Chờ kết quả chấm phần chất lượng nhãn khôi phục từ coach sau mốc phút 110.

## Phát hiện

| # | Nguyên nhân gốc | Bằng chứng (số) | Khuyến nghị | Ưu tiên |
| --- | --- | --- | --- | --- |
| 1 | **MDL** — Suy giảm nghiêm trọng detector Class 5 & tracker association v2 | **Class 5** tụt `-40,2` đpt (`441/522 = 84,5%` → `231/522 = 44,3%`, gánh **`210/245 = 85,7%`** tổng TP mất; bỏ Class 5 thì Class 1–4 chỉ giảm `-0,6` đpt: `5242/6294` → `5207/6294`); lát `10–20 m` tụt `-8,4` đpt (`1044/1171` → `946/1171`); lát `> 20` điểm LiDAR tụt `-4,5` đpt (`4538/4782` → `4321/4782`); **IDSW** tăng `49 → 94` (`+45`; consecutive-IDSW `27 → 51`); `MDL = 20/40` episode mẫu (`14 id`, `3 miss`, `3 yaw`). | Đội mô hình kiểm tra lại head/ngưỡng phân loại **Class 5**, rà soát cơ chế association/re-ID của tracker v2 để đưa `IDSW <= 49`, và bổ sung hard-example mining cho dải `10–40 m`. | **Cao** |
| 2 | **LBL** — Hộp ma, nhảy kích thước/hướng track và thiếu nhãn ở vật thể gần | `LBL = 11/40` episode mẫu (`3 cls`, `3 miss`, `2 fp`, `2 id`, `1 size`); lát `< 8` điểm LiDAR có recall rất thấp ở **cả hai bản** (`73/888 = 8,2%` v1 vs `71/888 = 8,0%` v2, chênh `-0,2` đpt); xác nhận `3` đoạn hộp ma (`pts <= 1, dist < 35 m`), `22` track nhảy kích thước (`lab_size_jump >= 1,55 m²`), và `2` episode `fp` thiếu nhãn có `pts_med = 312,5–1169,0`. | Áp dụng `25` thao tác LiDAR-first trong `ket-qua/fixes.csv`, gán bổ sung các track thiếu nhãn, và tích hợp gate kiểm tra tự động nhảy kích thước/hộp rỗng (`src/tinh-nang/temporal_label_auditor.py`) trước khi đóng job QC. | **Cao** |
| 3 | **PRC & SNS** — Khoảng đứt `ego.json` và suy giảm mật độ LiDAR ở xa | `PRC = 6/40` episode mẫu (`near_gap = True`, `co_eps = 26–115` quanh `12` khoảng đứt `ego` trên 5 sequence; tuy nhiên lát gần gap giảm `-3,7` đpt `1127/1274 → 1080/1274` gần bằng lát xa gap `-3,6` đpt `4556/5542 → 4358/5542` nên PRC không giải thích phần suy giảm gộp); `SNS = 3/40` episode `miss` ở xa (`pts_med = 0 <= 2`, `dist = 45,2–53,5 m >= 45 m`). | Chặn ingest hoặc gắn cờ riêng các frame đứt đồng bộ `ego.json` trước khi đánh giá tracker; tách báo cáo lát cảm biến (`dist > 40 m` / `n_points < 8`) khỏi KPI chính của mô hình. | **Trung bình** |

## Recall có trọng số theo class

**Bộ trọng số chính (`1: 3,0; 2: 2,5; 3: 1,5; 4: 1,0; 5: 1,0`):** Ưu tiên cao hơn cho các nhóm đối tượng tham gia giao thông nhạy cảm/dễ tổn thương và phổ biến (Class 1 chiếm `4597/6816` hộp nhãn được gán `3,0`, Class 2 `2,5`, Class 3 `1,5`, Class 4–5 `1,0`). Dùng **cùng một bộ trọng số và cùng giao thức khớp** (`BEV IoU >= 0,3`, tham lam, không xét class) cho cả v1 và v2.

| Phiên bản | Tổng trọng số hộp nhãn đã khớp | Tổng trọng số mọi hộp nhãn | Recall có trọng số | Recall thường (`TP/GT`) | IDSW (báo riêng) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **v1** | `13664,5` | `16420,5` | **83,2%** (`83,22%`) | 83,4% (`5683/6816`) | `49` |
| **v2** | `13377,5` | `16420,5` | **81,5%** (`81,47%`) | 79,8% (`5438/6816`) | `94` |
| **Chênh lệch (v2 − v1)** | `-287,0` | `0,0` | **`-1,75` đpt** | **`-3,59` đpt** | **`+45`** |

**So sánh với recall thường & kiểm tra độ nhạy:** Mức giảm recall có trọng số (`-1,75` đpt) nhỏ hơn recall thường (`-3,59` đpt) vì Class 1–3 ổn định hơn (`-0,5` đpt, `+0,0` đpt, `+0,0` đpt) trong khi **Class 5** (trọng số `1,0`) gánh tới `210/245` hộp TP bị mất. Tuy nhiên, nếu dùng bộ trọng số nhạy cảm với Class 4–5 (`1–3: 1,0; 4–5: 2,0`), weighted recall giảm mạnh hơn nữa từ **83,5% (`7231,0/8658,0`)** xuống **78,1% (`6762,0/8658,0`)** (**`-5,42` đpt**). **IDSW được báo riêng (`49 → 94`, `+45` lần đổi ID; consecutive-IDSW `27 → 51`)** và không gộp vào recall.

## Quyết định: Hold — điều kiện: Không phát hành v2 cho đến khi đội mô hình sửa tụt recall Class 5 (`-40,2` đpt) và tracker association (`IDSW <= 49`), chạy lại đánh giá trên bộ nhãn đã làm sạch (`25` thao tác `fixes.csv`), tách riêng frame đứt `ego.json`, và đạt weighted recall `>= 83,2%`.

Chi tiết từng đối tượng và người chịu trách nhiệm trong `ket-qua/decision.md`.
