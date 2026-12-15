# Báo cáo cá nhân · Day 28

- MSSV: `2A202604058`
- Họ và tên: `Trần Nguyễn Phi Long`
- Mã nhóm và vai trò: `VIETTHINHHUNGLONG` — `P4 | Trưởng báo cáo (T6)`

## Việc đã thực hiện

- Hoàn thiện báo cáo một trang gửi đội mô hình tại [`report/team/group_report.md`](group_report.md): tổng hợp số liệu tái lập (`v1: 5683/6816 = 83,4%` → `v2: 5438/6816 = 79,8%`, `-3,6` đpt; `IDSW: 49 → 94`), phân bổ nguyên nhân mẫu 40/1009 episode sau rà phản biện T4 (`MDL=20`, `LBL=11`, `PRC=6`, `SNS=3`) kèm giới hạn suy luận, căn cứ sửa nhãn LiDAR-first (`25/30` thao tác trong `ket-qua/fixes.csv` và các lỗi thiếu nhãn ngoài phạm vi `fixes.csv`), 3 nhóm phát hiện ưu tiên, và bảng recall có trọng số theo class (`13664,5/16420,5 = 83,2%` → `13377,5/16420,5 = 81,5%`, `-1,75` đpt; tách riêng IDSW).
- Hoàn thiện bảng quyết định đa đối tượng tại [`ket-qua/decision.md`](../../ket-qua/decision.md): chốt quyết định tổng thể **Hold** cho phát hành v2 và tách rõ các hạng mục **Rework** kèm số liệu, điều kiện gỡ Hold và đội chịu trách nhiệm (Đội mô hình cho Class 5 & tracker association, Đội nhãn cho `fixes.csv` & bổ sung nhãn thiếu, Đội dữ liệu cho khoảng đứt `ego.json`).
- Nâng cấp [`scripts/d28_build_report.py`](../../scripts/d28_build_report.py) (bổ sung chế độ `--pdf-from-artifacts` đọc trực tiếp hồ sơ đã kiểm chứng trong `ket-qua/`, không hardcode số liệu VinFast) và xuất lại bộ slide 16:9 tại [`ket-qua/present.pdf`](../../ket-qua/present.pdf) gồm đủ 5 slide chuẩn theo mục 10 + 1 slide nâng cao (CVAT & demo `temporal_label_auditor.py`), khắc phục toàn bộ các slide bị trống dữ liệu ở bản dựng trước.

## Kiểm chứng và điều đã học

- **Kết quả đã kiểm và cách kiểm:**
  - Đối chiếu chéo tử số/mẫu số giữa `ket-qua/metrics_repro.md`, `ket-qua/slices.md`, `ket-qua/triage.json`, `ket-qua/sample40.json` và `ket-qua/fixes.csv` bằng Python: xác nhận tổng GT của 5 class khớp đúng `6816`, tổng TP v1 = `5683`, tổng TP v2 = `5438`, trong đó riêng **Class 5** giảm từ `441/522 (84,5%)` xuống `231/522 (44,3%)` (`-40,2` đpt), chiếm **`210/245 = 85,7%`** tổng số hộp TP bị mất của v2.
  - Kiểm tra lại công thức recall có trọng số (`1: 3,0; 2: 2,5; 3: 1,5; 4–5: 1,0`) khớp chính xác `13664,5/16420,5 (83,22%)` → `13377,5/16420,5 (81,47%)` (`-1,75` đpt), đồng thời chạy thêm kiểm tra độ nhạy với bộ trọng số ưu tiên Class 4–5 (`w=2,0`) cho thấy mức giảm nhảy lên `-5,42` đpt (`7231/8658` → `6762/8658`).
  - Chạy kiểm thử toàn bộ `pytest -q tests`, các validator `d28_validate_triage.py`, `d28_validate_fixes.py`, `d28_validate_submission.py` và kiểm tra trực quan từng trang trong 6 trang của `ket-qua/present.pdf` để bảo đảm không có lỗi dàn trang, không còn dữ liệu trống và không vi phạm quy định bảo mật dữ liệu VinFast.
