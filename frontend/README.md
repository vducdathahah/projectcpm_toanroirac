# ProjectCPM Frontend (Đề tài 26)

Giao diện web **React 18 + TypeScript + Vite + Tailwind CSS** kết nối trực tiếp với dịch vụ **REST API FastAPI** (`api/`) qua proxy Vite (`/api` → `http://127.0.0.1:8000` khi chạy dev) và được FastAPI phục vụ trực tiếp ở môi trường production (Docker / Render).

## Cách chạy

```bash
npm install
npm run typecheck   # Kiểm tra kiểu tĩnh TypeScript (R9)
npm run dev         # Chạy môi trường phát triển tại http://localhost:5173
npm run build       # Kiểm tra kiểu + đóng gói sản xuất vào dist/
```

## Các khu vực chức năng đã tích hợp API

- **Sơ đồ Gantt (`src/components/GanttChart.tsx`)**: Tô đỏ đường găng, hiển thị vùng dự trữ (`TF/FF`), tiến độ thực tế (`F5`), chuyển đổi giữa lịch sớm nhất (CPM), lịch khả thi (RCPSP) và lịch thực tế.
- **Sơ đồ mạng tương tác AoN (`src/components/NetworkDiagram.tsx`)**: Kéo-thả đỉnh, pan/zoom, bố cục phân tầng tự động cho công việc mới thêm / nhập JSON, hiển thị `FS/SS/FF/SF` + cạnh nét đứt `max-lag` (`F7`), và tô nổi chu trình lỗi do backend trả về (`F1` / `F7`).
- **Tiến độ thực tế (`src/components/ProgressPanel.tsx`)**: Cập nhật `%`, ngày bắt đầu thực tế, thời lượng thực tế/còn lại và tính lại đường găng qua `POST /api/cpm/progress`.
- **Tài nguyên, RCPSP & SRCPSP (`src/components/ResourceChart.tsx`, `src/components/RcpspPanels.tsx`)**: Biểu đồ sử dụng & cảnh báo quá tải theo ngày, bộ giải SSGS/PSGS + FBI (`POST /api/rcpsp`), nạp file chuẩn PSPLIB `.sm` (`POST /api/rcpsp/psplib`) và **hướng mở rộng SRCPSP** (`POST /api/rcpsp/stochastic`).
- **PERT & Rút ngắn tiến độ (`src/components/AnalyticsPanels.tsx`)**: Phân tích giải tích vs Monte Carlo (`POST /api/pert`) và đường cong lồi chi phí rút ngắn Fulkerson (`POST /api/crashing`).
- **Nhập liệu & kiểm tra lỗi R6 (`src/components/TaskInputPanel.tsx`, `src/validation/inputValidator.ts`)**: Kiểm tra đầu vào cả phía client lẫn server, đọc JSON an toàn không sập ứng dụng.
