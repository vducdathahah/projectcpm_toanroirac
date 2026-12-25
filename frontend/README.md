# ProjectCPM Frontend (Đề tài 26 — Phần việc độc lập Thành viên 4)

Mã nguồn giao diện **React + TypeScript + Vite + Tailwind CSS** do Thành viên 4 (Lê Duy Anh) phụ trách, được xây dựng **hoàn toàn độc lập** với dữ liệu mẫu tĩnh (*mock fixtures*), chưa gọi API FastAPI và **không cài đặt thay các thuật toán lõi** của các thành viên khác.

## Vị trí trong kho mã nguồn & cách chạy

Đặt thư mục `frontend/` ngang hàng với `api/`, `core/`, `data/`, `docs/`, `tests/` trong repo `projectcpm_toanroirac/`.

```bash
npm install
npm run typecheck   # Kiểm tra kiểu tĩnh TypeScript (R9)
npm run dev         # Chạy môi trường phát triển tại http://localhost:5173
npm run build       # Kiểm tra kiểu + đóng gói sản xuất
```

## Phạm vi đã hoàn thành độc lập

- **Kiểu dữ liệu hợp đồng (`src/types/project.ts`)**: Định nghĩa cấu trúc công việc, quan hệ `FS/SS/FF/SF` có độ trễ, ràng buộc độ trễ tối đa (`F7`), thông tin `PERT` (`F3`), rút ngắn tiến độ (`F4`), tiến độ thực tế (`F5`), tài nguyên (`F6`) và định dạng lỗi đầu vào (`R6`).
- **Kiểm tra hợp lệ & xử lý lỗi đầu vào R6 (`src/validation/inputValidator.ts`)**: Bắt lỗi định dạng JSON an toàn (không sập ứng dụng), trùng mã công việc, thời lượng âm/NaN/không hợp lệ, quan hệ tự lặp (`A -> A`), sai kiểu quan hệ, `a <= m <= b`, `d_min <= d_max`, chi phí rút ngắn âm, `maxLag < minLag`, `% tiến độ` ngoài `[0, 100]`, tài nguyên âm.
- **Sơ đồ Gantt (`src/components/GanttChart.tsx`)**: Tô đỏ đường găng, hiển thị vùng dự trữ (`slack`), lớp phủ tiến độ thực tế (`F5`), chuyển đổi giữa *Lịch sớm nhất* ($T = 25$) và *Lịch khả thi mẫu* ($T = 29$), tùy chỉnh thu phóng và tooltip chi tiết.
- **Sơ đồ mạng tương tác AoN (`src/components/NetworkDiagram.tsx`)**: Hỗ trợ kéo-thả đỉnh, phóng to/thu nhỏ, kéo vùng nhìn (pan/zoom), tô đỏ đường găng, hiển thị nhãn kiểu quan hệ & cạnh nét đứt `max-lag` (`F7`), tô nổi chu trình lỗi khi chọn kịch bản mẫu lỗi (`F1` / `F7`), bảng chi tiết khi nhấp đỉnh.
- **Biểu đồ quá tải tài nguyên (`src/components/ResourceChart.tsx`)**: Biểu đồ cột theo ngày kèm đường ngưỡng sức chứa $R_k$, tô đỏ & liệt kê chính xác ngày quá tải, so sánh lịch sớm nhất (quá tải) và lịch khả thi mẫu (không quá tải), xem chi tiết công việc tiêu thụ tài nguyên từng ngày.
- **Biểu mẫu nhập liệu & kiểm thử R6 (`src/components/TaskInputPanel.tsx`)**: Thêm/sửa/xóa công việc cục bộ, thêm quan hệ `FS/SS/FF/SF` & ràng buộc `max-lag`, nhập JSON an toàn, kèm nút nạp thử dữ liệu lỗi để trình diễn khả năng chống lỗi `R6`.
- **Màn hình trực quan hóa F3/F4/F5 (`src/components/AnalyticsPanels.tsx`)**: Trực quan hóa dữ liệu mẫu tĩnh cho PERT (đối chiếu xấp xỉ đường găng vs. phân phối Monte Carlo minh họa $\mathbb{E}[\max] \ge \max\mathbb{E}$), và đường cong lồi chi phí rút ngắn tiến độ (Crashing). Bảng cập nhật `%` tiến độ thực tế (F5) có kiểm tra hợp lệ `R6` nằm trong `TaskInputPanel.tsx` và đồng bộ hiển thị lên Gantt.

## Những phần CHƯA thực hiện (phụ thuộc thành viên khác)

- **Kết nối REST API FastAPI**: Chờ thiết kế endpoint & schema từ Thành viên 1 (Vương Đức Đạt).
- **Tính toán lại CPM/Bellman-Ford (T1, T5), PERT/Monte Carlo (F3), Crashing Fulkerson (T6)**: Chờ lõi thuật toán Python từ Thành viên 2 (Bùi Phan Anh).
- **Lập lịch RCPSP thực tế (Serial/Parallel SGS, FBI — T7) & dữ liệu PSPLIB**: Chờ lõi thuật toán từ Thành viên 3.
- **Bộ kiểm thử thuộc tính (Hypothesis) & Mutation testing trên mã lõi Python**: Chờ các mô-đun lõi hoàn chỉnh và phát biểu bất biến M2 đã chốt từ Thành viên 1, 2, 3.
- **File Lean 4 (M6) và CI/CD GitHub Actions (R9)**: Thuộc nhiệm vụ Thành viên 1.
