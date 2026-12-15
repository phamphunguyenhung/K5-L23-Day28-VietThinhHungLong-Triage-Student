# Tính năng CVAT cần có — Nhóm (Phần nâng cao)

Đề xuất 5 tính năng QA 3D cho CVAT dựa trên các dạng lỗi thực tế trong bài toán đánh giá mô hình và kiểm tra chất lượng nhãn 3D (`miss`, `fp`, `id`, `cls`, `yaw`, `size`, suy giảm mật độ điểm LiDAR và khoảng đứt dữ liệu `ego.json`). Không dùng hay suy diễn số liệu từ `student_pack/`.

| # | Vấn đề (dạng lỗi / episode 3D) | Hành vi mong muốn | Ưu tiên và lý do | Đo trước / sau bằng gì |
| --- | --- | --- | --- | --- |
| 1 | **LiDAR Support Inspector**: Hộp nhãn hoặc dự đoán ở xa / bị che khuất có rất ít điểm LiDAR (`n_points < 8` hoặc `0` điểm trong `support.csv`), khiến annotator khó phân biệt lỗi cảm biến (`SNS`) với lỗi nhãn (`LBL`) hoặc hộp rỗng. | Hiển thị badge `n_points` và khoảng cách `dist (m)` trực tiếp trên hộp 3D/BEV, tô màu cảnh báo khi `n_points < 8`, kèm biểu đồ xu hướng `n_points` theo frame của track. | **P0 (Cao nhất)**: Tránh sửa nhầm hộp thiếu điểm thành khớp mô hình và rút ngắn thời gian phân loại `SNS` vs `LBL`. | Thời gian (giây) để phân loại một episode `miss`/`fp` và tỉ lệ sửa nhầm hộp `< 8` điểm khi chạy trên cùng tập episode mẫu. |
| 2 | **Temporal Box Consistency Checker**: Nhãn 3D bị nhảy kích thước đột ngột (`l/w/h` chênh `> 1.3x`) hoặc lật hướng đầu xe (`|Δyaw| > 90°`) giữa các frame liên tiếp trên cùng `track_id`, gây episode `size` / `yaw` giả. | Tự động quét toàn bộ track khi mở job, đánh dấu frame có tỷ lệ `> 1.3x` hoặc `|Δyaw| > 90°`, và gợi ý kích thước trung vị từ các frame có `n_points >= 8` hoặc yaw nội suy. | **P0 (Cao nhất)**: Lỗi `LBL` hình học làm sai lệch cả đánh giá v1 lẫn v2; kiểm tra tự động loại bỏ việc dò thủ công từng frame. | Thời gian phát hiện + sửa 1 track lỗi `size`/`yaw` (ms/giây) và số dị thường hình học còn lại sau khi áp dụng bản sửa. |
| 3 | **ID Switch Timeline**: Trên cùng track nhãn, `pred_id` đổi liên tiếp hoặc sau khi mất dấu (`id` episode), nhưng giao diện frame-by-frame không cho thấy lịch sử gán ID và phân biệt `consecutive_idsw` với `idsw` qua khoảng trống. | Thêm thanh timeline theo track hiển thị dải màu theo `pred_id` qua toàn sequence, đánh dấu điểm chuyển ID và tách rõ `IDSW` liền kề vs `IDSW` qua khoảng trống (`frag`). | **P1 (Cao)**: Hỗ trợ phân biệt lỗi tracker (`MDL`) với đứt quãng do che khuất hoặc khoảng đứt dữ liệu. | Số thao tác tua frame trung bình để xác minh 1 episode `id` và độ nhất quán phân loại `MDL` vs `PRC`. |
| 4 | **Data Gap Correlation**: Khi `ego.json` có khoảng đứt (`T[k] is None`), nhiều track phát sinh `miss`/`fp`/`id` cụm quanh ±2 frame, nhưng annotator không thấy vị trí khoảng đứt trên timeline. | Đánh dấu vạch đỏ các frame `ego["T"][k] is None` trên timeline và heatmap, tự động tính tỷ lệ track lỗi trong cửa sổ ±2 frame quanh gap so với nền sequence. | **P1 (Cao)**: Cho phép bác bỏ hoặc xác nhận nhanh giả thuyết `PRC` bằng phép đo định lượng thay vì phỏng đoán trực quan. | Thời gian kiểm chứng giả thuyết `PRC` trên 1 sequence và độ chính xác phân tách `PRC` khỏi `MDL`. |
| 5 | **Repair Budget Optimizer**: Quy trình sửa nhãn bị giới hạn tối đa 30 thao tác (`fixes.csv`), nếu chọn thủ công dễ dùng hết ngân sách cho lỗi nhỏ mà bỏ sót track có tác động lớn. | Xếp hạng ứng viên sửa (`set_size`, `set_yaw`, `drop_empty`, `review_gap`) theo mức độ nghiêm trọng và mật độ LiDAR, cho phép dry-run tối đa 30 thao tác trước khi xuất `fixes.csv`. | **P1 (Cao)**: Tối đa hóa chất lượng nhãn khôi phục trong giới hạn cứng 30 thao tác và ngăn thao tác không hợp lệ. | Số dị thường hình học được xử lý trong ngân sách `≤ 30` thao tác và `0` lỗi định dạng khi dry-run. |

## Tính năng đã làm

- Tên tính năng: **3D Temporal Label Quality Auditor** (`src/tinh-nang/temporal_label_auditor.py` — tích hợp kiểm tra LiDAR support `< 8` điểm, nhảy kích thước `> 1.3x`, lật yaw `> 90°`, đứt track quanh `ego` gap và xếp hạng tối đa 30 thao tác kèm dry-run).
- Cách chạy (tối đa 5 dòng):

```sh
python src/tinh-nang/temporal_label_auditor.py --seq all --out local/audit_report.json
python src/tinh-nang/temporal_label_auditor.py --demo-synthetic
```

- Một con số cho thấy tác dụng: Đo trực tiếp thời gian quét (`runtime_ms`), số hộp/track gắn cờ trên tổng số hộp quét và số dị thường hình học được xử lý trong dry-run `≤ 30` thao tác khi chạy trên `student_pack/` (hoặc `--demo-synthetic` khi kiểm thử offline).
- Video demo ≤ 2 phút: thực hiện trực tiếp khi trình bày cùng lệnh chạy trên dữ liệu đã giao.
