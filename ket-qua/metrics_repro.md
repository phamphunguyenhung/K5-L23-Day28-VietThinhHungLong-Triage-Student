# Tái lập số liệu — Nhóm VietThinhHungLong

Lệnh đã chạy (dán nguyên văn):

```
python -m evalkit --metrics all --v1
python -m evalkit --metrics all
python -m evalkit --metrics all --v1 --iou 0.5
python -m evalkit --metrics all --iou 0.5
python -m evalkit --metrics all --v1 --consecutive-idsw
python -m evalkit --metrics all --consecutive-idsw
```

## Gộp 5 sequence

| Chỉ số | Bản | Đội mô hình công bố | Nhóm đo | Chênh lệch | Tử số / mẫu số | Giải thích chênh lệch |
| --- | --- | --- | --- | --- | --- | --- |
| Recall | v1 | 83,4% | 83,4% | -0,0 đpt (rel -0,0%) | 5683/6816 | Khớp công bố trong sai số làm tròn 0,1% (IoU=0,3, tham lam). |
| Recall | v2 | 79,8% | 79,8% | +0,0 đpt (rel +0,0%) | 5438/6816 | Khớp công bố trong sai số làm tròn 0,1% (IoU=0,3, tham lam). |
| Precision | v1 | 96,8% | 96,8% | +0,0 đpt (rel +0,0%) | 5683/5869 | Khớp công bố trong sai số làm tròn 0,1% (IoU=0,3, tham lam). |
| Precision | v2 | 95,9% | 95,9% | -0,0 đpt (rel -0,0%) | 5438/5673 | Khớp công bố trong sai số làm tròn 0,1% (IoU=0,3, tham lam). |
| IDSW | v1 | 49 | 49 | +0 (rel +0,0%) | 49 (đổi pred ID trên track nhãn (kể cả cách quãng)) | Khớp công bố; đếm mọi lần đổi pred ID trên track nhãn. |
| IDSW | v2 | 94 | 94 | +0 (rel +0,0%) | 94 (đổi pred ID trên track nhãn (kể cả cách quãng)) | Khớp công bố; đếm mọi lần đổi pred ID trên track nhãn. |
| Frag | v1 | 207 | 207 | +0 (rel +0,0%) | 207 (tổng (số đoạn khớp − 1) trên track nhãn) | Khớp công bố; tổng (số đoạn khớp - 1) trên các track nhãn. |
| Frag | v2 | 225 | 225 | +0 (rel +0,0%) | 225 (tổng (số đoạn khớp − 1) trên track nhãn) | Khớp công bố; tổng (số đoạn khớp - 1) trên các track nhãn. |

Recall = TP / số hộp nhãn. Precision = TP / số hộp dự đoán. IDSW và Frag là số đếm sự kiện, ghi số đếm và cách đếm vào cột bằng chứng.

## Theo sequence (v1)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sequence_01 | 1662 | 1450 | 1431 | 86,1% (1431/1662) | 98,7% (1431/1450) | 18 | 57 |
| sequence_02 | 1079 | 987 | 987 | 91,5% (987/1079) | 100,0% (987/987) | 0 | 26 |
| sequence_03 | 1155 | 1006 | 869 | 75,2% (869/1155) | 86,4% (869/1006) | 12 | 33 |
| sequence_04 | 1422 | 1125 | 1110 | 78,1% (1110/1422) | 98,7% (1110/1125) | 10 | 50 |
| sequence_05 | 1498 | 1301 | 1286 | 85,8% (1286/1498) | 98,8% (1286/1301) | 9 | 41 |

## Theo sequence (v2)

| Sequence | Số hộp nhãn | Số hộp dự đoán | TP | Recall | Precision | IDSW | Frag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sequence_01 | 1662 | 1378 | 1350 | 81,2% (1350/1662) | 98,0% (1350/1378) | 25 | 62 |
| sequence_02 | 1079 | 941 | 931 | 86,3% (931/1079) | 98,9% (931/941) | 11 | 32 |
| sequence_03 | 1155 | 969 | 825 | 71,4% (825/1155) | 85,1% (825/969) | 22 | 34 |
| sequence_04 | 1422 | 1099 | 1071 | 75,3% (1071/1422) | 97,5% (1071/1099) | 20 | 54 |
| sequence_05 | 1498 | 1286 | 1261 | 84,2% (1261/1498) | 98,1% (1261/1286) | 16 | 43 |

## Thử nghiệm độ nhạy (IoU = 0,5 & `--consecutive-idsw`)

| Cấu hình | Bản | TP/GT | Recall | TP/Pred | Precision | IDSW | Frag |
| --- | --- | --- | --- | --- | --- | --- | --- |
| IoU=0,3 (chuẩn) | v1 | 5683/6816 | 83,4% | 5683/5869 | 96,8% | 49 | 207 |
| IoU=0,3 (chuẩn) | v2 | 5438/6816 | 79,8% | 5438/5673 | 95,9% | 94 | 225 |
| IoU=0,5 | v1 | 5598/6816 | 82,1% | 5598/5869 | 95,4% | 48 | 221 |
| IoU=0,5 | v2 | 5359/6816 | 78,6% | 5359/5673 | 94,5% | 92 | 233 |
| IoU=0,3 + consecutive-idsw | v1 | 5683/6816 | 83,4% | 5683/5869 | 96,8% | 27 | 207 |
| IoU=0,3 + consecutive-idsw | v2 | 5438/6816 | 79,8% | 5438/5673 | 95,9% | 51 | 225 |

## Giao thức đã kiểm

- Ngưỡng IoU: `0,3` (chuẩn công bố); đã kiểm thêm `0,5`.
- Cách khớp: Tham lam theo BEV IoU cao nhất trước (`evalkit.core.match_boxes`).
- Có xét class không: Không (khớp hình học BEV 2D, bỏ qua `z`, `h` và `cls`).
- Cách gộp sequence: Cộng tử số và mẫu số trên 5 sequence rồi mới chia (`evalkit.core.summarize`).
- Nếu có số không khớp công bố: Đối chiếu hai phép thử `IoU=0,5` và `--consecutive-idsw` ở bảng độ nhạy phía trên.
