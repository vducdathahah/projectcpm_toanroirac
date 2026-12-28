# ProjectCPM — Hệ thống Quản lý & Tối ưu Tiến độ Dự án (Đề tài 26)

[![Sản phẩm Web](https://img.shields.io/badge/Sản%20phẩm%20Web-Render-46E3B7?style=for-the-badge&logo=render&logoColor=white)](https://projectcpm-toanroirac.onrender.com/)
[![API Docs](https://img.shields.io/badge/Swagger%20UI-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://projectcpm-toanroirac.onrender.com/docs)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React%2018-TypeScript%20%2B%20Vite-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![Lean 4](https://img.shields.io/badge/Lean%204-v4.36.0%20Verified-7B61FF?style=for-the-badge)](https://lean-lang.org/)

**ProjectCPM** là hệ thống quản lý và tối ưu hóa tiến độ dự án toàn diện cho bài toán **CPM / PERT / Crashing / RCPSP / SRCPSP** (Đề tài 26, học phần Toán rời rạc — Trường Đại học Việt Nhật, ĐHQGHN). Dự án kết hợp lõi thuật toán tự cài đặt bằng Python thuần (`core/`), hình thức hóa và chứng minh chặt chẽ bằng **Lean 4** (`lean/`), dịch vụ **REST API FastAPI** (`api/`, **11 endpoint**), giao diện web tương tác **React + TypeScript** (`frontend/`), cùng quy trình kiểm thử thuộc tính, kiểm thử đột biến và tích hợp liên tục **GitHub Actions CI**.

---

## 🌐 Sản phẩm

- **Trang web sản phẩm (Live Demo):** [https://projectcpm-toanroirac.onrender.com/](https://projectcpm-toanroirac.onrender.com/)

| Hạng mục sản phẩm | Liên kết / Đường dẫn | Mô tả |
| --- | --- | --- |
| **Ứng dụng Web (Live Demo)** | [https://projectcpm-toanroirac.onrender.com/](https://projectcpm-toanroirac.onrender.com/) | Giao diện tương tác cho toàn bộ chức năng F1–F7 và hướng mở rộng SRCPSP |
| **Tài liệu API (Swagger UI)** | [https://projectcpm-toanroirac.onrender.com/docs](https://projectcpm-toanroirac.onrender.com/docs) | Chạy thử trực tiếp 11 endpoint REST API FastAPI |
| **Kiểm tra trạng thái dịch vụ** | [https://projectcpm-toanroirac.onrender.com/health](https://projectcpm-toanroirac.onrender.com/health) | Endpoint kiểm tra tình trạng hoạt động của backend |
| **Báo cáo tổng hợp (PDF)** | *(Nộp riêng kèm hồ sơ, không lưu trên Git)* | Báo cáo khoa học 28 trang theo Phụ lục A |
| **Chứng minh hình thức (M6)** | `lean/ProjectCPM.lean` | Hình thức hóa & chứng minh Định lý T2 bằng Lean 4 core (`v4.36.0`) |
| **Chứng minh lý thuyết (T1–T7)** | `docs/m1_theory_t1_t2.md` · `t3_t4_proofs.md` · `t7_rcpsp_proofs.md` · `Phan_*.docx` | Mô hình M1 và chứng minh đầy đủ T1–T7 |
| **Thực nghiệm & tái lập (N1–N3, R3, R8)** | `experiments/` · `data/README.md` | Bộ script và số liệu đối chứng PSPLIB J30/J120, NetworkX, HiGHS, Mutation, Profiling |

> **Lưu ý khi truy cập:** Hệ thống được đóng gói bằng Docker multi-stage (FastAPI phục vụ đồng thời REST API và bản build tĩnh của React) trên Render. Nếu ứng dụng vừa ở trạng thái ngủ sau thời gian không hoạt động, lần truy cập đầu tiên có thể mất vài chục giây để khởi động lại.

---

## ✨ Tính năng & Điểm nổi bật

### 1. Lõi thuật toán Python thuần (`core/`)
- **CPM cổ điển & Cập nhật tiến độ thực tế (T1–T3, F2, F5):** Sắp xếp tô-pô Kahn $O(|J|+|A|)$, phát hiện chu trình bằng DFS 3 màu, tính $ES, EF, LS, LF$, dự trữ toàn phần (`Total Float`), dự trữ tự do (`Free Float`), liệt kê đường găng và tính lại tiến độ có cache thứ tự tô-pô (`topo_order_cache`).
- **Ràng buộc tổng quát `FS/SS/FF/SF` + `Max-lag` (T5, F7):** Quy về hệ bất đẳng thức hiệu thế và giải bằng **Bellman-Ford**, tự động phát hiện và trích xuất chu trình dương khi vô nghiệm; đảm bảo bất biến $0 \le FF \le TF$.
- **PERT & Mô phỏng Monte Carlo (T4, F3):** Tính kỳ vọng, phương sai giải tích và mô phỏng Monte Carlo (`beta_pert` / `triangular`, `seed = 42`), minh họa bất đẳng thức Jensen ($\mathbb{E}[\max] \ge \max\mathbb{E}$) và chỉ số găng (*Criticality Index*).
- **Rút ngắn tiến độ (Crashing — Fulkerson 1961, T6, F4):** Giải bài toán đối ngẫu luồng chi phí nhỏ nhất (Edmonds–Karp trên danh sách cung kề đã tối ưu $O(|E|)$ mỗi BFS), trả về đường cong Pareto lồi từng khúc và nội suy hạn mục tiêu; xử lý nhất quán cạnh song song theo độ trễ lớn nhất.
- **RCPSP & Hướng mở rộng SRCPSP (T7, F6):** Cài đặt **SSGS** (tối ưu bằng min-heap + quét ngược điểm quá tải), **PSGS**, **FBI** (Valls, Ballestín & Quintanilla, 2005), **RBRS multipass** đúng ngân sách 5.000 lịch (`solve_rcpsp_multipass`), kiểm chứng tính khả thi (`verify_rcpsp_feasibility`), parser chuẩn **PSPLIB (`.sm`)** và mô phỏng **RCPSP ngẫu nhiên (`solve_stochastic_rcpsp`)**.

### 2. Chứng minh hình thức bằng Lean 4 (`lean/`)
- Hình thức hóa và chứng minh **Định lý T2** (yêu cầu M6) với hai mệnh đề chính:
  - `exists_critical_path`: Tồn tại ít nhất một đường găng chặt từ công việc nguồn ($ES = 0$) đến công việc đích ($LF = T$).
  - `tight_critical_path_length_eq_T`: Mọi đường găng chặt từ nguồn tới đích đều có tổng thời lượng bằng đúng $T$.
- Sử dụng hoàn toàn **Lean 4 core** (`v4.36.0`), không phụ thuộc Mathlib, **không `sorry`**, **không axiom tự tạo**, được kiểm toán tự động trên GitHub Actions (`axiom-audit`).

### 3. Giao diện web tương tác (`frontend/`)
Xây dựng bằng **React 18 + TypeScript + Vite + Tailwind CSS**, kết nối trực tiếp với REST API qua 6 khu vực chức năng:
1. **Sơ đồ Gantt (`F2`):** Tô nổi đường găng, hiển thị vùng dự trữ (`TF/FF`), lớp phủ tiến độ thực tế và tùy chỉnh thu phóng.
2. **Sơ đồ mạng AoN (`F2/F7`):** Kéo-thả đỉnh, bố cục phân tầng tự động cho công việc mới/nhập JSON, pan/zoom, hiển thị `FS/SS/FF/SF`, cạnh nét đứt `max-lag` và tô nổi chu trình lỗi thật từ Bellman-Ford (`T2 → T7 max 5`).
3. **Tiến độ thực tế (`F5`):** Cập nhật `%`, ngày bắt đầu thực tế, thời lượng thực tế/còn lại và đồng bộ tính lại lịch từ backend.
4. **Tài nguyên, RCPSP & SRCPSP (`F6`):** Biểu đồ sử dụng tài nguyên so với sức chứa $R_k$, cảnh báo quá tải, bộ giải SSGS/PSGS + FBI, nạp file chuẩn PSPLIB (`.sm`) và **bảng mô phỏng hướng mở rộng SRCPSP**.
5. **PERT & Rút ngắn (`F3/F4`):** Trực quan hóa phân phối mô phỏng Monte Carlo, chỉ số găng và đường cong chi phí rút ngắn tiến độ (Crashing).
6. **Nhập liệu & Kiểm lỗi R6 (`F1`):** Thêm/sửa/xóa công việc, ràng buộc, nhập JSON an toàn và kiểm tra lỗi đầu vào chặt chẽ trên cả client lẫn server (kể cả `NaN`/`Inf` và giá trị biên $d = 0$).

---

## 📊 Kết quả Kiểm thử & Thực nghiệm Nổi bật

Toàn bộ số liệu được tạo từ mã nguồn đã nộp với `seed = 42` và lưu trữ trong `experiments/`:

| Hạng mục | Quy mô & Thiết lập | Kết quả thực nghiệm |
| --- | --- | --- |
| **N1 — PSPLIB J30 (chính thức)** | **480 / 480** thực thể, ≤ 5.000 lịch (`RBRS+SGS+FBI`) | Sai lệch TB so với `OPT`: **`0.26%`** (trung vị `0.00%`, **426/480 đạt đúng OPT**); CP-SAT cùng thời gian: `0.06%` |
| **N1 — PSPLIB J120 (chính thức)** | **60 / 60** nhóm tham số phân tầng, ≤ 5.000 lịch | Sai lệch TB so với `LB_CPM`: **`35.76%`** (**thắng OR-Tools CP-SAT `36.90%`**, 22 thắng / 24 hòa / 14 thua); lệch `j120hrs.sm`: **`5.50%`** |
| **N2 — CPM vs Tính tay & NetworkX** | Dự án mẫu N2 10 việc ($T = 36.0$) + 1.000 DAG (`27.037` việc) | **10/10** & **1.000/1.000 khớp tuyệt đối** (sai số `0.00e+00`) · **`0.1717 s`** vs NetworkX `1.5393 s` (**9.0× nhanh hơn**) |
| **N3 — Benchmark 20.000 việc & Crashing** | `20.000` đỉnh / `59.994` cạnh; `25` bộ test Crashing vs HiGHS | Linux CI: `solve_cpm` `135.47 ms`, `update_progress` cached `86.10 ms`; Windows (R8, 15 lần): trung vị `439.30 ms` / `313.31 ms` (**2.40×** so với chưa cache `750.92 ms`). Crashing: **25/25 PASS**, sai số **`0.00e+00`** |
| **R3 — Kiểm thử & Mutation Testing** | 52 unit/property/API tests (Hypothesis), AST Mutation (`65` mutant) | Branch coverage **`89.85%`** (`validators.py` **100%**); Mutation score tăng từ `41.18%` lên **`80.00%`** (`constraints.py` `75.00%`, `validators.py` `88.00%`) |
| **R8 — Profiling `serial_sgs`** | 120 việc × 50 lịch (`cProfile` trước/sau min-heap + quét ngược) | Số lời gọi hàm giảm **90%** (`182.402 → 18.502`), thời gian `cProfile` giảm **`0.274 s → 0.111 s`** (**2.47×**) |
| **Hướng mở rộng — SRCPSP** | 30 cấu hình (`j301_1`, `j305_1`, `j3010_1` + 2 tổng hợp, 300 kịch bản) | `RB_det_FBI` thắng **14/30**, `List_LFT` thắng **14/30**, `List_FBI` thắng **2/30** |

> *Ghi chú tránh nhầm lẫn:* Dự án mẫu dùng cho kiểm thử tay **N2-A** (`experiments/exp_n2_cpm_check.py`) có $T = 36.0$ (đường găng `1 → 2 → 5 → 7 → 9 → 10`); dự án mẫu dùng cho **Web Demo / REST API** (`GET /api/sample-project`) có $T = 30.0$ (đường găng `1 → 2 → 4 → 7 → 8 → 10`).

---

## 🔌 Danh sách REST API Endpoints (11 endpoint)

| Phương thức | Endpoint | Mô tả |
| :---: | --- | --- |
| `GET` | `/health` | Kiểm tra trạng thái hoạt động của dịch vụ |
| `GET` | `/api/sample-project` | Trả về dự án mẫu 10 công việc dùng cho demo ($T = 30.0$) |
| `POST` | `/api/validate` | Kiểm tra tính hợp lệ của dữ liệu dự án đầu vào |
| `POST` | `/api/cpm` | Giải bài toán CPM (ES/EF/LS/LF, floats, đường găng) |
| `POST` | `/api/cpm/progress` | Cập nhật tiến độ thực tế và tính lại lịch biểu |
| `POST` | `/api/constraints` | Giải ràng buộc tổng quát `FS/SS/FF/SF` + `Max-lag` (Bellman-Ford) |
| `POST` | `/api/pert` | Phân tích PERT giải tích và mô phỏng Monte Carlo |
| `POST` | `/api/crashing` | Tối ưu chi phí rút ngắn tiến độ bằng thuật toán Fulkerson |
| `POST` | `/api/rcpsp` | Giải bài toán lập lịch giới hạn tài nguyên (SGS + FBI) |
| `POST` | `/api/rcpsp/psplib` | Phân tích file chuẩn PSPLIB (`.sm`) và giải RCPSP |
| `POST` | `/api/rcpsp/stochastic` | *(Hướng mở rộng)* Đánh giá 3 chính sách SRCPSP bằng Monte Carlo |

---

## 📁 Cấu trúc thư mục

```text
projectcpm_toanroirac/
├── core/                  # Lõi thuật toán Python thuần (CPM, Bellman-Ford, PERT, Crashing, RCPSP, SRCPSP, PSPLIB)
├── api/                   # REST API FastAPI (11 endpoints, Pydantic v2) & phục vụ frontend build
├── frontend/              # Giao diện web React 18 + TypeScript + Vite + Tailwind CSS
├── lean/                  # Hình thức hóa & chứng minh Định lý T2 bằng Lean 4 core (M6)
├── docs/                  # Mô hình M1, chứng minh T1–T7 & tài liệu chuyên đề `.docx`
├── experiments/           # Script tái lập N1–N3, R3, R8, SRCPSP, run_all.py, generate_charts.py & kết quả
├── data/                  # Tài liệu nguồn dữ liệu, giấy phép & ngày truy cập (R5)
├── tests/                 # Bộ kiểm thử tự động (test_api.py, test_properties.py, test_rcpsp.py, test_smoke.py)
├── Dockerfile             # Multi-stage build (Node 22 build frontend + Python 3.12 chạy FastAPI)
├── pyproject.toml         # Cấu hình dự án, phụ thuộc dev & mypy
├── requirements-experiments.txt # Phụ thuộc phục vụ tái lập thực nghiệm & xuất báo cáo
└── .github/workflows/     # GitHub Actions CI (Lean 4, Python/mypy/coverage, Frontend, Mutation workflow_dispatch)
```

---

## 👥 Thành viên & Phân công nhiệm vụ

| STT | Thành viên & MSSV | Vai trò & Nhiệm vụ | Đóng góp |
| :---: | --- | --- | :---: |
| 1 | **Vương Đức Đạt** — `25112239` | **(Trưởng nhóm):** Chuẩn hóa mô hình toán (M1), chứng minh T1–T4, viết file **Lean 4 (M6)**, thiết kế REST API FastAPI, **cùng phối hợp phát triển & tích hợp Frontend** (kết nối API, hoàn thiện giao diện và triển khai web trên Render), quản lý CI/CD + Pull Request review. | 25% |
| 2 | **Bùi Phan Anh** — `25112006` | **(Thuật toán Đồ thị & Tối ưu dòng):** Cài đặt và chứng minh CPM tổng quát (`FS/SS/FF/SF` + `Max-lag` với Bellman-Ford – T5), PERT/Monte Carlo, thuật toán Crashing Fulkerson (T6) và đối chứng HiGHS/NetworkX. | 25% |
| 3 | **Bùi Thế Anh** — `25112010` | **(Thuật toán RCPSP & Thực nghiệm hiệu năng):** Cài đặt và chứng minh RCPSP (Serial/Parallel SGS + FBI – T7), triển khai Hướng mở rộng SRCPSP, chạy bộ chuẩn PSPLIB (J30, J120) so sánh với OR-Tools CP-SAT và chạy profiling/tối ưu hóa tốc độ (R8). | 25% |
| 4 | **Lê Duy Anh** — `25112004` | **(Frontend, Trực quan hóa & Kiểm thử toàn hệ thống):** **Cùng phối hợp xây dựng giao diện React** (Sơ đồ Gantt, sơ đồ mạng AoN tương tác, biểu đồ quá tải tài nguyên, các bảng phân tích & xử lý lỗi đầu vào R6), viết bộ Property-based testing (Hypothesis) và Mutation testing cùng nhóm. | 25% |

---

## 🚀 Hướng dẫn chạy cục bộ & tái lập thực nghiệm

### Cách 1: Chạy trọn bộ bằng Docker (giống môi trường triển khai Render)
```bash
docker build -t projectcpm .
docker run -p 10000:10000 projectcpm
```
Truy cập ứng dụng tại `http://localhost:10000` và Swagger UI tại `http://localhost:10000/docs`.

### Cách 2: Chạy riêng Backend & Frontend (môi trường phát triển)
```bash
# Backend + kiểm tra kiểu tĩnh + kiểm thử độ phủ nhánh (>=85%)
python -m pip install -r api/requirements.txt pytest pytest-cov hypothesis httpx mypy
mypy core api --ignore-missing-imports
python -m pytest --cov=core --cov-branch --cov-report=term-missing --cov-fail-under=85 -v
uvicorn api.main:app --reload

# Frontend (terminal khác)
cd frontend
npm ci
npm run typecheck
npm run dev
```

### Cách 3: Tái lập toàn bộ thực nghiệm (R4)
```bash
python -m pip install -r requirements-experiments.txt
# Chạy N2, N3, R8, SRCPSP, R3 mutation
python experiments/run_all.py
# Chạy kèm N1 trên bộ chuẩn PSPLIB chính thức (xem hướng dẫn tải tại data/README.md)
python experiments/run_all.py --psplib-dir data/psplib --j30-per-group 0 --j120-per-group 1
# Sinh lại biểu đồ (khi cần dùng cho báo cáo cục bộ)
python experiments/generate_charts.py
```

### Cách 4: Kiểm chứng chứng minh Lean 4 (M6)
```bash
cd lean
lake build
```

---

## 🔄 Quy trình Git & CI/CD

- **Không đẩy trực tiếp lên nhánh `main`** trong quy trình nhóm — tạo nhánh mới, mở **Pull Request** theo mẫu `.github/pull_request_template.md`.
- Đảm bảo cả **3 job CI** trên GitHub Actions đều **xanh** trước khi merge:
  1. `Lean 4 Proof Verification (M6)` — biên dịch và kiểm toán axiom chứng minh Lean 4.
  2. `Python Core & API Check` — chạy `mypy`, kiểm tra nạp route FastAPI và `pytest` kèm cổng độ phủ nhánh `>= 85%`.
  3. `Frontend Typecheck & Build` — chạy `tsc --noEmit` và `vite build`.
- Cần có ít nhất **1 thành viên duyệt (Approve)** trước khi merge vào nhánh `main`.
- Workflow kiểm thử đột biến `mutmut` trên Linux CI có thể kích hoạt thủ công qua tab Actions (`Mutation Testing (R3)`).
