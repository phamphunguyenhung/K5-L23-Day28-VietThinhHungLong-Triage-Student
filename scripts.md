# Kịch bản thuyết trình Day 28 – Capstone Lab: Independent Model Triage

> **Nhóm:** VietThinhHungLong (`VIETTHINHHUNGLONG`)  
> **Bản chất bài toán:** Kiểm định độc lập chất lượng mô hình AI trước khi đưa ra quyết định phát hành, phân định trách nhiệm giữa đội mô hình – đội nhãn – đội pipeline dữ liệu bằng bằng chứng định lượng.  
> **Mạch kể chuyện xuyên suốt:**  
> *Đội mô hình cho rằng lỗi nằm ở dữ liệu → Nhóm kiểm định độc lập → Khoanh vùng bất thường → Điều tra nguyên nhân → Sửa nhãn khách quan → Quyết định Hold → Tự động hóa kiểm định.*

---

## 1. Phân bổ thời gian và điều hướng

Tổng thời lượng: **7 phút** (5 phút cho 5 slide chuẩn + 2 phút cho Slide 6 Bonus & Demo trực tiếp).  
*Nguyên tắc trình bày:* Không đọc lại toàn bộ bảng số liệu trên slide. Mỗi slide chỉ truyền tải **1 phát hiện chính**, **1–2 bằng chứng đắt giá** và **1 câu chuyển** dẫn sang slide tiếp theo.

| Slide | Nội dung | Thời gian | Mốc đồng hồ | Trọng tâm cần nhớ |
| :---: | :--- | :---: | :---: | :--- |
| **1** | Bối cảnh, giả thuyết & phương pháp | 45 giây | 00:00 – 00:45 | Không vội quy lỗi cho dữ liệu; giao thức BEV IoU `0,3`, `>= 2` tín hiệu |
| **2** | Tái lập kết quả độc lập & độ nhạy | 45 giây | 00:45 – 01:30 | Tái lập khớp `0,1%`, mất ròng `245` TP, tụt ở cả 5 sequence & IoU `0,5` |
| **3** | Phân tích cắt lát & khoanh vùng bất thường | 70 giây | 01:30 – 02:40 | **Slide quan trọng nhất:** Class 5 tụt `-40,2 đpt`, gánh `85,7%` TP mất |
| **4** | Điều tra nguyên nhân gốc & sửa nhãn | 65 giây | 02:40 – 03:45 | Mẫu 40/1009 (`MDL 50%`, `LBL 27,5%`, `PRC 15%`, `SNS 7,5%`); `25/30` fix LiDAR-first |
| **5** | Weighted Recall & quyết định phát hành | 75 giây | 03:45 – 05:00 | **HOLD** v2 + Rework 3 đội + 4 điều kiện gỡ Hold định lượng |
| **6** | Tính năng nâng cao & Demo trực tiếp | 120 giây | 05:00 – 07:00 | 5 đề xuất CVAT + Demo CLI `temporal_label_auditor.py` (`~340–391 ms`) |

---

## 2. Kịch bản nói chi tiết theo từng slide

### Slide 01 · Giả thuyết, giao thức và phương pháp (`00:00 – 00:45`)

- **Thông điệp cốt lõi:** Không vội quy trách nhiệm cho dữ liệu khi mô hình suy giảm chất lượng.
- **Điều hướng tay / con trỏ:** Chỉ vào số `Recall` và `IDSW` bên trái → chuyển sang khung phương pháp kiểm định bên phải → kết thúc ở 4 nhóm nguyên nhân (`MDL`, `LBL`, `SNS`, `PRC`) phía dưới.
- **Lời thoại:**
  > "Kính chào anh chị, trong bài Lab 28, nhóm chúng em đóng vai trò là một đội kiểm định độc lập, đứng giữa đội phát triển mô hình và đội dữ liệu.
  >
  > Bối cảnh đặt ra là khi nâng cấp mô hình từ v1 lên v2, Recall không những không tăng mà còn giảm từ **83,4%** xuống **79,8%**. Đồng thời, số lần đổi ID (`IDSW`) tăng gần gấp đôi từ **49** lên **94**.
  >
  > Đội mô hình cho rằng nguyên nhân chủ yếu đến từ chất lượng nhãn dữ liệu. Tuy nhiên, liệu kết luận này đã đủ căn cứ hay chưa?
  >
  > Để kiểm chứng khách quan, nhóm sử dụng **5 sequence** với tổng cộng **300 frame**, thống nhất giao thức **BEV IoU 0,3** và phân loại lỗi theo bốn nhóm gốc: **Mô hình (`MDL`)**, **Nhãn (`LBL`)**, **Cảm biến (`SNS`)** và **Quy trình (`PRC`)**. Mọi kết luận nguyên nhân đều bắt buộc có ít nhất **hai tín hiệu định lượng** đối chiếu."
