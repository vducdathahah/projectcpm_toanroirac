# Kết quả Thực nghiệm N3: Benchmark 20.000 công việc & Đối chứng Crashing vs HiGHS

## 1. Thông tin tái lập (R4, R5)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-26 11:12:24 |
| OS | Linux 6.8.0-1073-azure (x86_64) |
| CPU | x86_64 |
| CPU Logical Cores | 2 |
| RAM | 7.76 GB |
| Python | 3.14.2 |
| SciPy (HiGHS) | 1.18.1 |
| NumPy | 2.5.5 |
| Seed | 42 |
| Data Source | DAG tổng hợp 20.000 việc + 25 ca thử Crashing (seed=42) |

## 2. Benchmark hiệu năng 20.000 công việc (Yêu cầu < 1 giây)
- **Quy mô DAG:** `20,000` công việc, `59,994` cạnh (seed = `42`).
- **Tiến độ gốc / sau cập nhật:** `26349.0` → `29770.2` (2.000 việc hoàn thành, 500 việc đang thực hiện).
- **Số lần đo lặp:** `5` lần.

| Phép đo | Trung bình (ms) | Lớn nhất (ms) | Mục tiêu < 1.000 ms |
|---|---:|---:|:---:|
| `core.solve_cpm` (full + validate) | 135.47 | 193.01 | PASS |
| `core.update_progress` (có `topo_order_cache`) | 86.10 | 115.96 | PASS |
| `core.update_progress` (không cache) | 213.28 | 321.21 | PASS |

## 3. Đối chứng `core.solve_crashing_fulkerson` vs `scipy.optimize.linprog` (HiGHS)
- **Tổng số ca thử:** `25 / 25` PASS (`186` điểm kiểm tra bao gồm toàn bộ breakpoint + điểm nội suy trung gian).
- **Sai số chi phí lớn nhất toàn bộ ca thử:** `0.00e+00`.

| Ca thử | Số việc | Số cạnh | $T_{norm}$ | $T_{min}$ | Breakpoints | Mốc KT | Chi phí cực đại | Sai số max | Fulkerson (ms) | Kết quả |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|
| Classic_6_Tasks | 6 | 7 | 21.0 | 11.0 | 6 | 7 | 620.0 | `0.00e+00` | 0.94 | **PASS** |
| Standard_10_Tasks | 10 | 12 | 36.0 | 18.0 | 9 | 10 | 1205.0 | `0.00e+00` | 1.70 | **PASS** |
| Random_Crash_01 | 15 | 36 | 74.0 | 57.0 | 7 | 8 | 1008.0 | `0.00e+00` | 4.96 | **PASS** |
| Random_Crash_02 | 10 | 13 | 55.0 | 30.0 | 6 | 7 | 2342.0 | `0.00e+00` | 2.10 | **PASS** |
| Random_Crash_03 | 13 | 22 | 48.0 | 30.0 | 5 | 6 | 1210.0 | `0.00e+00` | 2.95 | **PASS** |
| Random_Crash_04 | 18 | 38 | 65.0 | 49.0 | 8 | 9 | 1699.0 | `0.00e+00` | 8.29 | **PASS** |
| Random_Crash_05 | 14 | 11 | 36.0 | 21.0 | 5 | 6 | 759.0 | `0.00e+00` | 2.90 | **PASS** |
| Random_Crash_06 | 20 | 55 | 83.0 | 52.0 | 10 | 11 | 3705.0 | `0.00e+00` | 13.61 | **PASS** |
| Random_Crash_07 | 13 | 15 | 64.0 | 30.0 | 7 | 8 | 3455.0 | `0.00e+00` | 5.41 | **PASS** |
| Random_Crash_08 | 17 | 35 | 61.0 | 45.0 | 7 | 8 | 2441.0 | `0.00e+00` | 6.80 | **PASS** |
| Random_Crash_09 | 6 | 4 | 27.0 | 22.0 | 3 | 4 | 560.0 | `0.00e+00` | 0.61 | **PASS** |
| Random_Crash_10 | 20 | 45 | 75.0 | 38.0 | 13 | 14 | 3055.0 | `0.00e+00` | 21.40 | **PASS** |
| Random_Crash_11 | 20 | 67 | 84.0 | 54.0 | 7 | 8 | 2979.0 | `0.00e+00` | 9.59 | **PASS** |
| Random_Crash_12 | 7 | 4 | 25.0 | 18.0 | 3 | 4 | 553.0 | `0.00e+00` | 0.84 | **PASS** |
| Random_Crash_13 | 8 | 7 | 54.0 | 32.0 | 5 | 6 | 1260.0 | `0.00e+00` | 1.37 | **PASS** |
| Random_Crash_14 | 10 | 17 | 37.0 | 21.0 | 8 | 9 | 2446.0 | `0.00e+00` | 4.26 | **PASS** |
| Random_Crash_15 | 18 | 24 | 66.0 | 39.0 | 7 | 8 | 1490.0 | `0.00e+00` | 46.99 | **PASS** |
| Random_Crash_16 | 13 | 16 | 39.0 | 33.0 | 4 | 5 | 652.0 | `0.00e+00` | 5.45 | **PASS** |
| Random_Crash_17 | 8 | 4 | 28.0 | 23.0 | 3 | 4 | 231.0 | `0.00e+00` | 1.48 | **PASS** |
| Random_Crash_18 | 6 | 2 | 26.0 | 11.0 | 5 | 6 | 1335.0 | `0.00e+00` | 1.92 | **PASS** |
| Random_Crash_19 | 16 | 32 | 74.0 | 48.0 | 9 | 10 | 2669.0 | `0.00e+00` | 11.85 | **PASS** |
| Random_Crash_20 | 20 | 55 | 94.0 | 66.0 | 7 | 8 | 2293.0 | `0.00e+00` | 10.29 | **PASS** |
| Random_Crash_21 | 18 | 47 | 55.0 | 47.0 | 5 | 6 | 961.0 | `0.00e+00` | 7.49 | **PASS** |
| Random_Crash_22 | 7 | 4 | 26.0 | 18.0 | 4 | 5 | 498.0 | `0.00e+00` | 0.88 | **PASS** |
| Random_Crash_23 | 15 | 23 | 68.0 | 39.0 | 8 | 9 | 2215.0 | `0.00e+00` | 5.71 | **PASS** |
