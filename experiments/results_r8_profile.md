# Kết quả Thực nghiệm R8: Hiệu năng (Median / IQR) & Tối ưu theo Profiler

## 1. Cấu hình máy & thông tin tái lập (R4, R8)
| Thông số | Giá trị |
|---|---|
| Run Timestamp | 2026-12-28 01:21:53 |
| OS | Windows 11 (AMD64) |
| CPU | Intel64 Family 6 Model 142 Stepping 12, GenuineIntel |
| CPU Logical Cores | 4 |
| RAM | 7.81 GB |
| Python | 3.14.4 |
| Số lần lặp đo (`RUNS`) | `15` (multipass: `5`) |
| Seed | `42` |

## 2. Benchmark 20.000 công việc (59.994 cạnh — N3, lặp 15 lần)
| Phép đo | Trung vị (ms) | IQR (ms) | Min–Max (ms) | Ngưỡng < 1.000 ms |
|---|---:|---:|---:|:---:|
| `core.solve_cpm` (full + validate) | **439.30** | 131.79 | 317.69–647.39 | PASS |
| `core.update_progress` (chưa cache) | **750.92** | 357.83 | 446.88–1201.79 | FAIL |
| `core.update_progress` (có `topo_order_cache`) | **313.31** | 146.67 | 204.77–614.02 | PASS |

-> Tối ưu cache thứ tự tô-pô giúp giảm thời gian trung vị của `update_progress` từ **`750.92 ms`** xuống **`313.31 ms`** (**nhanh hơn `2.40×`**).

## 3. Tối ưu `core.rcpsp.serial_sgs` (120 công việc thật, 20 lịch/lần, lặp 15 lần)
Điểm nóng phát hiện bởi `cProfile`: (1) quét tuyến tính $O(n^2)$ danh sách `remaining` + `all(scheduled[p])`; (2) gọi `req[k] == 0` trong vòng trong cùng; (3) quét xuôi từ đầu cửa sổ khi gặp quá tải tài nguyên.
Thay đổi tối ưu: chuyển sang **min-heap** theo vị trí ưu tiên + bộ đếm `unsched_preds` ($O((n+m)\log n)$), lọc trước `active_k`, và **quét ngược** để nhảy xa hơn khi gặp điểm quá tải. Kết quả `st_b == st_a` khớp tuyệt đối 100%.

| Phiên bản | Trung vị (ms) | IQR (ms) | Min–Max (ms) | Tăng tốc |
|---|---:|---:|---:|---:|
| Trước tối ưu (`_baseline_serial_sgs`) | 68.41 | 17.48 | 32.44–88.97 | 1.00× |
| Sau tối ưu (`core.rcpsp.serial_sgs`) | **59.64** | 36.78 | 24.77–93.24 | **1.15×** |
| `solve_rcpsp_multipass` (500 lịch + FBI, tham chiếu) | 1932.22 | 1480.43 | 527.54–2227.49 | — |

### Kết quả `cProfile` trước tối ưu (50 lịch × 120 việc)
```text
182402 function calls in 0.274 seconds

   Ordered by: internal time
   List reduced from 9 to 8 due to restriction <8>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
       50    0.163    0.003    0.272    0.005 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\experiments\exp_r8_profile.py:42(_baseline_serial_sgs)
    85000    0.042    0.000    0.042    0.000 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\experiments\exp_r8_profile.py:57(<genexpr>)
     6150    0.041    0.000    0.062    0.000 {built-in method builtins.max}
    85000    0.021    0.000    0.021    0.000 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\experiments\exp_r8_profile.py:61(<genexpr>)
     6100    0.005    0.000    0.005    0.000 {method 'pop' of 'list' objects}
        1    0.001    0.001    0.273    0.273 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\experiments\exp_r8_profile.py:201(<lambda>)
        1    0.001    0.001    0.001    0.001 {method 'disable' of '_lsprof.Profiler' objects}
       50    0.000    0.000    0.000    0.000 {built-in method builtins.sum}
```

### Kết quả `cProfile` sau tối ưu (50 lịch × 120 việc)
```text
18502 function calls in 0.111 seconds

   Ordered by: internal time
   List reduced from 9 to 8 due to restriction <8>

   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
       50    0.102    0.002    0.110    0.002 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\core\rcpsp.py:123(serial_sgs)
     6100    0.003    0.000    0.003    0.000 {built-in method _heapq.heappop}
     6050    0.002    0.000    0.002    0.000 {built-in method _heapq.heappush}
     6150    0.001    0.000    0.001    0.000 {built-in method builtins.len}
        1    0.001    0.001    0.111    0.111 C:\Users\admin\.gemini\antigravity\scratch\projectcpm_toanroirac\experiments\exp_r8_profile.py:202(<lambda>)
       50    0.000    0.000    0.000    0.000 {built-in method builtins.sum}
        1    0.000    0.000    0.000    0.000 {method 'disable' of '_lsprof.Profiler' objects}
       50    0.000    0.000    0.000    0.000 {built-in method builtins.max}
```
