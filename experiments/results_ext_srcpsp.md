# Kết quả Hướng mở rộng: RCPSP Ngẫu nhiên (SRCPSP)

## 1. Thiết lập mô phỏng (R4, R5)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-28 01:22:48 |
| OS / Python | Windows 11 / Python 3.14.4 |
| Số kịch bản Monte Carlo mỗi cấu hình | `300` |
| Seed cố định | `42` |
| Phân phối | `triangular` và `lognormal` với $CV \in \{0.15, 0.30, 0.50\}$ |
| Tổng số cấu hình kiểm thử | 30 |

## 2. Tóm tắt số lần thắng theo kỳ vọng makespan
| Chính sách | Số cấu hình đạt trung bình thấp nhất | Tỷ lệ |
|---|---:|---:|
| `RB_det_FBI` | 14 / 30 | 46.7% |
| `List_LFT` | 14 / 30 | 46.7% |
| `List_FBI` | 2 / 30 | 6.7% |

## 3. Bảng chi tiết: Trung bình (P90)
| Thực thể | Phân phối | CV | `RB_det_FBI` | `List_LFT` | `List_FBI` | Tốt nhất |
|---|---|---:|---:|---:|---:|:---:|
| `j301_1` | triangular | 0.15 | 45.18 (47) | 45.14 (47) | 45.11 (47) | **List_FBI** |
| `j301_1` | triangular | 0.30 | 47.87 (51) | 48.35 (53) | 48.20 (53) | **RB_det_FBI** |
| `j301_1` | triangular | 0.50 | 52.38 (58) | 52.61 (59) | 52.57 (59) | **RB_det_FBI** |
| `j301_1` | lognormal | 0.15 | 45.17 (48) | 45.13 (49) | 44.94 (48) | **List_FBI** |
| `j301_1` | lognormal | 0.30 | 47.97 (54) | 47.97 (55) | 47.97 (55) | **RB_det_FBI** |
| `j301_1` | lognormal | 0.50 | 52.24 (63) | 51.31 (63) | 51.59 (62) | **List_LFT** |
| `j305_1` | triangular | 0.15 | 55.73 (58) | 61.00 (64) | 60.80 (63) | **RB_det_FBI** |
| `j305_1` | triangular | 0.30 | 59.29 (64) | 64.03 (69) | 63.63 (69) | **RB_det_FBI** |
| `j305_1` | triangular | 0.50 | 64.25 (72) | 68.86 (78) | 68.31 (77) | **RB_det_FBI** |
| `j305_1` | lognormal | 0.15 | 55.43 (59) | 60.00 (65) | 59.66 (64) | **RB_det_FBI** |
| `j305_1` | lognormal | 0.30 | 58.93 (66) | 62.15 (71) | 61.95 (70) | **RB_det_FBI** |
| `j305_1` | lognormal | 0.50 | 63.75 (76) | 66.02 (81) | 65.70 (79) | **RB_det_FBI** |
| `j3010_1` | triangular | 0.15 | 46.98 (54) | 46.52 (50) | 47.04 (50) | **List_LFT** |
| `j3010_1` | triangular | 0.30 | 51.47 (58) | 49.01 (54) | 49.79 (55) | **List_LFT** |
| `j3010_1` | triangular | 0.50 | 55.20 (63) | 52.24 (59) | 52.89 (60) | **List_LFT** |
| `j3010_1` | lognormal | 0.15 | 46.39 (53) | 45.86 (49) | 46.62 (50) | **List_LFT** |
| `j3010_1` | lognormal | 0.30 | 49.74 (56) | 47.79 (54) | 48.34 (54) | **List_LFT** |
| `j3010_1` | lognormal | 0.50 | 53.15 (62) | 50.70 (60) | 50.92 (62) | **List_LFT** |
| `synth_j20_s42` | triangular | 0.15 | 54.05 (57) | 53.50 (56) | 53.50 (56) | **List_LFT** |
| `synth_j20_s42` | triangular | 0.30 | 56.58 (61) | 55.75 (61) | 55.75 (61) | **List_LFT** |
| `synth_j20_s42` | triangular | 0.50 | 60.01 (68) | 58.96 (67) | 58.97 (67) | **List_LFT** |
| `synth_j20_s42` | lognormal | 0.15 | 54.08 (57) | 52.59 (57) | 52.59 (57) | **List_LFT** |
| `synth_j20_s42` | lognormal | 0.30 | 56.51 (63) | 53.97 (63) | 53.98 (63) | **List_LFT** |
| `synth_j20_s42` | lognormal | 0.50 | 59.63 (71) | 55.43 (69) | 55.69 (70) | **List_LFT** |
| `synth_j30_s43` | triangular | 0.15 | 96.67 (102) | 100.51 (105) | 100.51 (105) | **RB_det_FBI** |
| `synth_j30_s43` | triangular | 0.30 | 101.40 (109) | 103.58 (112) | 103.58 (112) | **RB_det_FBI** |
| `synth_j30_s43` | triangular | 0.50 | 107.10 (119) | 108.67 (122) | 108.67 (122) | **RB_det_FBI** |
| `synth_j30_s43` | lognormal | 0.15 | 96.09 (102) | 98.59 (104) | 98.59 (104) | **RB_det_FBI** |
| `synth_j30_s43` | lognormal | 0.30 | 99.25 (109) | 99.65 (111) | 99.65 (111) | **RB_det_FBI** |
| `synth_j30_s43` | lognormal | 0.50 | 103.71 (119) | 102.15 (123) | 102.17 (123) | **List_LFT** |

## 4. Nhận xét & phạm vi kết luận (M5)
- Trong `30` cấu hình mô phỏng: `RB_det_FBI` thắng **14/30**, `List_LFT` thắng **14/30**, và `List_FBI` thắng **2/30** (không có một chính sách thống trị tuyệt đối mọi cấu hình).
- **Vì sao có sự đánh đổi này?** Chính sách nền `RB_det_FBI` giữ mốc bắt đầu của lịch tất định SGS+FBI (thuộc lớp *active*), tránh lỗi *non-delay* trên các thực thể chật tài nguyên (như `j305_1`: `55.43` so với `60.00` của `List_LFT` ở `lognormal, CV=0.15`). Ngược lại, khi độ biến thiên tăng cao (`CV = 0.50`, `lognormal` trên `j301_1` và `synth_j30_s43`) hoặc mạng ít kẹt tài nguyên (`j3010_1`, `synth_j20_s42`), chính sách phản ứng `List_LFT` (chạy trên `parallel_sgs`) tận dụng sớm tài nguyên được giải phóng nên đạt kỳ vọng thấp hơn.
- Kết quả này là *(b) kết quả mô phỏng trên tập thực thể mẫu và phân phối giả định*; cần kiểm chứng thêm nếu thời lượng các công việc có tương quan chéo hoặc ràng buộc ngày giao hàng cố định trong thực tế.
