# Cắt lát — Nhóm VietThinhHungLong

Mỗi ô recall ghi cả tỉ lệ và tử số / mẫu số, ví dụ `71,2% (412/579)`. Lát có mẫu số dưới 30 ghi rõ `(ít mẫu: n<30)`. Dùng cùng điều kiện lọc hộp nhãn cho v1 và v2. Một hộp được tính vào tử số khi `lab_match >= 0`.

Tổng gộp 5 sequence: v1 `83,4% (5683/6816)`, v2 `79,8% (5438/6816)` (`-3,6 đpt`).

| Lát | Định nghĩa | Recall v1 (a/b) | Recall v2 (a/b) | Nhận xét |
| --- | --- | --- | --- | --- |
| Khoảng cách 0–10 m | 0 <= dist < 10 m (BEV từ tâm hộp nhãn tới xe ego) | 92,3% (492/533) | 91,2% (486/533) | v2−v1: -1,1 đpt |
| Khoảng cách 10–20 m | 10 <= dist < 20 m (BEV từ tâm hộp nhãn tới xe ego) | 89,2% (1044/1171) | 80,8% (946/1171) | v2−v1: -8,4 đpt |
| Khoảng cách 20–40 m | 20 <= dist <= 40 m (BEV từ tâm hộp nhãn tới xe ego) | 84,0% (2236/2662) | 79,0% (2103/2662) | v2−v1: -5,0 đpt |
| Khoảng cách > 40 m | dist > 40 m (BEV từ tâm hộp nhãn tới xe ego) | 78,0% (1911/2450) | 77,7% (1903/2450) | v2−v1: -0,3 đpt |
| Class 1 | cls == 1 | 82,8% (3808/4597) | 82,4% (3787/4597) | v2−v1: -0,5 đpt |
| Class 2 | cls == 2 | 91,0% (202/222) | 91,0% (202/222) | v2−v1: +0,0 đpt |
| Class 3 | cls == 3 | 80,6% (125/155) | 80,6% (125/155) | v2−v1: +0,0 đpt |
| Class 4 | cls == 4 | 83,9% (1107/1320) | 82,8% (1093/1320) | v2−v1: -1,1 đpt |
| Class 5 | cls == 5 | 84,5% (441/522) | 44,3% (231/522) | v2−v1: -40,2 đpt |
| < 8 điểm LiDAR trong hộp | n_points < 8 (theo cột n_points, src=label của support.csv) | 8,2% (73/888) | 8,0% (71/888) | v2−v1: -0,2 đpt |
| 8–20 điểm LiDAR trong hộp | 8 <= n_points <= 20 (theo support.csv, src=label) | 93,5% (1072/1146) | 91,3% (1046/1146) | v2−v1: -2,3 đpt |
| > 20 điểm LiDAR trong hộp | n_points > 20 (theo support.csv, src=label) | 94,9% (4538/4782) | 90,4% (4321/4782) | v2−v1: -4,5 đpt |
| Gần khoảng đứt dữ liệu | trong vòng <= 2 frame quanh một khoảng đứt trong seq["gaps"] | 88,5% (1127/1274) | 84,8% (1080/1274) | v2−v1: -3,7 đpt |
| Xa khoảng đứt dữ liệu | cách mọi khoảng đứt > 2 frame | 82,2% (4556/5542) | 78,6% (4358/5542) | v2−v1: -3,6 đpt |
| Sequence 01 (sequence_01) | hộp nhãn thuộc sequence_01 | 86,1% (1431/1662) | 81,2% (1350/1662) | v2−v1: -4,9 đpt |
| Sequence 02 (sequence_02) | hộp nhãn thuộc sequence_02 | 91,5% (987/1079) | 86,3% (931/1079) | v2−v1: -5,2 đpt |
| Sequence 03 (sequence_03) | hộp nhãn thuộc sequence_03 | 75,2% (869/1155) | 71,4% (825/1155) | v2−v1: -3,8 đpt |
| Sequence 04 (sequence_04) | hộp nhãn thuộc sequence_04 | 78,1% (1110/1422) | 75,3% (1071/1422) | v2−v1: -2,7 đpt |
| Sequence 05 (sequence_05) | hộp nhãn thuộc sequence_05 | 85,8% (1286/1498) | 84,2% (1261/1498) | v2−v1: -1,7 đpt |
| Vị trí đầu sequence (frame 0–19) | 0 <= frame <= 19 | 88,0% (2427/2758) | 83,8% (2310/2758) | v2−v1: -4,2 đpt |
| Vị trí giữa sequence (frame 20–39) | 20 <= frame <= 39 | 83,2% (1808/2174) | 79,2% (1722/2174) | v2−v1: -4,0 đpt |
| Vị trí cuối sequence (frame 40–59) | 40 <= frame <= 59 | 76,9% (1448/1884) | 74,6% (1406/1884) | v2−v1: -2,2 đpt |

## Lát nào suy giảm nhiều nhất từ v1 sang v2?

**Class 5**: v1 `84,5% (441/522)` → v2 `44,3% (231/522)` (chênh `-40,2 đpt`).

## Lát nào có recall thấp ở cả hai bản (khả năng không phải do mô hình)?

**< 8 điểm LiDAR trong hộp**: v1 `8,2% (73/888)` → v2 `8,0% (71/888)` (chênh `-0,2 đpt`).

## Lát có hỗ trợ LiDAR cao (> 20 điểm)

**> 20 điểm LiDAR trong hộp**: v1 `94,9% (4538/4782)` → v2 `90,4% (4321/4782)` (chênh `-4,5 đpt`).

## Lát làm thay đổi kết luận (so với xu hướng gộp)

**Class 5**: v1 `84,5% (441/522)` → v2 `44,3% (231/522)` (chênh `-40,2 đpt`). v2 mất 245 TP so với v1 (5683 → 5438); riêng class 5 mất 210 TP, tức `85,7% (210/245)` phần suy giảm.

**Bỏ class 5 (class 1–4)**: v1 `83,3% (5242/6294)` → v2 `82,7% (5207/6294)` (chênh `-0,6 đpt`).

Kết luận "v2 giảm 3,6 đpt" là một hồi quy tập trung ở class 5. Ở class 1–4 v2 chỉ giảm 0,6 đpt, còn class 2 và 3 không đổi (`91,0% (202/222)`, `80,6% (125/155)`).

## Phân tích theo thời gian và khoảng đứt dữ liệu

- **Gần / xa khoảng đứt**: v2 giảm `-3,7 đpt` (1127/1274 → 1080/1274) và `-3,6 đpt` (4556/5542 → 4358/5542). Hai mức gần bằng nhau, nên khoảng đứt dữ liệu (PRC) không giải thích được phần suy giảm ở mức gộp. Lát gần khoảng đứt còn có recall cao hơn lát xa ở cả hai bản.
- **Vị trí trong sequence**: recall v1 giảm dần từ đầu đến cuối sequence (88,0% → 83,2% → 76,9%), và v2 cũng vậy. Xu hướng này có sẵn từ v1, không do v2 gây ra. Phần v2 kém hơn v1 nhỏ nhất ở cuối sequence (`-2,2 đpt`, 1448/1884 → 1406/1884).
- **Số điểm LiDAR**: lát `< 8 điểm` thấp ở cả hai bản (8,2% → 8,0%), là giới hạn cảm biến chung. Lát `> 20 điểm` giảm `-4,5 đpt`: v2 bỏ sót cả vật thấy rõ, nghiêng về MDL.