- **Câu chuyển slide:**
  > "Trước khi điều tra nguyên nhân, việc đầu tiên là xác minh xem kết quả đội mô hình công bố có thực sự tái lập được hay không."

---

### Slide 02 · Tái lập số liệu và kiểm tra độ nhạy (`00:45 – 01:30`)

- **Thông điệp cốt lõi:** Sự suy giảm của v2 là có thật, xảy ra đều trên cả 5 sequence và không phụ thuộc vào ngưỡng đánh giá.
- **Số liệu neo trên slide:** Recall v1 **`83,4%` (`5.683/6.816`)** → Recall v2 **`79,8%` (`5.438/6.816`)** | Mất ròng **`245` TP** (`-3,59 đpt`).
- **Điều hướng tay / con trỏ:** Hàng số tổng ở trên cùng → biểu đồ cột 5 sequence (không đọc từng sequence) → khung kiểm tra độ nhạy bên phải.
- **Lời thoại:**
  > "Kết quả đầu tiên là nhóm đã tái lập được toàn bộ số liệu công bố trong sai số làm tròn **0,1%**.
  >
  > Trên cùng **6.816** hộp Ground Truth, phiên bản v1 nhận diện đúng **5.683** hộp, trong khi v2 chỉ còn **5.438** hộp — tức giảm ròng **245 True Positive**.
  >
  > Điểm đáng chú ý trên biểu đồ là Recall giảm ở **cả 5 sequence** (từ `-1,7 đpt` đến `-5,2 đpt`), chứ không phải chỉ tụt ở một đoạn dữ liệu cá biệt.
  >
  > Nhóm tiếp tục kiểm tra độ nhạy bằng cách nâng ngưỡng **IoU từ 0,3 lên 0,5** (`82,1% → 78,6%`, `-3,5 đpt`) và tách cách tính **IDSW liên tiếp** (`27 → 51`). Xu hướng vẫn giữ nguyên: v2 luôn có Recall thấp hơn và số lần đổi ID cao hơn.
  >
  > Như vậy, sự suy giảm chất lượng là có thật và không phải nhiễu do cách chọn giao thức đo."
- **Câu chuyển slide:**
  > "Tuy nhiên, biết rằng mô hình suy giảm vẫn chưa đủ. Nhóm cần xác định chính xác sự suy giảm tập trung ở lát dữ liệu nào."

---

### Slide 03 · Phân tích cắt lát và khoanh vùng bất thường (`01:30 – 02:40`)

> **Lưu ý:** Đây là slide có giá trị phân tích cao nhất bài, nên nói chậm và nhấn mạnh vào các con số đối chứng.

- **Thông điệp cốt lõi:** Suy giảm tổng `-3,6 đpt` thực chất là hồi quy tập trung ở **Class 5** và vùng gần có nhiều điểm LiDAR, bác bỏ giả thuyết "chỉ do lỗi nhãn hoặc thiếu điểm".
- **Số liệu neo trên slide:** Class 5 Recall: **`84,5%` (`441/522`) → `44,3%` (`231/522`)** (`-40,2 đpt`) | Tỷ trọng TP mất thuộc Class 5: **`85,7%` (`210/245`)**.
- **Điều hướng tay / con trỏ:**
  1. Chỉ vào thanh màu đỏ **Class 5** (`-40,2 đpt`).
  2. Chỉ sang hai lát **`< 8` điểm LiDAR** (`8,2% → 8,0%`) đối chiếu với **`> 20` điểm LiDAR** (`94,9% → 90,4%`) và khoảng **`10–20 m`** (`-8,4 đpt`).
  3. Chốt ở khung **phân tích thời gian / khoảng đứt Ego** phía dưới.
