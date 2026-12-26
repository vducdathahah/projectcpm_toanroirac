# Kết quả Thực nghiệm N2: Đối chứng `core.solve_cpm`

## 1. Thông tin tái lập (R4, R5)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-26 17:49:39 |
| OS | Windows 11 (AMD64) |
| CPU | Intel64 Family 6 Model 141 Stepping 1, GenuineIntel |
| CPU Logical Cores | 12 |
| RAM | 15.73 GB |
| Python | 3.14.6 |
| NetworkX | 3.7 |
| Seed | 42 |
| Data Source | Dự án mẫu 10 công việc tự xây dựng + 1.000 DAG tổng hợp (seed=42) |

## 2. Đối chứng dự án mẫu 10 công việc (Tính tay vs `core.solve_cpm` vs NetworkX)
- **Thời gian hoàn thành dự án ($T$):** `36.0` (khớp 100% tính tay và NetworkX).
- **Đường găng:** `1 -> 2 -> 5 -> 7 -> 9 -> 10`.
- **Ghi chú kiểm thử đặc biệt:** Công việc 4 có `TF = 2`, `FF = 0`, kiểm chứng chính xác phân biệt Total Float và Free Float.
- **Kết luận N2-A:** **PASS (10/10 công việc khớp tuyệt đối)**

| ID | Tên công việc | d | ES | EF | LS | LF | TF | FF | Găng | Khớp tính tay & NX |
|---:|---|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|
| 1 | Khảo sát hiện trạng | 4 | 0 | 4 | 0 | 4 | 0 | 0 | Có | PASS |
| 2 | Thiết kế kiến trúc | 6 | 4 | 10 | 4 | 10 | 0 | 0 | Có | PASS |
| 3 | Chuẩn bị mặt bằng | 5 | 4 | 9 | 5 | 10 | 1 | 1 | Không | PASS |
| 4 | Mua sắm vật tư | 4 | 10 | 14 | 12 | 16 | 2 | 0 | Không | PASS |
| 5 | Thi công móng | 8 | 10 | 18 | 10 | 18 | 0 | 0 | Có | PASS |
| 6 | Lắp đặt hạ tầng phụ | 2 | 14 | 16 | 16 | 18 | 2 | 2 | Không | PASS |
| 7 | Thi công kết cấu | 9 | 18 | 27 | 18 | 27 | 0 | 0 | Có | PASS |
| 8 | Lắp đặt điện nước | 5 | 27 | 32 | 28 | 33 | 1 | 1 | Không | PASS |
| 9 | Hoàn thiện nội thất | 6 | 27 | 33 | 27 | 33 | 0 | 0 | Có | PASS |
| 10 | Nghiệm thu bàn giao | 3 | 33 | 36 | 33 | 36 | 0 | 0 | Có | PASS |

## 3. Đối chứng 1.000 DAG ngẫu nhiên (`core.solve_cpm` vs NetworkX)
| Chỉ số | Kết quả |
|---|---|
| Số lượng DAG kiểm thử | 1000 (seed = 42) |
| Tổng số công việc / cạnh đã kiểm tra | 27,037 công việc / 104,571 cạnh |
| Số DAG khớp 100% (ES, EF, LS, LF, TF, FF, găng) | **1000 / 1000** |
| Sai số tuyệt đối lớn nhất | `0.00e+00` |
| Tổng thời gian chạy `core.solve_cpm` | `0.1717 s` |
| Tổng thời gian chạy `NetworkX` | `1.5393 s` |
| Tốc độ nhanh hơn | `9.0x` |
