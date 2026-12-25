# Dữ liệu thực nghiệm ProjectCPM

- Dự án mẫu 10 công việc dùng chung cho API/Demo được định nghĩa tại `api/main.py` (`GET /api/sample-project`).
- Các bộ dữ liệu ngẫu nhiên (DAG / synthetic RCPSP) được sinh bằng hàm trong `core/io_psplib.py` với `seed=42` cố định.
- Có thể đặt thêm file chuẩn PSPLIB (`.sm`) tại thư mục này để kiểm thử `/api/rcpsp/psplib`.