- **Lời thoại:**
  > "Thay vì chỉ nhìn vào Recall tổng, nhóm thực hiện phân tích cắt lát theo **lớp đối tượng**, **khoảng cách**, **số điểm LiDAR** và **vị trí thời gian**.
  >
  > Phát hiện quan trọng nhất nằm ở **Class 5**. Trong khi bốn lớp còn lại (`Class 1–4`) gần như ổn định (chỉ giảm nhẹ `0,6 đpt`, riêng Class 2 và 3 giữ nguyên), thì **Class 5 giảm tới 40,2 điểm phần trăm**, từ `441` xuống còn `231` True Positive. Chỉ riêng lớp này đã chiếm **85,7%** (`210/245`) tổng lượng True Positive giảm ròng của toàn hệ thống.
  >
  > Nhóm tiếp tục đặt câu hỏi phản biện: *liệu đây có phải do cảm biến không cung cấp đủ điểm LiDAR?*
  >
  > Kết quả đối chứng cho thấy: ở lát **dưới 8 điểm LiDAR**, cả v1 và v2 đều đạt Recall rất thấp quanh **8%** (`8,2% → 8,0%`). Đây là giới hạn cảm biến chung, không giải thích được phần tụt mới của v2. Ngược lại, ở lát **trên 20 điểm LiDAR**, Recall vẫn giảm từ **94,9%** xuống **90,4%** (`-4,5 đpt`), và ở cự ly gần **10–20 m** giảm tới **8,4 đpt**. Điều này chứng minh ngay cả khi tín hiệu LiDAR đầy đủ và rõ nét, v2 vẫn bỏ sót.
  >
  > Cuối cùng, mức giảm Recall ở vùng **gần khoảng đứt Ego** (`-3,7 đpt`) và **xa khoảng đứt Ego** (`-3,6 đpt`) gần như tương đương nhau. Vì vậy, chưa có cơ sở coi lỗi đồng bộ Ego là nguyên nhân chính làm tụt Recall tổng."
- **Câu chuyển slide:**
  > "Những kết quả cắt lát này giúp nhóm khoanh vùng được bất thường, nhưng để phân định rõ trách nhiệm từng đội, chúng em cần điều tra trực tiếp từng nhóm lỗi ở cấp độ episode."

---

### Slide 04 · Điều tra nguyên nhân gốc và sửa nhãn (`02:40 – 03:45`)

- **Thông điệp cốt lõi:** Lỗi mô hình (`MDL`) chiếm ưu thế trong mẫu triage (`50%`), nhưng lỗi nhãn (`LBL`, `27,5%`) cũng có thật — cần sửa nhãn khách quan dựa trên LiDAR, tuyệt đối không dựa vào dự đoán của v2.
- **Số liệu neo trên slide (Mẫu `40 / 1.009` episode v2):**
  - **MDL – Mô hình:** **`20/40` (`50,0%`)** — `14 id`, `3 miss`, `3 yaw`
  - **LBL – Nhãn:** **`11/40` (`27,5%`)** — `3 cls`, `3 miss`, `2 id`, `2 fp`, `1 size`
  - **PRC – Quy trình (`ego` gap):** **`6/40` (`15,0%`)** — `3 miss`, `2 fp`, `1 size`
  - **SNS – Cảm biến:** **`3/40` (`7,5%`)** — `3 miss`
  - **Ngân sách sửa nhãn:** **`25 / 30` thao tác** (`3` `delete_label` + `22` `set_size`)
