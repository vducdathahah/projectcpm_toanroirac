# ProjectCPM — Quản lý tiến độ dự án (Đề tài 26)

Hệ thống tự cài đặt lõi thuật toán CPM/PERT/Crashing/RCPSP bằng Python thuần (`core/`), hình thức hóa Định lý T2 bằng Lean 4 (`lean/`), cung cấp REST API bằng FastAPI (`api/`) và kiểm tra tự động qua GitHub Actions CI.

## Cấu trúc thư mục
- `core/`: Lõi thuật toán (`cpm.py`, `constraints.py`, `pert.py`, `crashing.py`, `rcpsp.py`, `models.py`, `validators.py`, `io_psplib.py`).
- `api/`: REST API FastAPI (10 endpoints, Pydantic v2).
- `lean/`: Hình thức hóa Định lý T2 bằng Lean 4 core (yêu cầu M6).
- `docs/`: Quy ước chung (`conventions.md`), mô hình toán M1 & chứng minh T1–T2 (`m1_theory_t1_t2.md`), T3–T4 (`t3_t4_proofs.md`), báo cáo các phần T5/PERT/T6 (`.docx`).
- `experiments/`: Script thực nghiệm đối chứng cho CPM/Bellman-Ford, PERT/Monte Carlo và Crashing/Fulkerson.
- `tests/`: Bộ kiểm thử `pytest`.

## Thành viên & phân công nhiệm vụ

| STT | Tên & Mã Sinh Viên | Nhiệm vụ | Đóng góp cho sản phẩm |
| --- | --- | --- | --- |
| 1 | Vương Đức Đạt - 25112239 | **(Trưởng nhóm):** Chịu trách nhiệm chuẩn hóa mô hình toán (M1), chứng minh T1–T4, viết file **Lean 4 (M6)**, thiết kế API FastAPI và quản lý CI/CD + Pull Request review. | 25% |
| 2 | Bùi Phan Anh - 25112006 | **(Thuật toán Đồ thị & Tối ưu dòng):** Cài đặt và chứng minh CPM tổng quát (FS/SS/FF/SF + Max-lag với Bellman-Ford – T5), PERT/Monte Carlo, thuật toán Crashing Fulkerson (T6) và đối chứng HiGHS/NetworkX. | 25% |
| 3 | Bùi Thế Anh - 25112010 | **(Thuật toán RCPSP & Thực nghiệm hiệu năng):** Cài đặt và chứng minh RCPSP (Serial/Parallel SGS + FBI – T7), triển khai Hướng mở rộng, chạy bộ chuẩn PSPLIB (J30, J120) so sánh với OR-Tools CP-SAT, và chạy profiling/tối ưu hóa tốc độ (R8). | 25% |
| 4 | Lê Duy Anh - 25112004 | **(Frontend, Trực quan hóa & Kiểm thử toàn hệ thống):** Xây dựng giao diện React (Sơ đồ Gantt, sơ đồ mạng tương tác, biểu đồ quá tải tài nguyên, xử lý lỗi đầu vào R6), viết bộ Property-based testing (Hypothesis) và Mutation testing cùng nhóm. | 25% |

## Hướng dẫn chạy cục bộ

### 1. Cài đặt môi trường & chạy kiểm thử
```bash
python -m pip install -r api/requirements.txt pytest pytest-cov httpx mypy
mypy core api --ignore-missing-imports
python -m pytest -v
```

### 2. Chạy REST API FastAPI
```bash
uvicorn api.main:app --reload
```
Mở trình duyệt tại `http://127.0.0.1:8000/docs` để xem tài liệu Swagger và chạy thử các endpoint.

### 3. Kiểm chứng chứng minh Lean 4 (M6)
```bash
cd lean
lake build
```

## Quy trình Git
Không đẩy trực tiếp lên nhánh `main`. Tạo nhánh mới, mở Pull Request theo mẫu, đảm bảo cả hai check CI (`Lean 4 Proof Verification (M6)` và `Python Core & API Check`) xanh và có ít nhất 1 thành viên duyệt trước khi merge.