# Báo cáo cá nhân · Day 28

- MSSV: `2A202604062`
- Họ và tên: `Phạm Phú Nguyễn Hưng`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P5 | Điều phối (cả buổi)`

## Việc đã thực hiện

- Hoàn thiện [TEAM.md](../../TEAM.md) với mã nhóm `VIETTHINHHUNGLONG` và phân công P1–P5 trước mốc T1.
- Thiết lập repo nhóm [K5-L23-Day28-VietThinhHungLong-Triage-Student](https://github.com/phamphunguyenhung/K5-L23-Day28-VietThinhHungLong-Triage-Student) (fork từ repo đề bài), cấp quyền `write` cho 4 thành viên (`Hung-1812`, `CybevisKeishaa`, `ngxuanviet`, `buivanthinhtxt-del`).
- Điều phối chạy toàn bộ pipeline kiểm chứng T2–T6 trên `student_pack` (5 sequence), rà soát bảo mật không commit `student_pack/` hay dữ liệu thô lên Git.
- Chốt rà soát hồ sơ đầu ra: `ket-qua/metrics_repro.md`, `ket-qua/slices.md`, `ket-qua/sample40.json`, `ket-qua/triage.json` (40/40 episode), `ket-qua/fixes.csv` (25/30 thao tác), `report/team/group_report.md`, `ket-qua/decision.md`, `ket-qua/present.pdf`.

## Kiểm chứng và điều đã học

- `python check_setup.py` báo `Sẵn sàng.` sau khi giải nén `student_pack.zip`.
- Đã kiểm chứng toàn bộ bộ validator (`d28_validate_triage.py`, `d28_validate_fixes.py`, `d28_validate_submission.py`) và `pytest -q`.
- Bài học chính: Không được quy kết nguyên nhân gốc chỉ từ một tín hiệu đơn lẻ hoặc dùng match của v2 để sửa nhãn; mọi quyết định Hold/Release đều phải tách riêng phần suy giảm do mô hình (`MDL`: 20/40, IDSW 49→94), lỗi nhãn (`LBL`: 11/40), lỗi pipeline ego-pose (`PRC`: 6/40, 12 gaps) và giới hạn cảm biến (`SNS`: 3/40) — trong đó rà soát chéo (`phan_bien_P1.md`) đã cho thấy không được gán nhãn theo `type` máy móc (ví dụ 2 ID nhãn nối tiếp là `LBL`, nhưng 2 ID nhãn cùng tồn tại là `MDL`).

## Exit ticket (3 câu)

1. **Điều gì quan trọng nhất khi triage lỗi 3D detection/tracking?** Phải đối chiếu đa tín hiệu định lượng (`pts_med`, `dist`, `near_gap`, `lab_size_jump`, `score`) thay vì nhìn mỗi `type` hay đoán cảm tính.
2. **Vì sao sửa nhãn (`fixes.csv`) không được dựa vào prediction v2?** Vì làm vậy sẽ gây rò rỉ thông tin mô hình vào ground truth, làm sai lệch phép đo chất lượng thực của mô hình.
3. **Quyết định của nhóm với bản v2 là gì và vì sao?** `Hold` — do recall gộp giảm 3.59 điểm phần trăm (83.38% → 79.78%), weighted recall giảm 1.75 điểm phần trăm (83.22% → 81.47%) và IDSW tăng từ 49 lên 94.
