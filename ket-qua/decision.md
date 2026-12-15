# Quyết định — Nhóm VietThinhHungLong

Release = đủ tốt để dùng tiếp; Hold = chưa đủ bằng chứng, nêu phép đo cần làm; Rework = lỗi đã xác nhận, nêu phần phải làm lại và ai làm.

| Đối tượng (bản mô hình / sequence) | Quyết định | Lý do (kèm số liệu) | Điều kiện / việc cần làm |
| --- | --- | --- | --- |
| Mô hình v2 | Hold | Xem báo cáo nhóm. | Không release v2 khi recall gộp giảm 3.59 pp (83.38% -> 79.78%) và IDSW tăng gần gấp đôi (49 -> 94). Điều kiện gỡ Hold: khắc phục tracker association (giảm IDSW về <=49), chạy lại eval trên tập nhãn đã làm sạch (25 thao tác fixes.csv) và đạt weighted recall >= 83.2%. |
