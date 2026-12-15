# Báo cáo cá nhân · Day 28

- MSSV: `2A202604045`
- Họ và tên: `Nguyễn Xuân Việt`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P3 | Trưởng sửa nhãn (T5)`

## Việc đã thực hiện

- Phụ trách chặng T5 (phút 90–110): giữ [ket-qua/fixes.csv](../../ket-qua/fixes.csv), gồm **25/30** thao tác, trải trên 5 sequence (`seq_01: 9`, `seq_02: 5`, `seq_03: 4`, `seq_04: 5`, `seq_05: 2`).
  - **3 thao tác `delete_label`:** xóa các đoạn hộp ma trên `sequence_01`, `sequence_03`, `sequence_04`. Điều kiện LiDAR là `pts <= 1` và `dist < 35 m`.
  - **22 thao tác `set_size`:** đặt lại kích thước `(l, w, h)` cho các track có nhãn nhảy diện tích `lab_size_jump >= 1,55 m²` (lớn nhất `11,27 m²`). Giá trị lấy theo trung vị kích thước của chính track, chỉ tính các frame có `pts >= 5`.
- Quy tắc sửa nhãn trung thực: chỉ dùng bằng chứng LiDAR của chính nhãn, không dùng match của v2 để chọn thao tác. Làm vậy tránh đưa thông tin của mô hình đang được đánh giá vào nhãn chuẩn.
- Ghi căn cứ sửa nhãn vào mục "Căn cứ sửa nhãn" của [group_report.md](group_report.md), kể cả phần `fixes.csv` không sửa được. Đó là 2 episode `fp` gán `LBL`, vật thể thật có `pts_med = 312,5–1169,0` nhưng thiếu hộp nhãn. Tập thao tác không hỗ trợ thêm hộp mới, nên nhóm đề xuất gán lại trên CVAT.

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm:** `python scripts/d28_validate_fixes.py` in `PASS: ket-qua\fixes.csv (25/30 ops, with student_pack)`. Báo cáo nhóm ghi `0` lỗi định dạng hoặc xung đột khi dry-run. Cả 3/3 `delete_label` và 22/22 `set_size` đều có căn cứ LiDAR. Phân bổ theo sequence ở trên khớp với số trong `group_report.md` và `decision.md`.
- **Cách kiểm:** chạy validator ở trên, rồi đối chiếu từng dòng của `fixes.csv` với số `pts` và `dist` của track tương ứng. Tôi cũng đếm lại số thao tác theo sequence.
- **Điều đã học:**
  - Sửa nhãn chỉ giải thích được một phần suy giảm. Recall gộp giảm `-3,59` đpt (`83,38%` → `79,78%`, tức `5683/6816` → `5438/6816`). Riêng **Class 5** tụt `-40,2` đpt (`441/522` → `231/522`) và chiếm `210/245 = 85,7%` số TP bị mất. IDSW tăng `49 → 94`. Đây là lỗi của mô hình, không thể sửa bằng nhãn.
  - Mẫu 40/1009 episode chỉ mô tả v2 và được lấy mẫu có ưu tiên, nên nhóm chưa đủ chứng cứ để quy tỷ trọng suy giảm cho từng nguyên nhân (`MDL=21`, `LBL=10`, `PRC=6`, `SNS=3`). Vì thế nên làm sạch nhãn bằng bằng chứng độc lập với v2 rồi chạy lại đánh giá ghép cặp v1/v2.
  - `fixes.csv` có giới hạn rõ: chỉ xóa hoặc đổi kích thước, không thêm hộp thiếu. Lỗi thiếu nhãn phải xử lý ở bước QC riêng.
- **Chưa có kết quả:** mức cải thiện chất lượng nhãn đang chờ coach chấm sau mốc phút 110.

## Exit ticket (3 câu)

1. **Điều quan trọng nhất khi sửa nhãn là gì?** Mỗi thao tác phải có bằng chứng LiDAR của chính nhãn (`pts`, `dist`, kích thước theo track), và không được dựa vào prediction của mô hình đang đánh giá.
2. **Vì sao không dùng match của v2 để sửa nhãn?** Vì sẽ rò rỉ thông tin mô hình vào nhãn chuẩn, làm recall sau sửa tốt lên giả tạo.
3. **Quyết định của nhóm với v2 và vì sao?** `Hold`: recall gộp giảm `3,59` đpt (`83,38%` → `79,78%`), recall có trọng số giảm `1,75` đpt (`83,22%` → `81,47%`), IDSW tăng `49 → 94`, riêng Class 5 tụt `40,2` đpt. Điều kiện gỡ Hold: IDSW `<= 49`, chạy lại đánh giá trên nhãn đã làm sạch, và weighted recall `>= 83,2%`.
