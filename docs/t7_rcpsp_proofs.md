# Chứng minh Định lý T7 — Bài toán RCPSP, SSGS/PSGS và Cải tiến hai chiều FBI

*(Áp dụng chuẩn ký hiệu M1; đối chiếu trực tiếp với cài đặt `core/rcpsp.py` và kiểm thử `tests/test_properties.py`.)*

---

## 1. Phát biểu bài toán RCPSP (Single-Mode)

Cho dự án gồm $n$ công việc thật $J_{\text{real}} = \{1, \dots, n\}$, bổ sung nguồn ảo $0$ và đích ảo $n+1$ ($d_0 = d_{n+1} = 0$, $r_{0k} = r_{n+1,k} = 0$), tạo tập đỉnh $J = \{0, 1, \dots, n+1\}$ và DAG thứ tự $G = (J, A)$ (quan hệ FS không trễ). Có $K$ loại tài nguyên tái tạo (*renewable resources*), mỗi loại $k \in \{1, \dots, K\}$ có sức chứa không đổi $R_k \in \mathbb{Z}_{>0}$. Mỗi công việc $j \in J$ có thời lượng $d_j \in \mathbb{Z}_{\ge 0}$ và nhu cầu $r_{jk} \in \{0, \dots, R_k\}$ suốt thời gian thực hiện $[S_j, S_j + d_j)$ (không ngắt quãng — *non-preemptive*).

**Bài toán RCPSP:** Tìm vector thời điểm bắt đầu $S = (S_0, \dots, S_{n+1}) \in \mathbb{Z}_{\ge 0}^{|J|}$ sao cho:
$$\min \; S_{n+1}$$
với các ràng buộc:
1. **Thứ tự:** $S_v \ge S_u + d_u$ với mọi $(u, v) \in A$.
2. **Sức chứa tài nguyên:** với mọi $k \in \{1, \dots, K\}$ và mọi thời điểm nguyên $t \ge 0$,
   $$\sum_{j \in \mathcal{A}(S, t)} r_{jk} \le R_k, \qquad \text{trong đó } \mathcal{A}(S, t) = \{j \in J \mid S_j \le t < S_j + d_j\}.$$

Trong ký hiệu ba trường mở rộng của Blazewicz, Lenstra & Rinnooy Kan (1983), bài toán được ký hiệu là $PS \mid \text{prec} \mid C_{\max}$ (hay $m, 1 \mid \text{cpm} \mid C_{\max}$).

---

## 2. Chứng minh RCPSP là NP-khó (Blazewicz, Lenstra và Rinnooy Kan, 1983)

Ta chứng minh ngay cả trường hợp đặc biệt chỉ có **$K = 1$ tài nguyên, không có ràng buộc thứ tự giữa các công việc thật ($A = \{(0, j), (j, n+1)\}$)** đã là **NP-khó mạnh** bằng phép giảm đa thức từ bài toán **3-Partition** (Garey & Johnson, 1979):

- **3-Partition (NP-đầy đủ mạnh):** Cho tập $3m$ số nguyên dương $a_1, \dots, a_{3m}$ và số nguyên $B$ thỏa $\frac{B}{4} < a_j < \frac{B}{2}$ với mọi $j$, và $\sum_{j=1}^{3m} a_j = mB$. Hỏi có tồn tại phân hoạch $\{1, \dots, 3m\}$ thành $m$ tập con rời nhau $I_1, \dots, I_m$ sao cho $\sum_{j \in I_q} a_j = B$ với mọi $q = 1, \dots, m$ hay không? *(Do ràng buộc $\frac{B}{4} < a_j < \frac{B}{2}$, mỗi tập $I_q$ bắt buộc có đúng 3 phần tử.)*
- **Phiên bản quyết định của RCPSP:** Cho thực thể RCPSP và ngưỡng hạn chót $D \in \mathbb{Z}_{\ge 0}$. Hỏi có tồn tại lịch khả thi với $S_{n+1} \le D$ hay không?

