# Dữ liệu thực nghiệm ProjectCPM (Yêu cầu R5)

Tài liệu ghi rõ nguồn gốc, giấy phép, ngày truy cập và cách tái lập toàn bộ dữ liệu dùng trong đề tài.

## 1. Bộ chuẩn PSPLIB (J30 và J120 — tiêu chí N1)
- **Nguồn chính thức:** Project Scheduling Problem Library (PSPLIB), Chair of Operations Management, Technical University of Munich (TUM): https://www.om-db.wi.tum.de/psplib/getdata.php?mode=sm
- **Trích dẫn khoa học:** Kolisch, R., & Sprecher, A. (1997). *PSPLIB — A project scheduling problem library*. European Journal of Operational Research, 96(1), 205–216.
- **Đường dẫn tải trực tiếp:**
  - `j30` (480 thực thể single-mode, 30 việc thật): `https://www.om-db.wi.tum.de/psplib/download_dataset.php?set=j30&mode=sm&format=zip`
  - `j30opt.sm` (nghiệm tối ưu đã biết của J30): `https://www.om-db.wi.tum.de/psplib/download_solution.php?set=j30&mode=sm&type=opt`
  - `j120` (600 thực thể single-mode, 120 việc thật): `https://www.om-db.wi.tum.de/psplib/download_dataset.php?set=j120&mode=sm&format=zip`
  - `j120lb.sm` (cận dưới tốt nhất đã biết của J120): `https://www.om-db.wi.tum.de/psplib/download_solution.php?set=j120&mode=sm&type=lb`
  - `j120hrs.sm` (nghiệm heuristic tốt nhất đã biết của J120): `https://www.om-db.wi.tum.de/psplib/download_solution.php?set=j120&mode=sm&type=hrs`
- **Giấy phép / Điều kiện sử dụng:** Dữ liệu chuẩn học thuật công khai dùng cho nghiên cứu và giảng dạy phi thương mại (theo thông báo tại `geninfo.php` / `library.php` của PSPLIB — trích dẫn Kolisch & Sprecher 1997 khi công bố kết quả).
- **Ngày truy cập:** `2026-12-28`.
- **Ghi chú lưu trữ:** Không đẩy trực tiếp hàng nghìn file `.sm` vào Git để giữ kho mã gọn nhẹ. Để chạy lại thực nghiệm N1, giải nén vào `data/psplib/j30`, `data/psplib/j120`, và đặt `j30opt.sm`, `j120lb.sm`, `j120hrs.sm` vào `data/psplib/`, sau đó chạy `python experiments/exp_n1_psplib.py --psplib-dir data/psplib`.

## 2. Dữ liệu tổng hợp (không chứa dữ liệu cá nhân / nhạy cảm)
- **Dự án mẫu API / Web demo (10 công việc):** Định nghĩa tại `api/main.py` (`GET /api/sample-project`), $T = 30.0$, đường găng `1 -> 2 -> 4 -> 7 -> 8 -> 10`.
- **Dự án mẫu tính tay N2 (10 công việc):** Định nghĩa tại `experiments/exp_n2_cpm_check.py`, $T = 36.0$, đường găng `1 -> 2 -> 5 -> 7 -> 9 -> 10` (chú ý công việc 4 có `TF = 2, FF = 0` để minh họa phân biệt hai loại dự trữ).
- **Dữ liệu ngẫu nhiên có tái lập:** Toàn bộ DAG ngẫu nhiên (`core/io_psplib.py::generate_random_dag_project`), bài toán RCPSP tổng hợp (`generate_synthetic_rcpsp`), kiểm thử 20.000 công việc (N3) và 25 ca thử Crashing đều cố định **`seed = 42`**.
- **Ví dụ `.sm` nhỏ nhúng trên frontend (`frontend/src/data/samplePsplib.ts`):** Tự soạn (8 công việc, 2 tài nguyên), không trích từ PSPLIB chính thức.
- **Bảo mật dữ liệu (R5):** Dự án không thu thập hay công bố bất kỳ dữ liệu cá nhân hoặc nhạy cảm nào.
