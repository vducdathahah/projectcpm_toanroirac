# ProjectCPM — Hệ thống Quản lý & Tối ưu Tiến độ Dự án (Đề tài 26)

[![Sản phẩm Web](https://img.shields.io/badge/Sản%20phẩm%20Web-Render-46E3B7?style=for-the-badge&logo=render&logoColor=white)](https://projectcpm-toanroirac.onrender.com/)
[![API Docs](https://img.shields.io/badge/Swagger%20UI-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://projectcpm-toanroirac.onrender.com/docs)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React%2018-TypeScript%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Lean 4](https://img.shields.io/badge/Lean%204-v4.36.0%20Verified-7B61FF?style=for-the-badge)](https://lean-lang.org/)

**ProjectCPM** là hệ thống quản lý và tối ưu hóa tiến độ dự án toàn diện cho bài toán **CPM / PERT / Crashing / RCPSP**. Dự án kết hợp lõi thuật toán tự cài đặt bằng Python thuần (`core/`), hình thức hóa và chứng minh chặt chẽ bằng **Lean 4** (`lean/`), dịch vụ **REST API FastAPI** (`api/`), giao diện web tương tác **React + TypeScript** (`frontend/`), cùng quy trình kiểm thử và kiểm toán tự động trên **GitHub Actions CI**.

---

## 🌐 Sản phẩm

- **Trang web sản phẩm (Live Demo):** [https://projectcpm-toanroirac.onrender.com/](https://projectcpm-toanroirac.onrender.com/)

| Hạng mục sản phẩm | Liên kết / Đường dẫn | Mô tả |
| --- | --- | --- |
| **Ứng dụng Web (Live Demo)** | [https://projectcpm-toanroirac.onrender.com/](https://projectcpm-toanroirac.onrender.com/) | Giao diện tương tác cho toàn bộ chức năng CPM / PERT / Crashing / RCPSP |
| **Tài liệu API (Swagger UI)** | [https://projectcpm-toanroirac.onrender.com/docs](https://projectcpm-toanroirac.onrender.com/docs) | Chạy thử trực tiếp 10 endpoint REST API FastAPI |
| **Kiểm tra trạng thái dịch vụ** | [https://projectcpm-toanroirac.onrender.com/health](https://projectcpm-toanroirac.onrender.com/health) | Endpoint kiểm tra tình trạng hoạt động của backend |
| **Lõi thuật toán & Backend/Frontend** | `core/` · `api/` · `frontend/` | Python thuần, FastAPI (Pydantic v2) và React 18 + TypeScript + Vite |
| **Chứng minh hình thức (M6)** | `lean/ProjectCPM.lean` | Hình thức hóa & chứng minh Định lý T2 bằng Lean 4 core (`v4.36.0`) |
| **Báo cáo & Thực nghiệm đối chứng** | `docs/` · `experiments/` | Mô hình toán M1, chứng minh T1–T6, báo cáo `.docx` và script kiểm chứng |

> **Lưu ý khi truy cập:** Hệ thống được đóng gói bằng Docker multi-stage (FastAPI phục vụ đồng thời REST API và bản build tĩnh của React) trên Render. Nếu ứng dụng vừa ở trạng thái ngủ sau thời gian không hoạt động, lần truy cập đầu tiên có thể mất vài chục giây để khởi động lại.

---

## ✨ Tính năng & Điểm nổi bật

### 1. Lõi thuật toán Python thuần (`core/`)
- **CPM cổ điển & Cập nhật tiến độ thực tế:** Sắp xếp tô-pô, phát hiện chu trình, tính $ES, EF, LS, LF$, dự trữ toàn phần (`Total Float`), dự trữ tự do (`Free Float`), xác định đường găng và tính lại tiến độ khi cập nhật trạng thái thực tế.
- **Ràng buộc tổng quát (`FS / SS / FF / SF` & `Max-lag`):** Giải hệ ràng buộc thời gian tổng quát bằng thuật toán **Bellman-Ford**, tự động phát hiện và truy vết chu trình xung đột khi lịch biểu vô nghiệm.
- **PERT & Mô phỏng Monte Carlo:** Tính kỳ vọng, phương sai giải tích và mô phỏng Monte Carlo để đối chứng phân phối thời gian hoàn thành dự án.
- **Rút ngắn tiến độ (Crashing — Fulkerson):** Tìm phương án rút ngắn tiến độ với chi phí tối thiểu bằng thuật toán **Fulkerson**, trả về các mốc gãy (breakpoints) và đường cong đánh đổi Thời gian – Chi phí.
- **Lập lịch giới hạn tài nguyên (RCPSP):** Cài đặt **Serial / Parallel SGS + Forward–Backward Improvement (FBI)**, hỗ trợ `solve_stochastic_rcpsp`, kiểm chứng tính khả thi (`verify_rcpsp_feasibility`) và đọc dữ liệu chuẩn **PSPLIB (`.sm`)**.

### 2. Chứng minh hình thức bằng Lean 4 (`lean/`)
- Hình thức hóa và chứng minh **Định lý T2** (yêu cầu M6) với hai mệnh đề chính:
  - `exists_critical_path`: Tồn tại ít nhất một đường găng chặt từ công việc nguồn ($ES = 0$) đến công việc đích ($LF = T$).
  - `tight_critical_path_length_eq_T`: Mọi đường găng chặt từ nguồn tới đích đều có tổng thời lượng bằng đúng $T$.
- Sử dụng hoàn toàn **Lean 4 core** (`v4.36.0`), không phụ thuộc Mathlib, **không `sorry`**, **không axiom tự tạo**, được kiểm toán tự động trên GitHub Actions (`axiom-audit`).

### 3. Giao diện web tương tác (`frontend/`)
Xây dựng bằng **React 18 + TypeScript + Vite + Tailwind CSS**, kết nối trực tiếp với REST API qua 6 khu vực chức năng:
1. **Sơ đồ Gantt (`F2`):** Tô nổi đường găng, hiển thị vùng dự trữ (`slack`), lớp phủ tiến độ thực tế và tùy chỉnh thu phóng.
2. **Sơ đồ mạng AoN (`F2/F7`):** Tương tác kéo-thả đỉnh, pan/zoom, hiển thị quan hệ `FS/SS/FF/SF`, cạnh nét đứt `max-lag` và tô nổi chu trình lỗi khi có xung đột.
3. **Tiến độ thực tế (`F5`):** Cập nhật `%` hoàn thành của từng công việc và đồng bộ tính lại lịch biểu trực tiếp từ backend.
4. **Tài nguyên & RCPSP (`F6`):** Biểu đồ sử dụng tài nguyên theo ngày so với ngưỡng sức chứa $R_k$, cảnh báo ngày quá tải kèm bảng chạy giải thuật RCPSP và nạp file chuẩn PSPLIB (`.sm`).
5. **PERT & Rút ngắn (`F3/F4`):** Trực quan hóa phân phối mô phỏng Monte Carlo và đường cong chi phí rút ngắn tiến độ (Crashing).
6. **Nhập liệu & Kiểm lỗi R6 (`F1`):** Thêm/sửa/xóa công việc, ràng buộc, nhập JSON an toàn và kiểm tra lỗi đầu vào chặt chẽ trên cả client lẫn server.

---

## 📊 Kết quả thực nghiệm & Đối chứng nổi bật

Toàn bộ số liệu được chạy tái lập với `seed = 42` và lưu trữ trong thư mục `experiments/`:

| Hạng mục kiểm thử | Quy mô & Thiết lập | Kết quả thực nghiệm |
| --- | --- | --- |
| **CPM vs Tính tay & NetworkX** | Dự án mẫu 10 công việc ($T = 36.0$, đường găng `1 → 2 → 5 → 7 → 9 → 10`) | **Khớp 100%** (phân biệt chính xác công việc 4: `TF = 2`, `FF = 0`) |
| **Đối chứng 1.000 DAG ngẫu nhiên** | 1.000 đồ thị (27.037 công việc, 104.571 cạnh, `seed = 42`) | **1000 / 1000 khớp tuyệt đối** (sai số `0.00e+00`) · **`0.1717 s`** vs NetworkX `1.5393 s` (**nhanh hơn 9.0×**) |
| **Benchmark 20.000 công việc** | 20.000 đỉnh, 59.994 cạnh (`seed = 42`, mục tiêu `< 1.000 ms`) | `solve_cpm`: **135.47 ms** TB (max `193.01 ms`) · `update_progress` có cache: **86.10 ms** TB (max `115.96 ms`) — **PASS** |
| **Crashing Fulkerson vs HiGHS** | 25 bộ test (186 mốc kiểm tra breakpoint & nội suy) | **25 / 25 PASS**, sai số chi phí lớn nhất **`0.00e+00`** |

---

## 🔌 Danh sách REST API Endpoints

| Phương thức | Endpoint | Mô tả |
| :---: | --- | --- |
| `GET` | `/health` | Kiểm tra trạng thái hoạt động của dịch vụ |
| `GET` | `/api/sample-project` | Trả về dự án mẫu 10 công việc dùng cho demo |
| `POST` | `/api/validate` | Kiểm tra tính hợp lệ của dữ liệu dự án đầu vào |
| `POST` | `/api/cpm` | Giải bài toán CPM (ES/EF/LS/LF, floats, đường găng) |
| `POST` | `/api/cpm/progress` | Cập nhật tiến độ thực tế và tính lại lịch biểu |
| `POST` | `/api/constraints` | Giải ràng buộc tổng quát `FS/SS/FF/SF` + `Max-lag` (Bellman-Ford) |
| `POST` | `/api/pert` | Phân tích PERT giải tích và mô phỏng Monte Carlo |
| `POST` | `/api/crashing` | Tối ưu chi phí rút ngắn tiến độ bằng thuật toán Fulkerson |
| `POST` | `/api/rcpsp` | Giải bài toán lập lịch giới hạn tài nguyên (SGS + FBI) |
| `POST` | `/api/rcpsp/psplib` | Phân tích file chuẩn PSPLIB (`.sm`) và giải RCPSP |

---

## 📁 Cấu trúc thư mục

```text
projectcpm_toanroirac/
├── core/                  # Lõi thuật toán Python thuần (CPM, Bellman-Ford, PERT, Crashing, RCPSP, PSPLIB)
├── api/                   # REST API FastAPI (10 endpoints, Pydantic v2) & phục vụ frontend build
├── frontend/              # Giao diện web React 18 + TypeScript + Vite + Tailwind CSS
├── lean/                  # Hình thức hóa & chứng minh Định lý T2 bằng Lean 4 core (M6)
├── docs/                  # Quy ước (conventions.md), mô hình toán M1, chứng minh T1–T4 & báo cáo T5/PERT/T6 (.docx)
├── experiments/           # Script benchmark 20.000 việc & đối chứng NetworkX / HiGHS / Monte Carlo
├── data/                  # Tài liệu cấu trúc dữ liệu mẫu & nơi đặt file chuẩn PSPLIB (.sm)
├── tests/                 # Bộ kiểm thử tự động pytest (test_api.py, test_smoke.py)
├── Dockerfile             # Multi-stage build (Node 22 build frontend + Python 3.12 chạy FastAPI)
├── pyproject.toml         # Cấu hình dự án, phụ thuộc dev & mypy
└── .github/workflows/     # GitHub Actions CI (Lean 4 Verification + Python Core & API Check)
```

---

## 👥 Thành viên & Phân công nhiệm vụ

| STT | Thành viên & MSSV | Vai trò & Nhiệm vụ | Đóng góp |
| :---: | --- | --- | :---: |
| 1 | **Vương Đức Đạt** — `25112239` | **(Trưởng nhóm):** Chuẩn hóa mô hình toán (M1), chứng minh T1–T4, viết file **Lean 4 (M6)**, thiết kế REST API FastAPI, **cùng phối hợp phát triển & tích hợp Frontend** (kết nối API, hoàn thiện giao diện và triển khai web trên Render), quản lý CI/CD + Pull Request review. | 25% |
| 2 | **Bùi Phan Anh** — `25112006` | **(Thuật toán Đồ thị & Tối ưu dòng):** Cài đặt và chứng minh CPM tổng quát (`FS/SS/FF/SF` + `Max-lag` với Bellman-Ford – T5), PERT/Monte Carlo, thuật toán Crashing Fulkerson (T6) và đối chứng HiGHS/NetworkX. | 25% |
| 3 | **Bùi Thế Anh** — `25112010` | **(Thuật toán RCPSP & Thực nghiệm hiệu năng):** Cài đặt và chứng minh RCPSP (Serial/Parallel SGS + FBI – T7), triển khai Hướng mở rộng, chạy bộ chuẩn PSPLIB (J30, J120) so sánh với OR-Tools CP-SAT và chạy profiling/tối ưu hóa tốc độ (R8). | 25% |
| 4 | **Lê Duy Anh** — `25112004` | **(Frontend, Trực quan hóa & Kiểm thử toàn hệ thống):** **Cùng phối hợp xây dựng giao diện React** (Sơ đồ Gantt, sơ đồ mạng AoN tương tác, biểu đồ quá tải tài nguyên, các bảng phân tích & xử lý lỗi đầu vào R6), viết bộ Property-based testing (Hypothesis) và Mutation testing cùng nhóm. | 25% |

---

## 🚀 Hướng dẫn chạy cục bộ

### Cách 1: Chạy trọn bộ bằng Docker (giống môi trường triển khai Render)
```bash
docker build -t projectcpm .
docker run -p 10000:10000 projectcpm
```
Truy cập ứng dụng tại `http://localhost:10000` và Swagger UI tại `http://localhost:10000/docs`.

### Cách 2: Chạy riêng Backend & Frontend (môi trường phát triển)

**1. Cài đặt môi trường Python, kiểm tra kiểu & chạy kiểm thử:**
```bash
python -m pip install -r api/requirements.txt pytest pytest-cov httpx mypy
mypy core api --ignore-missing-imports
python -m pytest -v
```

**2. Chạy REST API FastAPI:**
```bash
uvicorn api.main:app --reload
```
Mở trình duyệt tại `http://127.0.0.1:8000/docs` để xem tài liệu Swagger và thử trực tiếp các endpoint.

**3. Chạy giao diện Frontend (React + Vite):**
```bash
cd frontend
npm install
npm run typecheck
npm run dev
```
Mở trình duyệt tại `http://localhost:5173`.

### 4. Kiểm chứng chứng minh Lean 4 (M6)
```bash
cd lean
lake build
```

---

## 🔄 Quy trình Git & CI/CD

- **Không đẩy trực tiếp lên nhánh `main`.**
- Tạo nhánh mới cho mỗi thay đổi và mở **Pull Request** theo mẫu `.github/pull_request_template.md`.
- Đảm bảo cả hai check CI trên GitHub Actions đều **xanh** trước khi merge:
  1. `Lean 4 Proof Verification (M6)` — biên dịch và kiểm toán axiom chứng minh Lean 4.
  2. `Python Core & API Check` — chạy `mypy`, kiểm tra nạp route FastAPI và chạy `pytest`.
- Cần có ít nhất **1 thành viên duyệt (Approve)** trước khi merge vào nhánh `main`.