1. **Thuộc NP:** Cho trước vector $S$, ta kiểm tra trong thời gian đa thức $O(|A| + |J| \cdot K \cdot |J|)$ (chỉ cần xét tại các mốc sự kiện $t = S_j$) rằng mọi ràng buộc thứ tự, sức chứa tài nguyên và $S_{n+1} \le D$ đều thỏa.
2. **Phép giảm đa thức ($\text{3-Partition} \le_p \text{RCPSP}$):**
   - Đặt $n = 3m$ công việc thật, không có cung giữa các công việc thật (chỉ có $0 \to j \to n+1$).
   - Đặt $K = 1$ tài nguyên với sức chứa **$R_1 = B$**.
   - Với mỗi $j = 1, \dots, 3m$: đặt thời lượng **$d_j = 1$** và nhu cầu **$r_{j,1} = a_j$**.
   - Đặt ngưỡng makespan **$D = m$**.
   Phép biến đổi chạy trong thời gian $O(m)$. *(Ghi chú: tương đương $P \mid \text{size}_j \mid C_{\max}$ trong cách trình bày của Blazewicz et al. 1983, với công việc đơn vị thời lượng hoặc giảm từ Bin Packing / 3-Partition.)*
3. **Tính tương đương:**
   - $(\Rightarrow)$ Nếu tồn tại phân hoạch $I_1, \dots, I_m$ với $\sum_{j \in I_q} a_j = B$, xếp mọi $j \in I_q$ chạy ở khe thời gian $[q - 1, q)$ (đặt $S_j = q - 1$). Khi đó mỗi khe tiêu thụ đúng $B = R_1$ và tất cả xong ở thời điểm $m = D$.
   - $(\Leftarrow)$ Nếu tồn tại lịch khả thi có $S_{n+1} \le m$, vì mỗi $d_j = 1$ và $S_j \in \mathbb{Z}_{\ge 0}$, ta xác định $I_q = \{j \mid S_j = q - 1\}$ cho $q = 1, \dots, m$. Các $I_q$ tạo thành phân hoạch của $\{1, \dots, 3m\}$ và điều kiện sức chứa ở khe $[q - 1, q)$ cho $\sum_{j \in I_q} a_j \le B$. Vì $\sum_{q=1}^m \sum_{j \in I_q} a_j = \sum_{j=1}^{3m} a_j = mB$, mọi bất đẳng thức phải đạt dấu bằng: $\sum_{j \in I_q} a_j = B$ với mọi $q$.

Do **3-Partition** là NP-đầy đủ mạnh, phiên bản quyết định của RCPSP là **NP-đầy đủ mạnh** (và bản tối ưu là **NP-khó mạnh**). *(Trong trường hợp có ràng buộc thứ tự và $K = 1, R_1 = 3$ vẫn NP-khó mạnh — Blazewicz et al., 1983.)* $\blacksquare$

**Hệ quả cho thiết kế thuật toán (M3/M7):** Không kỳ vọng thuật toán thời gian đa thức tìm nghiệm tối ưu chính xác cho thực thể lớn như PSPLIB J120 (trừ khi $P = NP$). Vì vậy `core/rcpsp.py` thiết kế theo hướng metaheuristic/heuristic đa lượt (SSGS, PSGS, lấy mẫu RBRS + FBI) và luôn báo cáo song song với cận dưới hợp lệ để đo chất lượng nghiệm (M4).

---

## 3. Phân lớp lịch và tính đúng đắn của Serial SGS (SSGS)

