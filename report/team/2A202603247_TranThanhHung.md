# Báo cáo cá nhân · Day 28

- MSSV: `2A202603247`
- Họ và tên: `Trần Thành Hùng`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P1 | Trưởng đánh giá (T2–T3)`

## Việc đã thực hiện

- **T2 · Tái lập số liệu** — [`ket-qua/metrics_repro.md`](../../ket-qua/metrics_repro.md). Chạy `python -m evalkit --metrics all` cho v1 và v2 (IoU 0,3, khớp tham lam BEV, không xét class, cộng tử/mẫu số trên 5 sequence rồi mới chia). Cả 8 số công bố đều khớp:

  | Chỉ số | v1 | v2 |
  | --- | --- | --- |
  | Recall | 83,4% (5683/6816) | 79,8% (5438/6816) |
  | Precision | 96,8% (5683/5869) | 95,9% (5438/5673) |
  | IDSW / Frag | 49 / 207 | 94 / 225 |

  Thử độ nhạy: với IoU 0,5, recall còn 82,1% (5598/6816) → 78,6% (5359/6816), khoảng cách v1−v2 gần như giữ nguyên. Khi chỉ đếm IDSW ở frame liên tiếp, IDSW là 27 → 51, v2 vẫn gần gấp đôi v1. Kết luận "v2 kém hơn" không phụ thuộc vào cách đo.

- **T3 · Cắt lát và phân tích theo thời gian** — [`ket-qua/slices.md`](../../ket-qua/slices.md). 22 lát (khoảng cách, class, số điểm LiDAR, gần/xa khoảng đứt, sequence, vị trí trong sequence), mỗi ô có a/b. Đã viết lại mục "Lát làm thay đổi kết luận" (thay Class 2 bằng Class 5 và lát "bỏ class 5") và thêm mục phân tích theo thời gian.

- **T4 · Rà 8 episode chính** trên `error_triage.html`. Giữ 5 mã, đổi 3 mã. Evidence nào cũng có số đo, mã tạm, giả thuyết thay thế và phép kiểm phân biệt:

  | Episode | Mã nhóm | Mã sau rà | Lý do chính (số) |
  | --- | --- | --- | --- |
  | `02-id-L1313-46` | MDL | MDL | pts_min 21 > 1 tại frame đổi ID nên loại SNS; 40,55 m; không sát khoảng đứt |
  | `02-yaw-L1142-6` | MDL | MDL | Nhãn ổn định (0,34 m², 8,7°); lwh nhãn 2,3×0,83 ≈ dự đoán 2,38×0,79; cùng class 4 |
  | `05-cls-L1447-33` | MDL | **LBL** | Hộp 4,6×2,27 m, 13,1 m/s; v2 đoán class 1, nhãn ghi class 2; lwh hai bên gần trùng |
  | `04-id-P20162-23` | LBL | **MDL** | Hai ID nhãn 1287/1289 cùng tồn tại; `04-id-L1287-23` đổi ID cùng f23 nên tracker nhảy giữa 2 vật thật |
  | `01-id-L1183-12` | MDL | MDL | 111 điểm, IoU 0,865, track nhãn dài 52 frame ổn định |
  | `04-miss-L1204-10` | SNS | SNS (alt: LBL) | 0 điểm, 48,3 m; nhưng nhảy l×w nhãn 4,86 m² nên giữ LBL làm giả thuyết thay thế |
  | `05-fp-P20027-10` | LBL | LBL | pts_min 1117, score 0,948, 10,6 m; track dự đoán dài 17 frame, thiếu nhãn đúng ở f10–f14 |
  | `02-miss-L1221-15` | MDL | **LBL** | Nhảy hướng nhãn 47° > 45°; vật luôn rõ (pts_min 26, 19,5 m) |

- **T4 · Phản biện chéo 5 episode** của thành viên khác. Chi tiết ở `ket-qua/phan_bien_P1.md`. Đồng ý 2 (`03-id-L1353-47`, `01-id-L1350-40`), đồng ý có điều kiện 3 (`05-yaw-L1184-6` thiếu dist; `02-id-P20026-3` cần kiểm hai ID nhãn có cùng tồn tại không; `04-cls-L1268-20` thiếu bằng chứng về class). Không đổi mã của người khác.

- Sau khi rà, phân bố mẫu 40 đổi từ MDL 21 / LBL 10 / PRC 6 / SNS 3 thành **MDL 20 / LBL 11 / PRC 6 / SNS 3**. File `triage.json` mới chạy `d28_validate_triage.py`: PASS (40/40, mọi evidence có số).

## Kiểm chứng và điều đã học

**Kiểm số học:** tính lại bằng script mọi cặp `x% (a/b)` trong `metrics_repro.md` và `slices.md`: 0 ô lệch quá 0,05 đpt. Tổng mẫu số theo class (4597 + 222 + 155 + 1320 + 522) bằng 6816, đúng bằng tổng số hộp nhãn. `pytest -q`: 27 passed, 3 skipped.

**Phát hiện chính:** v2 mất 245 TP so với v1, trong đó **class 5 chiếm 210, tức 85,7%** (441/522 → 231/522). Bỏ class 5 ra thì recall chỉ giảm từ 83,3% (5242/6294) xuống 82,7% (5207/6294). Các lát còn lại giúp loại trừ giả thuyết:
- `< 8 điểm` thấp ở cả hai bản (73/888 → 71/888): giới hạn cảm biến chung, không phải nguyên nhân của suy giảm.
- `> 20 điểm` giảm 4,5 đpt (4538/4782 → 4321/4782): v2 bỏ sót cả vật thấy rõ, nghiêng về MDL.
- Gần khoảng đứt (−3,7 đpt) và xa khoảng đứt (−3,6 đpt) giảm như nhau: PRC không giải thích được phần suy giảm ở mức gộp.

**Điều đã học:**
1. Một số gộp có thể che mất câu chuyện thật. "−3,6 đpt" nghe như v2 kém đều, nhưng thực chất là hồi quy ở một class. Hệ quả cho báo cáo nhóm: recall có trọng số đang cho class 5 trọng số thấp nhất (1,0), nên chỉ giảm 1,75 đpt và làm nhẹ đúng phần hồi quy lớn nhất. Đã đề nghị P4 xem lại lý do chọn trọng số.
2. Không gán mã theo loại lỗi. Methodology gợi ý `id` phía dự đoán là LBL, nhưng `04-id-P20162-23` hóa ra là MDL khi kiểm hai ID nhãn cùng tồn tại. Ngược lại, hai episode `miss` có đủ điểm LiDAR lại là LBL hoặc nghi LBL vì nhãn nhảy kích thước hoặc hướng.

## Exit ticket (3 câu)

1. **Phép đo phân biệt lỗi nhãn với lỗi mô hình khi cả hai cùng cho một episode miss:** số điểm LiDAR trong hộp nhãn (`pts_med`, `pts_min`) đi cùng độ ổn định của nhãn (`lab_size_jump`, `lab_yaw_jump`). Điểm LiDAR là bằng chứng độc lập với cả nhãn lẫn mô hình. Hộp gần mà gần 0 điểm là hộp ma (LBL). Hộp đủ điểm và nhãn ổn định mà v2 vẫn bỏ sót là MDL. Ví dụ `02-miss-L1221-15` có đủ điểm (pts_min 26) nhưng nhãn xoay 47°, nên nghiêng về LBL chứ không phải MDL.
2. **Vì sao dùng episode thay cho frame:** một lỗi kéo dài nhiều frame là một sự kiện với một nguyên nhân. `04-miss-L1204-10` dài 6 frame (f10–f15): đếm theo frame thì nó nặng gấp 6 lần một lỗi đổi ID 1 frame như `01-id-L1183-12`, làm phồng tỉ trọng SNS. Quanh khoảng đứt ở sequence 03 có 83–115 episode cùng lúc (`co_eps`): đếm theo frame sẽ thấy hàng trăm lỗi, trong khi thực chất là một sự cố quy trình.
3. **Kết luận chưa chắc chắn:** "MDL là nguyên nhân chính" (20/40 trong mẫu). Mẫu chỉ có 40/1009 episode, trong khi 210/245 TP mất thuộc class 5. Phép đo làm chắc hơn: tính recall riêng class 5 cho v1 và v2 trên cùng hộp, cắt theo khoảng cách và số điểm. Nếu v2 vẫn bỏ sót class 5 ở > 20 điểm và < 20 m thì đó là MDL. Nếu chỉ bỏ sót ở xa hoặc khi thưa điểm, cần xét lại SNS, hoặc kiểm xem class 5 có bị gán nhãn khác đi giữa hai lần chạy (LBL) không.