- **Điều hướng tay / con trỏ:** Biểu đồ phân bố nguyên nhân bên trái → dẫn chứng định lượng của `MDL` & `LBL` bên phải → khung `fixes.csv` (`25/30` thao tác) phía dưới.
- **Lời thoại:**
  > "Từ tổng cộng **1.009 episode lỗi** của v2, nhóm lấy mẫu cố định **40 episode** theo mã nhóm và thực hiện điều tra, phản biện chéo để xác định nguyên nhân gốc.
  >
  > Kết quả phân loại trên mẫu cho thấy: **lỗi mô hình (`MDL`) chiếm 50%** (`20/40`), **lỗi nhãn (`LBL`) chiếm 27,5%** (`11/40`), **lỗi quy trình đồng bộ Ego (`PRC`) chiếm 15%** (`6/40`) và **giới hạn cảm biến (`SNS`) chiếm 7,5%** (`3/40`).
  >
  > Về phía mô hình, nhóm phát hiện những vật thể ở ngay gần **6,8 đến 11,9 mét**, mật độ LiDAR lên tới **420–1.448 điểm**, nhưng v2 vẫn bỏ sót hoặc nhảy ID. Đây là bằng chứng ưu tiên đội mô hình phải xử lý.
  >
  > Tuy nhiên, nhóm cũng xác nhận dữ liệu nhãn thực sự có lỗi: gồm **3 đoạn hộp ma** (`0–1` điểm LiDAR ở `< 35 m`), **22 track nhảy kích thước** đột ngột (lên tới `11,27 m²`) và **2 episode `fp`** thực chất là vật thật thiếu nhãn (`312,5–1.169` điểm LiDAR).
  >
  > Trong ngân sách tối đa 30 thao tác, nhóm xây dựng **25 thao tác** trong `fixes.csv` (3 lệnh xóa hộp ma và 22 lệnh chuẩn hóa kích thước theo trung vị các frame có `>= 5` điểm LiDAR). Nguyên tắc bất di bất dịch là **chỉ dùng bằng chứng LiDAR**, không bao giờ sửa Ground Truth để khớp với dự đoán của v2.
  >
  > Đồng thời, nhóm nêu rõ giới hạn suy luận: kết quả triage mẫu 40 giúp định hướng ưu tiên điều tra, nhưng **không đồng nghĩa 50% mức giảm Recall tổng là do mô hình**, vì mẫu chỉ xét các episode lỗi của v2."
- **Câu chuyển slide:**
  > "Từ các bằng chứng định lượng trên, nhóm bước sang câu hỏi quyết định của bài Lab: phiên bản v2 đã đủ điều kiện phát hành hay chưa?"

---

### Slide 05 · Weighted Recall và quyết định phát hành (`03:45 – 05:00`)

- **Thông điệp cốt lõi:** Quyết định **HOLD** v2, kèm lộ trình **Rework** rõ người chịu trách nhiệm và tiêu chí nghiệm thu định lượng để gỡ Hold.
- **Số liệu neo trên slide:**
  - Weighted Recall (trọng số `1: 3,0; 2: 2,5; 3: 1,5; 4: 1,0; 5: 1,0`): **`83,2%` (`13.664,5/16.420,5`) → `81,5%` (`13.377,5/16.420,5`)** (`-1,75 đpt`)
  - Độ nhạy trọng số ưu tiên Class 4–5 (`1–3: 1,0; 4–5: 2,0`): **`83,5% → 78,1%`** (`-5,42 đpt`)
  - **4 điều kiện gỡ HOLD:** Recall `>= 83,0%` | Weighted Recall `>= 83,2%` | Class 5 Recall `>= 80,0%` | `IDSW <= 49`
- **Điều hướng tay / con trỏ:** Bảng Weighted Recall phía trên → 3 khối Rework cho 3 đội → chốt vào khung **HOLD** và bảng 4 tiêu chí nghiệm thu ở cuối slide.
- **Lời thoại:**
  > "Để phản ánh mức độ ưu tiên khác nhau giữa các lớp giao thông, nhóm bổ sung chỉ số **Weighted Recall**.
  >
  > Với cùng một bộ trọng số cố định (`Class 1: 3,0; Class 2: 2,5; Class 3: 1,5; Class 4–5: 1,0`), Weighted Recall vẫn giảm từ **83,2%** xuống **81,5%** (`-1,75 đpt`). Khi đảo trọng số theo hướng ưu tiên Class 4 và Class 5, mức suy giảm vọt lên **5,42 điểm phần trăm** (`83,5% → 78,1%`), cho thấy cách chọn trọng số ảnh hưởng trực tiếp tới kết luận. Còn **IDSW** (`49 → 94`) được báo cáo tách biệt, không gộp vào Recall.
  >
  > Dựa trên toàn bộ bằng chứng kiểm định, nhóm chính thức đưa ra quyết định **HOLD** — chưa cho phép phát hành v2 — kèm yêu cầu **Rework** cho cả 3 bên:
  > 1. **Đội mô hình:** Khắc phục tụt Recall **Class 5** và tinh chỉnh cơ chế association của tracker.
  > 2. **Đội gán nhãn:** Áp dụng **25 thao tác** trong `fixes.csv`, gán bổ sung các vật thể thật bị thiếu nhãn trên CVAT, và bật kiểm tra tự động trước khi đóng job.
  > 3. **Đội dữ liệu / Pipeline:** Gắn cờ tách riêng các cửa sổ `±2` frame quanh **12 khoảng đứt `ego.json`** khi đánh giá tracker.
  >
  > Để được xem xét phát hành lại, hệ thống cần chạy đánh giá ghép cặp trên bộ nhãn đã làm sạch và đạt đủ 4 ngưỡng: **Recall ≥ 83,0%**, **Weighted Recall ≥ 83,2%**, **Class 5 Recall ≥ 80,0%** và **IDSW ≤ 49**."
