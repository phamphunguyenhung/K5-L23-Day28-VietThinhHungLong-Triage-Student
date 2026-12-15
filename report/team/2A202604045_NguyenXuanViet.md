# Báo cáo cá nhân · Day 28

- MSSV: `2A202604045`
- Họ và tên: `Nguyễn Xuân Việt`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P3 | Trưởng sửa nhãn (T5)`

## Việc đã thực hiện

- Phụ trách chặng T5 (phút 90–110): giữ [ket-qua/fixes.csv](../../ket-qua/fixes.csv), gồm 25 thao tác trên giới hạn 30 (còn dư 5 thao tác).
  - 3 thao tác `delete_label`: xóa các đoạn hộp "ma" trên 3 sequence (`sequence_01`, `sequence_03`, `sequence_04`), điều kiện LiDAR `pts<=1` và `dist<35m`.
  - 22 thao tác `set_size`: đặt lại kích thước hộp theo trung vị kích thước của từng track, chỉ tính các frame có `pts>=5`. Các track nằm trên 5 sequence.
- Quy tắc sửa nhãn trung thực: chỉ dùng bằng chứng LiDAR của chính nhãn. Không dùng kết quả khớp (match) của v2 để quyết định sửa, vì làm vậy sẽ đưa thông tin của mô hình vào nhãn chuẩn.
- Đưa căn cứ sửa nhãn vào mục "Căn cứ sửa nhãn" của [report/team/group_report.md](group_report.md). Phần này đối chiếu với nhóm lỗi LBL trong triage (10/40 episode mẫu).
- Phối hợp với Điều phối để chạy bộ kiểm tra định dạng `fixes.csv` trước mốc phút 110.

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm:** `fixes.csv` đạt 25/30 thao tác. Cả 25 thao tác đều có căn cứ LiDAR (3/3 `delete_label` thỏa `pts<=1` và `dist<35m`; 22/22 `set_size` lấy trung vị kích thước từ các frame `pts>=5`). Nhóm cũng phát hiện từ 22 track trở lên có nhảy kích thước nhãn `lab_size_jump >= 1.55 m²`.
- **Cách kiểm:** chạy bộ kiểm tra `d28_validate_fixes.py` và `error_triage.html` để xác nhận định dạng thao tác, số thao tác không vượt 30 và mọi dòng đều có bằng chứng. Sau đó so lại từng dòng với số liệu `pts` và `dist` của track tương ứng.
- **Điều đã học:** lỗi nhãn và lỗi mô hình dễ lẫn vào nhau. Recall gộp giảm 3.59 điểm phần trăm (83.38% → 79.78%, tức 5683/6816 → 5438/6816) và IDSW tăng từ 49 lên 94, nên v2 có vấn đề thật ở tracker. Nhưng một phần "bỏ sót" nằm ở nhãn nhiễu (hộp ma, kích thước nhảy). Vì vậy phải làm sạch nhãn bằng bằng chứng độc lập với v2 trước khi đo lại mô hình, không thì kết luận về v2 bị lệch. Nhóm cũng chưa đủ chứng cứ để quy phần suy giảm recall cho từng nguyên nhân, nên chỉ nêu điều kiện gỡ Hold chứ không gán tỷ lệ.

## Exit ticket (3 câu)

1. **Điều quan trọng nhất khi sửa nhãn là gì?** Mỗi thao tác phải có bằng chứng LiDAR của chính nhãn (`pts`, `dist`, kích thước theo track), và không được dựa vào prediction của mô hình đang đánh giá.
2. **Vì sao không dùng match của v2 để sửa nhãn?** Vì sẽ rò rỉ thông tin mô hình vào nhãn chuẩn, làm số đo recall sau sửa tốt lên giả tạo.
3. **Quyết định của nhóm với v2 và vì sao?** `Hold`: recall gộp giảm 3.59 pp (83.38% → 79.78%), recall có trọng số giảm 1.75 pp (83.22% → 81.47%), IDSW tăng 49 → 94. Điều kiện gỡ Hold là giảm IDSW về ≤49, chạy lại eval trên nhãn đã làm sạch và đạt weighted recall ≥83.2%.
