# Kết quả Thực nghiệm N1: PSPLIB J30 & J120 (5.000 lịch vs OR-Tools CP-SAT)

## 1. Thông tin tái lập & phạm vi dữ liệu (R4, R5, R8)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-28 02:03:39 |
| OS | Windows 11 (AMD64) |
| CPU | Intel64 Family 6 Model 142 Stepping 12, GenuineIntel |
| CPU Logical Cores | 4 (workers = 4) |
| Python | 3.14.4 |
| OR-Tools | 9.15.6755 |
| Seed | `42` |
| Ngân sách lịch tự cài đặt | Tối đa `5000` lịch/thực thể (`RBRS + SSGS/PSGS + FBI`) |
| Giới hạn thời gian OR-Tools CP-SAT | **Bằng đúng thời gian chạy thực tế** của `solve_rcpsp_multipass` trên từng thực thể (`num_search_workers = 1`) |
| Nguồn dữ liệu | PSPLIB chính thức (Kolisch & Sprecher, 1997) — https://www.om-db.wi.tum.de/psplib/getdata.php?mode=sm (truy cập `2026-12-28`) |
| Tổng thời gian chạy thực nghiệm | `1144.3 s` |

## 2. Kết quả bộ J30 (480 / 480 thực thể chính thức)
| Chỉ số | Tự cài đặt (`RBRS+SGS+FBI`, ≤ 5.000 lịch) | OR-Tools CP-SAT (cùng giới hạn thời gian) |
|---|---:|---:|
| Số thực thể có nghiệm khả thi | 480/480 (100% hợp lệ) | 480/480 (vô nghiệm trong hạn: 0) |
| Số lịch tối đa sinh/thực thể | `5000` | — |
| Sai lệch TB so với `OPT` (`j30opt.sm`) | **0.26%** | 0.06% |
| Sai lệch trung vị / lớn nhất so với `OPT` | 0.00% / 4.88% | — |
| Số thực thể đạt đúng `OPT` | **426 / 480** (88.8%) | 467 / 480 |
| Thời gian chạy — Trung vị (IQR) | `3.787s` (`1.939s`) | `0.062s` (`0.082s`) |
| So sánh trực tiếp (trên các ca CP-SAT ra nghiệm) | Thắng: **4** · Hòa: **428** · Thua: **48** | — |

## 3. Kết quả bộ J120 (mẫu phân tầng 60/600 thực thể (bao phủ đủ 60/60 nhóm tham số))
| Chỉ số | Tự cài đặt (`RBRS+SGS+FBI`, ≤ 5.000 lịch) | OR-Tools CP-SAT (cùng giới hạn thời gian) |
|---|---:|---:|
| Số thực thể có nghiệm khả thi | 60/60 (100% hợp lệ) | 60/60 (vô nghiệm trong hạn: 0) |
| Số lịch tối đa sinh/thực thể | `5000` | — |
| Sai lệch TB so với cận dưới đường găng (`LB_CPM`) | **35.76%** | 36.90% |
| Sai lệch trung vị so với `LB_CPM` | 13.24% | — |
| Sai lệch TB so với `j120lb.sm` / `j120hrs.sm` | 8.20% (trên 19 ca có trong `j120lb.sm`) / 5.50% | — |
| Thời gian chạy — Trung vị (IQR) | `21.208s` (`12.487s`) | `20.632s` (`26.625s`) |
| So sánh trực tiếp (trên các ca CP-SAT ra nghiệm) | Thắng: **22** · Hòa: **24** · Thua: **14** | — |

## 4. Ghi chú diễn giải (M4, M5)
- Mọi nghiệm do `core.rcpsp.solve_rcpsp_multipass` sinh ra đều được kiểm chứng độc lập bằng `verify_rcpsp_feasibility` (100% thỏa ràng buộc thứ tự và sức chứa tài nguyên).
- Số liệu chi tiết từng thực thể được lưu tại `experiments/results_n1_j30.csv` và `experiments/results_n1_j120.csv`.
- Các kết quả này là *(b) kết quả tính toán trên bộ chuẩn học thuật PSPLIB*, không suy rộng cho các bài toán công nghiệp có thêm ràng buộc ngoài mô hình Single-Mode RCPSP (như tài nguyên không tái tạo, lịch nghỉ, đa chế độ).