- **Câu chuyển slide:**
  > "Tuy nhiên, nếu mỗi lần nâng cấp mô hình đều phải triage thủ công hơn một nghìn episode như vậy thì chi phí kiểm định sẽ rất lớn. Đó là lý do nhóm phát triển công cụ tự động hóa ở phần Bonus."

---

### Slide 06 · Bonus – Tự động hóa QA 3D và Demo (`05:00 – 07:00`)

- **Thông điệp cốt lõi:** Biến tri thức triage thủ công thành công cụ QA tự động (`temporal_label_auditor.py`) chạy offline trong tích tắc, hỗ trợ con người ra quyết định sửa nhãn có bằng chứng.
- **Số liệu neo trên slide:** Quét toàn bộ **`6.816` hộp 3D** & **`1.763` track** trong **`~340–391 ms`** (bản slide ghi mốc đo `339,5 ms`), phát hiện dị thường theo 4 nhóm và xuất `51` đề xuất xử lý trong ngân sách `30/30` thao tác (`dry-run valid=True`).
- **Lời thoại dẫn vào Demo (khoảng 50 giây):**
  > "Từ những lỗi lặp lại trong quá trình triage, nhóm đề xuất **5 tính năng nâng cao** cho hệ sinh thái CVAT (`ket-qua/cvat_features.md`): kiểm tra mật độ điểm LiDAR theo thời gian, phát hiện nhảy kích thước/lật góc quay, cảnh báo ID Switch, gắn cờ khoảng đứt Ego và xếp hạng ngân sách sửa nhãn.
  >
  > Trong đó, nhóm đã hiện thực và kiểm thử hoàn chỉnh công cụ **3D Temporal Label Quality Auditor** (`src/tinh-nang/temporal_label_auditor.py`). Công cụ quét toàn bộ **6.816 hộp** và **1.763 track** trên 5 sequence chỉ trong khoảng **339,5 mili giây**, tự động gắn cờ hộp ít điểm LiDAR, nhảy kích thước, lật yaw và đứt quãng thời gian, rồi xuất danh sách thao tác đề xuất vừa khít ngân sách 30 lệnh.
  >
  > Điểm cốt lõi là công cụ **hỗ trợ con người ra quyết định** dựa trên bằng chứng LiDAR, chứ không tự ý ghi đè nhãn. Sau đây là phần demo trực tiếp."

#### Trình tự thao tác Demo trực tiếp (khoảng 70 giây)

> **Lưu ý bảo mật dữ liệu:** Chỉ chạy CLI và show log tổng hợp / dữ liệu mô phỏng (`--demo-synthetic`), **không** chiếu dữ liệu hộp thô hay file trong `student_pack/` lên màn hình công khai.

1. **Bước 1 – Chạy kiểm định toàn bộ 5 sequence (~20 giây):**
   ```powershell
   python src/tinh-nang/temporal_label_auditor.py --seq all --out local/audit_report.json
   ```
   *Kết quả in ra thực tế:*
   ```text
   Audit complete in 391.34 ms | boxes=6816, tracks=1763, flagged_tracks=1062, flagged_frames=2078
   Anomalies by kind: {'size_jump': 398, 'low_support': 888, 'yaw_flip': 137, 'gap_discontinuity': 1013}
   Repair budget: 30/30 ops | dry-run valid=True, resolved=51
   Saved audit report -> local\audit_report.json
   ```
   *Nói khi chạy:* "Lệnh quét cả 5 sequence hoàn tất trong chưa tới 0,4 giây trên 6.816 hộp và 1.763 track, tự động phân loại 4 nhóm dị thường và kiểm tra `dry-run valid=True` cho 30 thao tác xếp hạng ưu tiên (xử lý được 51 dị thường)."

