# Quy ước chung nhóm ProjectCPM (Đề tài 26)

1. **Đánh số công việc:** `0` = Bắt đầu (ảo, $d_0 = 0$); `1..n` = công việc thật; `n+1` = Kết thúc (ảo, $d_{n+1} = 0$). (API cho phép gửi công việc thật `1..n`; hệ thống tự chèn nút ảo khi quy đổi sang RCPSP hoặc mạng Fulkerson AoA.)
2. **Ký hiệu chuẩn:** $d_j, ES_j, EF_j, LS_j, LF_j, \mathrm{slack}_j (TF_j), FF_j, T, a_j, m_j, b_j, \underline{d}_j, c_j, r_{jk}, R_k$.
3. **Lõi thuật toán (R1):** Tự cài đặt 100% T1–T7 trong `core/`. `NetworkX`, `HiGHS (SciPy)` và `OR-Tools CP-SAT` chỉ dùng làm lời giải đối chứng kiểm thử và benchmark.
4. **Kiểm chứng hình thức Lean 4 (M6):** Hình thức hóa và chứng minh Định lý T2 trong `lean/ProjectCPM.lean` (không `sorry`, không axiom tự tạo).
5. **Quy trình Git & CI (R9):** Không push thẳng lên nhánh `main` trong quy trình làm việc nhóm; tạo nhánh mới, mở Pull Request, đảm bảo xanh cả 3 job CI (`lean-verify`, `python-check`, `frontend-check`) và có ít nhất 1 thành viên khác duyệt.
6. **Dữ liệu ngẫu nhiên & tái lập (R4, R5):** Mọi script sinh dữ liệu và thực nghiệm đều cố định `seed = 42`. Ghi rõ nguồn, giấy phép và ngày truy cập dữ liệu tại `data/README.md`.
7. **Tài liệu lý thuyết & chứng minh:**
   - Mô hình M1 & chứng minh T1–T2 (đối chiếu 1–1 với Lean 4): `docs/m1_theory_t1_t2.md`
   - Chứng minh T3 (NP-khó LSP vs DAG tuyến tính), độ nhạy TF/FF & T4 (PERT / Jensen): `docs/t3_t4_proofs.md`
   - Chứng minh T5, PERT thực nghiệm & T6: `docs/Phan_1_CPM_Bellman_Ford_T5.docx`, `docs/Phan_2_PERT_Monte_Carlo.docx`, `docs/Phan_3_Crashing_Fulkerson_T6.docx`
   - Chứng minh T7 (RCPSP NP-khó, SSGS/active, phản ví dụ Kolisch 1996, FBI): `docs/t7_rcpsp_proofs.md`
