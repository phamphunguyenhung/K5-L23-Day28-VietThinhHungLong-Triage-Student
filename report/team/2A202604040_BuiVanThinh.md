# Báo cáo cá nhân · Day 28

- MSSV: `2A202604040`
- Họ và tên: `Bùi Văn Thịnh`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P2 | Trưởng phân loại (T4)`

## Việc đã thực hiện

- Chặng phụ trách: T4 (tạo mẫu `ket-qua/sample40.json`, điều phối phân loại 40/40 episode trên `error_triage.html`, phản biện chéo và hợp nhất `ket-qua/triage.json` đảm bảo mọi `evidence` đều có số liệu).
- Đường dẫn kết quả: `ket-qua/sample40.json`, `ket-qua/triage.json`.

## Kiểm chứng và điều đã học

- Đã kiểm tra `ket-qua/sample40.json` khớp mã nhóm `VIETTHINHHUNGLONG` (40 episode trên tổng 1009) và `ket-qua/triage.json` đạt đủ 40/40 episode có bằng chứng số.
- Bài học: Phân tích theo episode giúp tránh thổi phồng trọng số từ các track lỗi kéo dài nhiều frame; phân tách rõ `MDL`, `LBL`, `SNS`, `PRC` dựa trên số điểm LiDAR, khoảng cách, `near_gap` và độ ổn định nhãn.

## Exit ticket (3 câu)

1. **Phép đo phân biệt lỗi nhãn (`LBL`) với lỗi mô hình (`MDL`) khi cùng ra episode `miss`:** Đo số điểm LiDAR trong hộp (`pts_med`/`pts_min`) và độ ổn định nhãn (`lab_size_jump`, `lab_yaw_jump`). Hộp `0` điểm hoặc kích thước/hướng nhảy bất thường là `LBL`; hộp đủ điểm ở gần và nhãn ổn định nhưng v2 bỏ sót là `MDL`.
2. **Vì sao dùng episode thay cho từng frame:** Một track lỗi kéo dài nhiều frame chỉ có một nguyên nhân gốc; đếm theo frame sẽ làm các track dài bị tính lặp nhiều lần, làm sai lệch tỷ lệ nguyên nhân gốc.
3. **Kết luận còn phân vân và phép đo làm chắc chắn hơn:** Với các episode `yaw`/`miss` ở xa và thưa điểm (ví dụ `05-yaw-L1184-6` ở `63.26m`, `pts_med=11.5`), cần so sánh trực tiếp độ chính xác của v1 và v2 trên cùng nhóm vật thể ở `dist > 50m` và `pts_med < 15` để tách rạch ròi giới hạn cảm biến (`SNS`) với suy giảm mô hình (`MDL`).