2. **Bước 2 – Demo tình huống lỗi mô phỏng an toàn (~25 giây):**
   ```powershell
   python src/tinh-nang/temporal_label_auditor.py --demo-synthetic
   ```
   *Kết quả in ra thực tế:*
   ```text
   Audit complete in 9.05 ms | boxes=6, tracks=1, flagged_tracks=1, flagged_frames=4
   Anomalies by kind: {'low_support': 1, 'size_jump': 2, 'yaw_flip': 2, 'gap_discontinuity': 1}
   Repair budget: 5/30 ops | dry-run valid=True, resolved=2
   ```
   *Nói khi chạy:* "Để minh họa chi tiết mà không lộ dữ liệu VinFast, kịch bản `--demo-synthetic` tạo 1 track giả lập có đủ 4 lỗi (hộp ma, nhảy kích thước, lật yaw, đứt gap) và công cụ bắt trúng cả 4 dị thường trong 9 mili giây."

3. **Bước 3 – Chốt phạm vi & giá trị ứng dụng (~15 giây):**
   *Nói rõ trung thực:* "Hiện tại công cụ chạy **offline qua CLI/JSON**, chưa tích hợp trực tiếp vào UI CVAT; nhưng nó giúp đội QA thu hẹp ngay phạm vi rà soát thủ công trước khi đóng job."

- **Câu kết toàn bài (~10 giây):**
  > "Thông qua bài Lab 28, nhóm chúng em xây dựng một quy trình kiểm định khép kín từ tái lập số liệu, khoanh vùng lỗi, xác định nguyên nhân gốc, sửa nhãn khách quan cho đến quyết định phát hành và tự động hóa kiểm tra chất lượng — đảm bảo mọi quyết định kỹ thuật đều đứng trên bằng chứng có thể kiểm chứng."

---

## 3. Chuẩn bị phản biện với Mentor (10 câu hỏi trọng tâm + Đáp án chuẩn)

1. **Tại sao sử dụng IoU `0,3` thay vì `0,5`?**
   > `IoU 0,3` là giao thức đánh giá chính thức của bài lab (trong `evalkit`). Nhóm đã kiểm tra độ nhạy bằng cách nâng ngưỡng lên `IoU 0,5`: Recall v1 giảm từ `82,1% (5.598/6.816)` xuống v2 `78,6% (5.359/6.816)`, tức `-3,5 đpt` — giữ nguyên hoàn toàn xu hướng suy giảm của v2.

2. **Có chắc chắn lỗi mô hình chiếm `50%` mức giảm Recall không?**
   > **Không.** `50%` (`20/40`) là tỷ lệ phân loại nguyên nhân **trong mẫu 40 episode lỗi của v2** (lấy mẫu có ưu tiên `24` episode thuộc nhóm `id/cls/yaw/size`). Vì mẫu chỉ xét v2 và không lấy mẫu đều trên toàn bộ `6.816` hộp, không được quy thẳng tỷ trọng `50%` này sang mức giảm `-3,59 đpt` Recall. Muốn tách định lượng phần đóng góp ròng, cần chạy đánh giá ghép cặp v1 vs v2 trên bộ nhãn đã làm sạch.

3. **Tại sao không sửa nhãn theo kết quả dự đoán của mô hình v2?**
   > Vì làm vậy sẽ gây **rò rỉ thông tin mô hình (data leakage / confirmation bias)** vào Ground Truth: nếu mô hình v2 đoán sai mà ta sửa nhãn theo v2 thì phép đo chất lượng v2 sẽ bị nâng khống. Mọi thao tác trong `fixes.csv` chỉ dựa trên bằng chứng vật lý độc lập là **mật độ điểm LiDAR** (`pts <= 1` cho hộp ma; trung vị kích thước tại frame `pts >= 5` cho nhảy size).

