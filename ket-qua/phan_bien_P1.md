# Rà và phản biện chéo T4 — P1 Trần Thành Hùng

Đối chiếu với bảng quyết định trong `docs/TRIAGE_METHODOLOGY.md` (mục 3) và luật phân xử (mục 4). Mã của người khác giữ nguyên; người giữ episode quyết định có đổi hay không.

## A. 8 episode chính: thay đổi so với `triage.json` của nhóm

| Episode | Trước | Sau | Lý do |
| --- | --- | --- | --- |
| `05-cls-L1447-33` | MDL | LBL | Nhãn class 2, v2 đoán class 1; lwh 4,6×2,27×2,28 ≈ dự đoán 4,58×2,26×2,22; 13,1 m/s. Kiểm: class nhãn ở 4 frame còn lại của track 1447 |
| `04-id-P20162-23` | LBL | MDL | ID nhãn 1287/1289 cùng tồn tại; `04-id-L1287-23` đổi ID cùng f23 nên tracker nhảy giữa 2 vật. Kiểm: 1287/1289 cùng hiện diện ở f22–f24 |
| `02-miss-L1221-15` | MDL | LBL | Nhảy hướng nhãn 47° > 45° (luật phân xử); pts_min 26, 19,5 m. Kiểm: cú nhảy có rơi trong f15–f23 không |

Phân bố mẫu 40: MDL 21 → **20**, LBL 10 → **11**, PRC 6, SNS 3 không đổi.
**Cần cập nhật theo:** bảng nguyên nhân và phát hiện #1, #2 trong `report/team/group_report.md` (P4); bài học trong báo cáo P5.

## B. 5 episode phản biện chéo

| Episode | Mã | Ý kiến | Lý do (số) | Đề xuất |
| --- | --- | --- | --- | --- |
| `05-yaw-L1184-6` | MDL | Đồng ý có điều kiện | pts_med 11,5, nhãn ổn định (0,32 m², 10°), IoU 0,75 nhưng **thiếu dist** | Bổ sung dist. Nếu ≥ 45 m thì hướng xe mơ hồ do ít điểm, cân nhắc SNS |
| `03-id-L1353-47` | MDL | Đồng ý | 20 điểm, nhãn rất ổn định (0,10 m², 5,1°), 35,6 m | Thêm `near_gap` vào evidence |
| `02-id-P20026-3` | LBL | Đồng ý có điều kiện | side=P, 33 điểm, 2 ID nhãn, f3 sát đầu sequence | Kiểm như `04-id-P20162-23`: 2 ID nhãn **nối tiếp** thì LBL, **cùng tồn tại** thì MDL |
| `01-id-L1350-40` | MDL | Đồng ý | 94 điểm, nhãn ổn định (0,68 m², 2,2°), 42,2 m | — |
| `04-cls-L1268-20` | LBL | Đồng ý có điều kiện | Nhảy hướng nhãn 175,3° (lật), nhảy kích thước 1,39 m², 147 điểm | Episode `cls` nhưng evidence chỉ nêu yaw và size: thêm số về class (class nhãn đổi giữa các frame không, kích thước có hợp class không) |

Tổng kết: rà 13 episode, đổi 3 mã của mình, đồng ý 2 và đồng ý có điều kiện 3 episode của người khác.