- **Điều đã học:** Không bao giờ dựa vào một chỉ số gộp duy nhất để kết luận hay ra quyết định phát hành. Chỉ số recall gộp (`-3,6` đpt) che giấu việc suy giảm tập trung cực mạnh ở Class 5 (`-40,2` đpt) và ở vùng gần nhiều điểm LiDAR (`10–20 m`: `-8,4` đpt; `> 20` điểm: `-4,5` đpt), trong khi recall có trọng số lại phụ thuộc rất mạnh vào cách chọn trọng số theo class; tách riêng IDSW (`49 → 94`) và kiểm tra lát mới đủ căn cứ để phản biện giả thuyết "lỗi do nhãn" của đội mô hình.

## Exit ticket (3 câu)

1. **Một phép đo phân biệt lỗi do nhãn với lỗi do mô hình khi cả hai cùng cho ra một episode `miss`, và vì sao:**
   Dùng cặp phép đo **mật độ điểm LiDAR trong hộp nhãn (`pts_med`, `pts_min`) kết hợp với khoảng cách (`dist`) và độ ổn định hình học của track nhãn (`lab_size_jump`, `lab_yaw_jump`)**. Vì điểm LiDAR là tín hiệu vật lý độc lập với mô hình: nếu hộp nhãn ở gần (`dist < 35 m`) nhưng hầu như không có điểm (`pts_med <= 1`), hoặc kích thước/hướng nhãn nhảy bất thường (`lab_size_jump > 1,5 m²`, `lab_yaw_jump > 45°`), thì nguyên nhân là **lỗi nhãn (`LBL`)** (hộp ma hoặc hộp lệch khiến IoU `< 0,3`). Ngược lại, nếu hộp nhãn gần xe, có rất nhiều điểm LiDAR (`pts_med >= 5`, thậm chí hàng trăm điểm như `pts_med = 420` ở `dist = 11,9 m`) và hình học nhãn ổn định mà v2 vẫn bỏ sót (trong khi không nằm sát khoảng đứt `ego`), thì nguyên nhân là **lỗi mô hình (`MDL`)**.

2. **Vì sao dùng episode thay cho từng frame lỗi làm đơn vị phân tích? Ví dụ trong dữ liệu của nhóm mà đếm theo frame cho kết luận khác với đếm theo episode:**
   Một nguyên nhân gốc duy nhất trên một vật thể thường kéo dài qua nhiều frame liên tiếp (ví dụ một hộp ma tồn tại `15–26` frame hoặc một track đổi size suốt `40` frame); nếu đếm theo frame, một track lỗi dài sẽ bị nhân trọng số gấp hàng chục lần so với một sự kiện đổi ID xảy ra tại `1` frame, làm sai lệch ưu tiên sửa lỗi và làm giả tăng cỡ mẫu. Trong dữ liệu của nhóm, **3 đoạn hộp ma `LBL`** bị xóa trong `ket-qua/fixes.csv` (`delete_label` kéo dài `15`, `15` và `26` frame, tổng `56` frame lỗi) thực chất chỉ ứng với **3 sự kiện nhãn (3 track)**; ngược lại, trong mẫu 40 episode có tới **14 episode `id` thuộc `MDL`** dù mỗi sự kiện đổi ID chỉ kéo dài `1–2` frame. Nếu chỉ đếm số frame lỗi, tỷ trọng `LBL` sẽ bị thổi phồng mạnh so với lỗi tracker `MDL` (`IDSW: 49 → 94`).

3. **Một kết luận của nhóm mà bạn chưa chắc chắn, và phép đo nào sẽ làm nó chắc chắn hơn:**
   Kết luận nhóm chưa chắc chắn là **tỷ trọng chính xác mà từng nguyên nhân (`MDL`, `LBL`, `PRC`, `SNS`) đóng góp vào mức suy giảm `-3,6` đpt recall từ v1 sang v2** (không thể lấy thẳng tỷ lệ `20 : 11 : 6 : 3` của mẫu 40 episode v2 vì mẫu này chỉ xét v2 và lấy mẫu có ưu tiên `24` episode thuộc nhóm `id/cls/yaw/size`). Phép đo làm chắc chắn hơn gồm hai bước: (a) **so sánh ghép cặp cùng hộp nhãn và cùng frame giữa v1 và v2** (đếm số hộp mà `v1 hit & v2 miss` theo từng lát `Class`, `n_points`, `near_gap`), và (b) **chạy lại `evalkit` cho cả v1 và v2 trên bộ nhãn đã áp dụng bản sửa LiDAR-first (`fixes.csv`)** sau khi loại cửa sổ `±2` frame quanh khoảng đứt `ego.json` để đo phần suy giảm recall ròng của riêng mô hình v2.
