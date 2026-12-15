# Báo cáo gửi đội mô hình — Nhóm VietThinhHungLong (VIETTHINHHUNGLONG)

Một trang. Chỉ ghi số tổng hợp; không dán ảnh, nhãn hay số liệu từng hộp của dữ liệu VinFast.

## Kết luận ngắn (2 câu)

Recall gộp thay đổi từ 83.4% (5683/6816) ở v1 sang 79.8% (5438/6816) ở v2 (-3.6 điểm phần trăm). Nhóm VietThinhHungLong (VIETTHINHHUNGLONG) đề xuất quyết định **Hold** với điều kiện: Không release v2 khi recall gộp giảm 3.59 pp (83.38% -> 79.78%) và IDSW tăng gần gấp đôi (49 -> 94). Điều kiện gỡ Hold: khắc phục tracker association (giảm IDSW về <=49), chạy lại eval trên tập nhãn đã làm sạch (25 thao tác fixes.csv) và đạt weighted recall >= 83.2%.

## Suy giảm recall và phân loại nguyên nhân

Recall gộp v1 = 83.4% (5683/6816), v2 = 79.8% (5438/6816). Chênh lệch = -3.6 điểm phần trăm.

| Nguyên nhân | Số episode trong mẫu v2 | Số đã phân loại dùng làm mẫu số |
| --- | ---: | ---: |
| MDL | 21 | 40 |
| LBL | 10 | 40 |
| SNS | 3 | 40 |
| PRC | 6 | 40 |

Mẫu v2 gồm 40/1009 episode: MDL=21, LBL=10, SNS=3, PRC=6. Chưa đủ chứng cứ để quy phần chênh lệch recall cho từng nguyên nhân nếu chỉ dùng mẫu v2; cần đối chiếu cùng hộp và frame giữa v1 và v2.

## Căn cứ sửa nhãn

- Tổng số thao tác trong `ket-qua/fixes.csv`: 25 (giới hạn ≤ 30).
- Căn cứ LiDAR đã kiểm: 25 thao tác (3 delete_label tại các hộp ma pts<=1 & dist<35m; 22 set_size theo trung vị kích thước track trên các frame có pts>=5, không dùng match v2).
- Mức cải thiện chất lượng nhãn: Chờ kết quả chấm phần nhãn được khôi phục từ coach sau mốc phút 110.

## Phát hiện

| # | Nguyên nhân gốc | Bằng chứng (số) | Khuyến nghị | Ưu tiên |
| --- | --- | --- | --- | --- |
| 1 | MDL (Suy giảm tracker & detector v2) | 21/40 episode mẫu v2; IDSW tăng 49->94 (+45); recall gộp giảm 3.59 pp (5683/6816 -> 5438/6816). | Rà soát lại ngưỡng association & re-id của tracker v2 và bổ sung hard-negative/missed-object mining. | Cao |
| 2 | LBL (Nhiễu nhãn & nhảy kích thước) | 10/40 episode mẫu v2; phát hiện >=22 track có lab_size_jump >= 1.55 m^2 và 3 đoạn hộp ma pts<=1 ở dist<35m. | Áp dụng 25 thao tác sửa nhãn LiDAR-first trong ket-qua/fixes.csv và thêm gate kiểm tra nhảy kích thước khi QC. | Cao |
| 3 | PRC & SNS (Thiếu ego-pose & thưa điểm ở xa) | PRC=6/40, SNS=3/40; tổng cộng 12 khoảng hụt ego-pose trong 5 sequence gây đứt track. | Chặn ingest các frame mất đồng bộ ego-pose và tách lát đánh giá theo khoảng cách >=45m / pts<=2. | Trung bình |

## Recall có trọng số theo class

Trọng số từng class (1: 3.0, 2: 2.5, 3: 1.5, 4: 1.0, 5: 1.0): Ưu tiên cao hơn cho các class dễ tổn thương (class 1: 3.0, class 2: 2.5, class 3: 1.5, class 4-5: 1.0). Dùng cùng bộ trọng số cho v1 và v2.

| Phiên bản | Tổng trọng số hộp nhãn đã khớp | Tổng trọng số mọi hộp nhãn | Recall có trọng số | IDSW (báo riêng) |
| --- | ---: | ---: | ---: | ---: |
| v1 | 13664.5 | 16420.5 | 83.2% | 49 |
| v2 | 13377.5 | 16420.5 | 81.5% | 94 |

Recall thường giảm -3.59 pp (từ 83.38% xuống 79.78%), trong khi recall có trọng số giảm -1.75 pp (từ 83.22% xuống 81.47%). IDSW tăng mạnh từ 49 lên 94 (+45 lần đổi ID).

## Quyết định: Hold — điều kiện: Không release v2 khi recall gộp giảm 3.59 pp (83.38% -> 79.78%) và IDSW tăng gần gấp đôi (49 -> 94). Điều kiện gỡ Hold: khắc phục tracker association (giảm IDSW về <=49), chạy lại eval trên tập nhãn đã làm sạch (25 thao tác fixes.csv) và đạt weighted recall >= 83.2%.

Chi tiết trong `ket-qua/decision.md`.