4. **Tại sao chỉ sửa `25` thao tác trong khi ngân sách cho phép `30` thao tác?**
   > Nhóm ưu tiên **độ chắc chắn và an toàn** theo nguyên tắc LiDAR-first: `3` lệnh `delete_label` cho 3 đoạn hộp ma xác nhận chắc chắn (`pts <= 1, dist < 35 m`) và `22` lệnh `set_size` cho 22 track nhảy kích thước lớn (`lab_size_jump >= 1,55 m²`). Với các trường hợp `fp` thiếu nhãn (`2` episode có `312,5–1.169` điểm), định dạng `fixes.csv` không hỗ trợ thêm hộp mới nên nhóm không ép sửa bừa mà đề xuất gán bổ sung trên CVAT.

5. **Tại sao Weighted Recall giảm ít hơn Recall thông thường (`-1,75 đpt` vs `-3,59 đpt`)?**
   > Vì bộ trọng số chính đặt trọng số cao cho **Class 1 (`3,0`)** và **Class 2 (`2,5`)** (hai lớp này rất ổn định ở v2, chỉ chênh `-0,5 đpt` và `+0,0 đpt`), trong khi **Class 5** — nơi gánh `85,7%` (`210/245`) lượng TP mất — chỉ mang trọng số `1,0`. Khi kiểm tra độ nhạy bằng bộ trọng số ưu tiên Class 4–5 (`2,0`), Weighted Recall tụt tới **`-5,42 đpt`** (`83,5% → 78,1%`).

6. **Tại sao chọn `HOLD` thay vì cho phát hành kèm theo dõi?**
   > Vì có **2 hồi quy nghiêm trọng đã xác nhận**: (a) Class 5 tụt **`-40,2 đpt`** (`84,5% → 44,3%`) ngay cả ở vùng nhiều điểm LiDAR, và (b) **IDSW tăng gần gấp đôi (`49 → 94`)** ảnh hưởng trực tiếp tới an toàn theo dõi quỹ đạo. Đồng thời, do dữ liệu vẫn còn lỗi nhãn và đứt `ego.json`, cần `Hold` để rework và đánh giá lại trên nhãn sạch trước khi quyết định phát hành.

7. **`339,5 ms` (hoặc `~391 ms`) có phải thời gian suy luận của mô hình AI không?**
   > **Không.** Đó là thời gian chạy **công cụ kiểm định nhãn `temporal_label_auditor.py`** quét toàn bộ `6.816` hộp 3D và `1.763` track trên 5 sequence (đọc JSON/CSV và tính toán dị thường theo thời gian), không phải latency suy luận của detector/tracker.

8. **Công cụ Auditor đã tích hợp hoàn chỉnh vào CVAT chưa?**
   > **Chưa.** Công cụ hiện là module **CLI chạy offline** (`src/tinh-nang/temporal_label_auditor.py`), nhận dữ liệu sequence và xuất báo cáo JSON/đề xuất sửa nhãn để kiểm chứng độc lập. Các đề xuất tích hợp trực tiếp vào UI CVAT được nhóm đặc tả ở mức kiến trúc P0/P1 trong `ket-qua/cvat_features.md`.

9. **Khoảng đứt `ego.json` (`PRC`) có phải nguyên nhân chính gây giảm Recall không?**
   > **Không phải nguyên nhân chính của tụt Recall tổng.** Phân tích cắt lát cho thấy lát gần khoảng đứt (`±2` frame quanh `12` gap) giảm **`-3,7 đpt`** (`88,5% → 84,8%`), gần như bằng mức giảm ở lát xa khoảng đứt (**`-3,6 đpt`**, `82,2% → 78,6%`). Tuy nhiên, `ego` gap gây ra `6/40` episode lỗi đồng thời trên nhiều track (`co_eps = 26–115`), nên vẫn cần tách cửa sổ `±2` frame này khi đo IDSW/Frag.

10. **Đã đo được Recall sau khi áp dụng `25` thao tác sửa nhãn chưa?**
    > **Chưa có kết quả chấm chính thức.** Trong khuôn khổ bài lab, nhóm nộp `ket-qua/fixes.csv` (đã pass kiểm tra định dạng, xung đột và ngân sách `25/30`) để coach đối chiếu với ground truth sạch ở mốc phút 110. Trong điều kiện gỡ `HOLD`, nhóm đã đặt yêu cầu chạy lại đánh giá ghép cặp v1 vs v2 sau khi áp dụng `25` thao tác này.