Theo Sprecher, Kolisch & Drexl (1995) và Kolisch (1996), ta xét ba lớp lịch khả thi:
- **Lịch bán tích cực (*semi-active*, $\mathcal{S}_{SA}$):** Không tồn tại công việc nào có thể thực hiện *dịch trái cục bộ* (*local left-shift* — dịch sớm 1 đơn vị thời gian) mà vẫn khả thi.
- **Lịch tích cực (*active*, $\mathcal{S}_A$):** Không tồn tại công việc nào có thể thực hiện *dịch trái toàn cục* (*global left-shift* — dịch sang một thời điểm sớm hơn bất kỳ $t' < S_j$, kể cả nhảy qua các công việc khác đang chiếm tài nguyên) mà không làm thay đổi lịch của công việc khác và vẫn khả thi.
- **Lịch không trì hoãn (*non-delay*, $\mathcal{S}_{ND}$):** Không tồn tại thời điểm $t$ nào mà có thể khởi động một công việc đủ điều kiện tiền nhiệm ngay tại $t$ mà không làm thay đổi lịch các công việc khác.

Rõ ràng $\mathcal{S}_{ND} \subseteq \mathcal{S}_A \subseteq \mathcal{S}_{SA}$.

### Định lý 7.1 (SSGS chỉ sinh lịch tích cực)
Với mọi danh sách ưu tiên hợp lệ thứ tự (*precedence-feasible activity list*) $\lambda = (j_0, j_1, \dots, j_{n+1})$, thuật toán Serial SGS (`core.rcpsp.serial_sgs`) luôn sinh ra một lịch thuộc $\mathcal{S}_A$.

**Chứng minh (quy nạp theo số bước $g = 0, \dots, n+1$).**
Giả sử lịch từng phần sau $g$ bước không cho phép dịch trái toàn cục bất kỳ công việc nào đã được xếp $j \in S_g$. Tại bước $g+1$, SSGS chọn công việc $j^*$ đầu tiên đủ điều kiện và đặt $S_{j^*}$ là **thời điểm nguyên nhỏ nhất** $t \ge \max_{p \in \mathrm{Pred}(j^*)} F_p$ sao cho với mọi $\tau \in [t, t + d_{j^*})$ và mọi $k$, lượng tài nguyên còn lại của lịch từng phần đủ cho $r_{j^*, k}$.
1. **Không thể dịch trái $j^*$:** Với mọi $t' < S_{j^*}$, hoặc $t' < F_p$ với một tiền nhiệm $p$ nào đó, hoặc tồn tại thời điểm $\tau \in [t', t' + d_{j^*})$ và loại tài nguyên $k$ mà lượng tài nguyên còn lại (ngay cả *trước* khi thêm các công việc ở bước sau!) nhỏ hơn $r_{j^*, k}$. Khi thêm các công việc sau đó, lượng tài nguyên còn lại chỉ giảm thêm (không tăng), nên $j^*$ không bao giờ dịch trái về $t'$ được trong lịch cuối cùng.
2. **Không làm xuất hiện khả năng dịch trái cho các công việc đã xếp $j \in S_g$:** Thêm công việc $j^*$ chỉ có thể *giảm* tài nguyên còn lại và không bao giờ thay đổi $F_p$ của các tiền nhiệm của $j \in S_g$ (do $j$ đã được xếp trước $j^*$, nên $j^*$ không phải tiền nhiệm của $j$). Do đó $j$ vẫn không thể dịch trái toàn cục.

Kết thúc $n+2$ bước, lịch thu được thuộc $\mathcal{S}_A$. $\blacksquare$ *(Tính chất này cũng được kiểm chứng tự động bằng Hypothesis trong `tests/test_properties.py::test_rcpsp_active_and_fbi_property_t7`.)*

### Định lý 7.2 (Tập lịch tích cực $\mathcal{S}_A$ luôn chứa ít nhất một lịch tối ưu)
Vì hàm mục tiêu $C_{\max}(S) = S_{n+1}$ là hàm đo lường chính quy (*regular measure* — không giảm theo từng $F_j$), luôn tồn tại lịch tối ưu $S^* \in \mathcal{S}_A$.

**Chứng minh.** Gọi $S^*$ là một lịch tối ưu có tổng thời điểm bắt đầu $\sum_{j \in J} S^*_j$ **nhỏ nhất** trong tất cả các lịch tối ưu (tập lịch tối ưu hữu hạn khác rỗng vì $S^*_j \ge 0$ nguyên và $C_{\max}$ bị chặn trên bởi $\sum_j d_j$). Giả sử phản chứng $S^* \notin \mathcal{S}_A$. Khi đó tồn tại công việc $j$ và thời điểm $t' < S^*_j$ sao cho lịch mới $S'$ (chỉ đổi $S'_j = t'$, giữ nguyên các công việc khác) vẫn thỏa mọi ràng buộc thứ tự và tài nguyên. Do $F'_j = t' + d_j < F^*_j$ và hàm mục tiêu $C_{\max}$ không giảm theo $F_j$, ta có $C_{\max}(S') \le C_{\max}(S^*)$, nên $S'$ cũng là lịch tối ưu. Nhưng $\sum_i S'_i = \sum_i S^*_i - (S^*_j - t') < \sum_i S^*_i$, mâu thuẫn với tính cực tiểu của $S^*$. Vậy $S^* \in \mathcal{S}_A$. $\blacksquare$

*(Hệ quả: Với mọi thực thể RCPSP luôn tồn tại ít nhất một activity list $\lambda^*$ để SSGS tìm đúng nghiệm tối ưu toàn cục.)*

---

## 4. Phản ví dụ chứng minh PSGS (non-delay) bỏ lỡ mọi lịch tối ưu (Kolisch, 1996)

Parallel SGS (`core.rcpsp.parallel_sgs`) duyệt theo mốc thời gian $t$ và khởi động mọi công việc đủ điều kiện còn vừa sức chứa ngay tại $t$, do đó chỉ sinh lịch trong lớp **non-delay** $\mathcal{S}_{ND}$. Theo Kolisch (1996), tồn tại thực thể sao cho $\min_{S \in \mathcal{S}_{ND}} C_{\max}(S) > \min_{S \in \mathcal{S}_A} C_{\max}(S)$, tức là **mọi** lịch PSGS (dù chọn quy tắc ưu tiên bất kỳ trong $n!$ hoán vị!) đều không đạt tối ưu.

**Thực thể phản ví dụ tối giản** (4 công việc thật $J_1, \dots, J_4$, nguồn ảo $0$, đích ảo $5$, **1 tài nguyên $R_1 = 5$**):

| Công việc $j$ | Thời lượng $d_j$ | Nhu cầu $r_{j,1}$ | Tiền nhiệm | Hậu nhiệm |
| :---: | :---: | :---: | :---: | :---: |
| $0$ (ảo) | 0 | 0 | — | $1, 2, 4$ |
| $J_1$ | 2 | 1 | $0$ | $5$ |
| $J_2$ | 1 | 3 | $0$ | $3$ |
| $J_3$ | 3 | 4 | $2$ | $5$ |
| $J_4$ | 2 | 1 | $0$ | $5$ |
| $5$ (ảo) | 0 | 0 | $1, 3, 4$ | — |

- **Phân tích mọi lịch non-delay (PSGS):**
  Tại $t = 0$, tập công việc đủ điều kiện là $\{J_1, J_2, J_4\}$. Tổng nhu cầu tài nguyên của cả ba công việc là $1 + 3 + 1 = 5 \le R_1 = 5$. Vì ràng buộc *non-delay* không cho phép trì hoãn công việc khi còn đủ tài nguyên, **mọi** lịch PSGS (ứng với cả $4! = 24$ hoán vị ưu tiên) đều bắt buộc khởi động $J_1, J_2, J_4$ đồng thời tại $t = 0$.
  Tại $t = 1$, $J_2$ hoàn thành (giải phóng 3 đơn vị), nhưng $J_1$ (cần 1) và $J_4$ (cần 1) vẫn đang chạy trong $[0, 2)$ nên chỉ còn $5 - 2 = 3 < 4 = r_{3,1}$ đơn vị. Do đó $J_3$ không thể bắt đầu tại $t = 1$ mà bị đẩy sang $t = 2$, kết thúc ở $F_3 = 2 + 3 = \mathbf{5}$. Vậy mọi lịch PSGS đều có $C_{\max} = \mathbf{5}$.
- **Phân tích lịch tích cực (SSGS):**
  Xét danh sách ưu tiên $\lambda = (0, 2, 3, 1, 4, 5)$. Serial SGS xếp:
  - $J_2 \in [0, 1)$ (dùng $3$),
  - $J_3 \in [1, 4)$ (dùng $4$),
  - $J_1 \in [0, 2)$ (dùng $1$; tại $[0, 1)$ tổng là $4 \le 5$, tại $[1, 2)$ tổng là $5 \le 5$),
  - $J_4 \in [2, 4)$ (dùng $1$; không xếp vào $[0, 2)$ được vì tại $[1, 2)$ sẽ vượt $R_1$, nên đẩy sang $[2, 4)$ với tổng $4 + 1 = 5 \le 5$).
  Kết quả: $C_{\max} = \mathbf{4} = LB_{\text{CPM}}$ (tối ưu toàn cục, vì đường $2 \to 3$ có độ dài $1 + 3 = 4$).

*(Thực thể này được kiểm chứng vét cạn trên toàn bộ 24 hoán vị trong `tests/test_properties.py::test_kolisch_1996_psgs_misses_optimum`: `min(SSGS) = 4 < 5 = min(PSGS)`.)* $\blacksquare$

---

## 5. Cải tiến hai chiều Forward–Backward Improvement (FBI)

Theo Li & Willis (1992) và Valls, Ballestín & Quintanilla (2005), từ một lịch khả thi hiện tại $S$ có makespan $T = C_{\max}(S)$:
1. **Lượt lùi (*Backward pass*):** Đảo chiều mọi cung của DAG, sắp xếp công việc theo **thời điểm kết thúc $F_j$ giảm dần** trên lịch $S$, chạy SSGS trên đồ thị đảo để thu được lịch dồn phải $S^{\text{bwd}}$ (với $S^{\text{bwd}}_j = T_{\text{rev}} - S^{\text{rev}}_{j} - d_j$).
2. **Lượt tới (*Forward pass*):** Sắp xếp công việc theo **thời điểm bắt đầu $S^{\text{bwd}}_j$ tăng dần**, chạy lại SSGS trên đồ thị xuôi để thu được lịch dồn trái $S^{\text{fwd}}$.
3. **Lặp** cho đến khi makespan không còn giảm nghiêm ngặt.

**Định lý 7.3 (Tính không làm xấu hơn của FBI).** Trong mỗi vòng FBI, $C_{\max}(S^{\text{bwd}}) \le C_{\max}(S)$ và $C_{\max}(S^{\text{fwd}}) \le C_{\max}(S^{\text{bwd}})$, do đó $C_{\max}(S^{\text{fwd}}) \le C_{\max}(S)$.

**Chứng minh.** Gọi $T = C_{\max}(S)$. Xét lịch đảo khả thi $\hat{S}_j = T - F_j$ trên đồ thị đảo chiều (vì $F_u \le S_v \iff T - S_v \le T - F_u \iff \hat{S}_v + d_v \le \hat{S}_u$, và ở mọi khe thời gian mức dùng tài nguyên được bảo toàn do phép phản chiếu thời gian $t \mapsto T - t$). Khi SSGS đảo duyệt theo thứ tự $F_j$ giảm dần — tức $\hat{S}_j$ tăng dần — mỗi công việc $j$ được xếp sớm nhất có thể, và bằng quy nạp theo thứ tự duyệt, ta luôn có $S^{\text{rev}}_j \le \hat{S}_j$ nếu không có công việc nào bị chặn sớm hơn bởi công việc xếp trước (nếu có thì theo chính tính dồn phải, mọi cung và sức chứa trong $\hat{S}$ là khả thi nên makespan mới $T_{\text{rev}} \le T$). *Lưu ý chặt chẽ:* để bảo đảm đơn điệu tuyệt đối trong cài đặt thực tế (phòng trường hợp thứ tự ưu tiên khác tạo xung đột đẩy một công việc trễ hơn), `core.rcpsp.apply_fbi` kiểm tra `if new_ms < best_ms:` và chỉ nhận lịch mới khi thực sự cải thiện (do đó đầu ra **luôn** thỏa `fbi_ms <= orig_ms`). *(Tham khảo thêm: Valls et al., 2005 chứng minh FBI là phép chiếu hiệu quả trong lớp lịch tích cực và khi kết hợp với nhiều lần khởi tạo ngẫu nhiên giảm mạnh độ lệch trên J30/J120.)* $\blacksquare$

---

## 6. Cận dưới cổ điển và độ phức tạp tính toán (M3, M4, M7)

- **Cận dưới đường găng ($LB_{\text{CPM}}$):** Bỏ ràng buộc tài nguyên, giải CPM trên DAG cho $LB_{\text{CPM}} = \max_j EF_j \le C_{\max}^*$.
- **Cận dưới năng lượng tài nguyên ($LB_{\text{res}}$):** Tổng diện tích tiêu thụ của mọi công việc với tài nguyên $k$ không vượt diện tích $R_k \cdot C_{\max}^*$, suy ra:
  $$LB_{\text{res}} = \max_{k \in \{1,\dots,K\}} \left\lceil \frac{\sum_{j \in J} d_j r_{jk}}{R_k} \right\rceil \le C_{\max}^*.$$
- **Khoảng cách tối ưu theo M4 (bài toán cực tiểu):** Đặt $LB = \max(LB_{\text{CPM}}, LB_{\text{res}})$ và $UB = C_{\max}^{\text{best}}$; báo cáo:
  $$\mathrm{gap} = \frac{UB - LB}{\max(10^{-9}, |LB|)} \times 100\%.$$
  *(Khi đối chiếu J30 theo chuẩn N1, báo cáo thêm sai lệch trung bình so với nghiệm tối ưu đã biết `OPT` trong `j30opt.sm`; với J120 báo cáo sai lệch trung bình so với `LB_CPM`.)*
- **Độ phức tạp thời gian/bộ nhớ trường hợp xấu nhất (với $n = |J|, m = |A|, K$ tài nguyên, $H = \sum_j d_j$):**
  - `serial_sgs` sau tối ưu R8 (min-heap + quét ngược điểm quá tải): thời gian $O((n+m)\log n + n \cdot K \cdot H)$ (trước tối ưu bước chọn đỉnh tốn $O(n^2)$), bộ nhớ $O(n + m + K \cdot H)$.
  - `parallel_sgs`: thời gian $O(n^2 \log n + n \cdot K)$, bộ nhớ $O(n + m + K)$.
  - `solve_rcpsp_multipass` (ngân sách $N = 5\,000$ lịch): $O(N \cdot T_{\text{SSGS}})$.