---

## 4. Bảng số liệu cần thuộc lòng trước khi trình bày

| Chỉ số | Giá trị chính xác | Ngữ cảnh nhanh |
| :--- | :--- | :--- |
| **Recall gộp v1 → v2** | **`83,4% → 79,8%`** (`-3,59 đpt`) | `5.683/6.816 → 5.438/6.816` (mất ròng **`245` TP**) |
| **Precision v1 → v2** | **`96,8% → 95,9%`** | `5.683/5.869 → 5.438/5.673` |
| **IDSW v1 → v2** | **`49 → 94`** (`+45`) | Consecutive-IDSW: `27 → 51`; Frag: `207 → 225` |
| **Class 5 Recall** | **`84,5% → 44,3%`** (**`-40,2 đpt`**) | `441/522 → 231/522`; chiếm **`85,7%` (`210/245`)** TP mất |
| **Lát `< 8` điểm LiDAR** | **`8,2% → 8,0%`** (`-0,2 đpt`) | `73/888 → 71/888` (giới hạn cảm biến chung) |
| **Lát `> 20` điểm LiDAR** | **`94,9% → 90,4%`** (`-4,5 đpt`) | `4.538/4.782 → 4.321/4.782` (bỏ sót vật rõ → MDL) |
| **Lát `10–20 m`** | **`89,2% → 80,8%`** (`-8,4 đpt`) | `1.044/1.171 → 946/1.171` |
| **Mẫu Triage** | **`40 / 1.009`** episode v2 | **`MDL 50% (20)` · `LBL 27,5% (11)` · `PRC 15% (6)` · `SNS 7,5% (3)`** |
| **Ngân sách sửa nhãn** | **`25 / 30`** thao tác | `3` `delete_label` + `22` `set_size` (LiDAR-first) |
| **Weighted Recall** | **`83,2% → 81,5%`** (`-1,75 đpt`) | `13.664,5 → 13.377,5 / 16.420,5`; nhạy Class 4–5: `-5,42 đpt` |
| **Tốc độ Auditor** | **`339,5 ms`** (slide) / **`~391 ms`** (chạy live) | Quét **`6.816` hộp** & **`1.763` track**, `dry-run valid=True`, xử lý `51` dị thường |

---

## 5. Những điểm cần lưu ý để tránh bị bắt lỗi

| Không nên nói | Nên nói chuẩn xác |
| :--- | :--- |
| "50% mức giảm Recall là do mô hình" | "**50% episode trong mẫu triage 40/1009** được phân loại là `MDL`" |
| "Class 5 giảm 40,2%" | "Class 5 giảm **40,2 điểm phần trăm** (từ 84,5% xuống 44,3%)" |
| "Nhóm đã sửa hết lỗi dữ liệu" | "Nhóm đã xây dựng **25 thao tác sửa nhãn có căn cứ LiDAR** trong ngân sách 30; lỗi thiếu nhãn đề xuất gán lại trên CVAT" |
| "Đã tích hợp xong vào CVAT" | "Đã hiện thực **công cụ QA chạy offline (CLI/JSON)** và đặc tả 5 tính năng tích hợp CVAT" |
| "Mô hình xử lý 6.816 hộp trong 339 ms" | "**Công cụ Auditor** quét kiểm định 6.816 hộp và 1.763 track trong ~339,5 ms" |
| "Đã chứng minh năng suất tăng X lần" | "Đã đo tốc độ quét tự động (~0,34–0,39 giây), **chưa benchmark đầy đủ thời gian rà thủ công**" |
| "Đã xác định toàn bộ nguyên nhân suy giảm" | "Đã khoanh vùng bất thường chính (Class 5, IDSW) và **định hướng ưu tiên điều tra + điều kiện gỡ Hold**" |

> **Tinh thần xuyên suốt bài trình bày:**  
> *Không quy kết theo giả thuyết. Kiểm định bằng dữ liệu, phân định bằng bằng chứng và cải thiện bằng công cụ.*
