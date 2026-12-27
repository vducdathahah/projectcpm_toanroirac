# Chứng minh các Định lý T3 và T4 — ProjectCPM

*(Tiếp nối `docs/m1_theory_t1_t2.md` theo chuẩn ký hiệu M1; hợp nhất phần chứng minh T3 từ nhánh `docs/dat-t3-nphard` và giữ nguyên phần độ nhạy TF/FF như hệ quả bổ sung của T1–T2.)*

---

## Phần A — Định lý T3: Độ phức tạp bài toán đường đi dài nhất (Đồ thị tổng quát vs. DAG)

### A.1. Phát biểu
1. **Trên đồ thị có hướng tổng quát** $G = (V, E)$ (có thể chứa chu trình) với trọng số cạnh không âm $w(e) \ge 0$, bài toán tìm **đường đi đơn (*simple path*) dài nhất** (*Longest Simple Path — LSP*) là **NP-khó** (phiên bản quyết định là **NP-đầy đủ**).
2. **Trên đồ thị có hướng không chu trình (DAG)** $G = (J, A)$ của mạng công việc CPM với thời lượng $d_j \ge 0$ (hoặc trọng số cạnh bất kỳ), bài toán tìm đường đi dài nhất giải chính xác trong thời gian tuyến tính **$O(|J| + |A|)$** và bộ nhớ **$O(|J| + |A|)$**.

> *Vì sao phải xét đường đi đơn?* Nếu cho phép lặp đỉnh (*walk*) trên đồ thị có chu trình trọng số dương, ta có thể đi vòng quanh chu trình vô hạn lần nên độ dài cực đại là $+\infty$ (không xác định; trong lập lịch dự án, chu trình phụ thuộc cũng làm hệ ràng buộc vô nghiệm). Ràng buộc *đường đi đơn* khiến bài toán xác định nhưng trở nên NP-khó.

### A.2. Chứng minh trên đồ thị tổng quát là NP-khó (giảm từ Hamiltonian Path)
Xét hai bài toán quyết định:
- **Hamiltonian Path (HP):** Cho đồ thị có hướng $G = (V, E)$ với $|V| = n \ge 1$. Hỏi có tồn tại đường đi đơn đi qua mỗi đỉnh của $V$ đúng một lần hay không? *(Đã biết HP là NP-đầy đủ — Karp, 1972.)*
- **Longest Simple Path (LSP):** Cho đồ thị có hướng $G' = (V', E')$, hàm trọng số cạnh $w: E' \to \mathbb{Z}_{\ge 0}$ và số nguyên $k$. Hỏi có tồn tại đường đi đơn trong $G'$ có tổng trọng số $\ge k$ hay không?

1. **$\mathrm{LSP} \in \mathrm{NP}$:** Cho trước một chứng chỉ là dãy đỉnh $(v_1, \dots, v_m)$, ta kiểm tra trong thời gian đa thức $O(|V'| + |E'|)$ rằng mọi đỉnh đôi một khác nhau, mỗi cặp $(v_i, v_{i+1}) \in E'$ và $\sum_{i=1}^{m-1} w(v_i, v_{i+1}) \ge k$.
2. **Phép giảm đa thức ($\mathrm{HP} \le_p \mathrm{LSP}$):** Với thực thể $G = (V, E)$ của HP ($n = |V|$), đặt $G' = G$, gán $w(e) = 1$ với mọi $e \in E$ và đặt ngưỡng $k = n - 1$. Phép biến đổi tốn thời gian $O(|V| + |E|)$.
3. **Tính tương đương:**
   - $(\Rightarrow)$ Nếu $G$ có đường đi Hamilton $v_1 \to v_2 \to \dots \to v_n$, đây là đường đi đơn gồm đúng $n - 1$ cạnh nên có tổng trọng số $n - 1 = k$. Thực thể LSP trả lời **Có**.
   - $(\Leftarrow)$ Nếu $G'$ có đường đi đơn $P$ có tổng trọng số $\ge n - 1$, vì mỗi cạnh nặng $1$ nên $P$ có ít nhất $n - 1$ cạnh, tức ít nhất $n$ đỉnh. Do $P$ đơn và $|V| = n$, $P$ không thể có quá $n$ đỉnh. Suy ra $P$ đi qua mỗi đỉnh của $V$ đúng một lần — tức là một đường đi Hamilton của $G$.

Vì HP là NP-đầy đủ nên phiên bản quyết định của LSP là **NP-đầy đủ**, suy ra bài toán tối ưu tìm đường đi đơn dài nhất trên đồ thị tổng quát là **NP-khó**. $\blacksquare$

*(Nhận xét: Đổi dấu $w'(e) = -w(e)$ biến đường đi đơn dài nhất thành đường đi đơn ngắn nhất khi có chu trình âm, nên Dijkstra/Bellman-Ford không giải được LSP tổng quát. Về cận dưới thời gian: mọi thuật toán tính đường đi dài nhất trên DAG đều phải đọc toàn bộ đỉnh và cung ở trường hợp xấu nhất, nên $\Omega(|J| + |A|)$ là cận dưới tầm thường — thuật toán T1 là **tối ưu tiệm cận**.)*

### A.3. Vì sao trên DAG giải được trong thời gian tuyến tính $O(|J| + |A|)$?
Do DAG không có chu trình có hướng:
1. Mọi lối đi (*walk*) tự động là đường đi đơn (không thể lặp đỉnh).
2. Tồn tại thứ tự tô-pô $\pi = (v_1, \dots, v_{|J|})$ sao cho mọi $(u, v) \in A$ có $u$ đứng trước $v$.
3. Quy hoạch động (*Forward Pass*) thỏa tính chất **cấu trúc con tối ưu** theo thứ tự $\pi$:
   $$ES(v) = \begin{cases} 0 & \text{nếu } \mathrm{Pred}(v) = \emptyset, \\ \max_{(u, v) \in A} (ES(u) + d_u + \ell_{uv}) & \text{ngược lại,} \end{cases} \qquad EF(v) = ES(v) + d_v.$$
   Chứng minh quy nạp mạnh theo vị trí $i$ trong $\pi$ tương tự Định lý T1.
4. **Độ phức tạp:** Kahn's topological sort tốn $O(|J| + |A|)$; Forward/Backward pass duyệt mỗi đỉnh và cung đúng một lần nên tổng thời gian **$O(|J| + |A|)$**, bộ nhớ **$O(|J| + |A|)$**. $\blacksquare$

*(Liên hệ T5: Khi bổ sung ràng buộc tổng quát `FS/SS/FF/SF` kèm `max-lag`, đồ thị ràng buộc có thể chứa chu trình nên không còn thứ tự tô-pô; hệ thống chuyển sang Bellman-Ford với thời gian $O(|J| \cdot |A|)$.)*

---

## Phần B — Hệ quả bổ sung của T1–T2: Dự trữ toàn phần ($TF$), dự trữ tự do ($FF$) và độ nhạy tiến độ

Với mọi công việc $j \in V$, đặt dự trữ toàn phần $TF_j = \mathrm{slack}_j = LF_j - d_j - ES_j = LS_j - ES_j$ và dự trữ tự do:
$$FF_j = \begin{cases} \min_{(j,k) \in E} (ES_k - \ell_{jk} - EF_j) & \text{nếu } \mathrm{Succ}(j) \ne \emptyset, \\ T - EF_j & \text{nếu } \mathrm{Succ}(j) = \emptyset. \end{cases}$$

**Hệ quả (Tính chất $TF, FF$).** Với đầu ra CPM của T1 trên DAG $G = (V, E)$:
1. $0 \le FF_j \le TF_j$ với mọi $j \in V$. Đặc biệt, nếu $j$ găng ($TF_j = 0$) thì $FF_j = 0$.
2. Nếu riêng công việc $j$ bị trễ $\Delta \in [0, FF_j]$ thì $ES$ của mọi hậu nhiệm trực tiếp và thời gian dự án $T$ không đổi.
3. Nếu riêng công việc $j$ bị trễ $\Delta \in [0, TF_j]$ thì vẫn tồn tại lịch khả thi hoàn thành trong thời gian $T$. Ngược lại, nếu $\Delta > TF_j$ thì mọi lịch khả thi $S'$ có $S'_j \ge ES_j + \Delta$ đều thỏa $T' \ge T + (\Delta - TF_j)$.

**Chứng minh.**
1. Nếu $\mathrm{Succ}(j) = \emptyset$: $LF_j = T$ nên $FF_j = T - EF_j = LF_j - EF_j = TF_j \ge 0$. Nếu $\mathrm{Succ}(j) \ne \emptyset$: với mọi $(j, k) \in E$, theo lượt xuôi $ES_k \ge EF_j + \ell_{jk}$ nên $FF_j \ge 0$; mặt khác $ES_k \le LS_k$ nên
   $$FF_j \le \min_{(j,k) \in E} (LS_k - \ell_{jk} - EF_j) = LF_j - EF_j = TF_j.$$
   Khi $TF_j = 0$, suy ra $FF_j = 0$.
2. Với mọi $(j, k) \in E$: $S'_j + d_j + \ell_{jk} = EF_j + \Delta + \ell_{jk} \le EF_j + FF_j + \ell_{jk} \le ES_k$; nếu không có hậu nhiệm thì $S'_j + d_j \le T$. Nên mọi $ES_k$ và $T$ giữ nguyên.
3. Nếu $\Delta \le TF_j$: lịch muộn $S' = LS$ thỏa $S'_j = LS_j \ge ES_j + \Delta$ và hoàn thành đúng $T$. Nếu $\Delta > TF_j$: truy xuôi theo cạnh chặt của lượt ngược từ $j = v_0 \to \dots \to v_r = z$ ($\mathrm{Succ}(z) = \emptyset$, $LF_z = T$, $LF_{v_i} + \ell_{v_i, v_{i+1}} = LS_{v_{i+1}}$), quy nạp cho $S'_{v_i} - LS_{v_i} \ge \Delta - TF_j$, suy ra $T' \ge S'_z + d_z \ge LF_z + (\Delta - TF_j) = T + (\Delta - TF_j)$. $\blacksquare$

*(Ghi chú đồng bộ với `core/constraints.py`: với đồ thị ràng buộc tổng quát có `SS/FF/SF/max-lag`, công thức $FF_j$ được chặn thêm bởi $T - EF_j$ để luôn bảo toàn bất biến $0 \le FF_j \le TF_j$.)*

---

## Phần C — Định lý T4: PERT giải tích và sai số lạc quan (Merge-Event Bias)

Mỗi công việc $j$ có bộ ba ước lượng $0 \le a_j \le m_j \le b_j$. Kỳ vọng và phương sai PERT:
$$\mu_j = \frac{a_j + 4m_j + b_j}{6}, \qquad \sigma_j^2 = \left(\frac{b_j - a_j}{6}\right)^2.$$

Mô phỏng Monte Carlo lấy mẫu thời lượng ngẫu nhiên $D_j = a_j + (b_j - a_j) X_j$ với $X_j \sim \mathrm{Beta}(\alpha_j, \beta_j)$ (khi $a_j < b_j$; nếu $a_j = b_j$ thì $D_j = a_j$), trong đó:
$$\alpha_j = 1 + 4\frac{m_j - a_j}{b_j - a_j}, \qquad \beta_j = 1 + 4\frac{b_j - m_j}{b_j - a_j}.$$

**Định lý T4.**
1. Kỳ vọng của phân phối Beta-PERT khớp đúng kỳ vọng giải tích: $\mathbb{E}[D_j] = \mu_j$.
2. Gọi $\mathcal{P}$ là tập mọi đường đi từ nguồn đến đích trên DAG, $L_p = \sum_{j \in p} D_j + \sum_{(u,v) \in p} \ell_{uv}$, $T = \max_{p \in \mathcal{P}} L_p$, và $\mu_{\text{PERT}}$ là thời gian dự án tính bằng CPM trên thời lượng kỳ vọng $\mu_j$. Khi đó:
   $$\mathbb{E}[T] \ge \mu_{\text{PERT}}.$$
   Dấu bằng xảy ra khi và chỉ khi tồn tại một đường đi $p^* \in \mathcal{P}$ thống trị mọi đường còn lại hầu chắc chắn ($L_{p^*} = \max_{p \in \mathcal{P}} L_p$ h.c.c.).

**Chứng minh.**
1. Khi $a_j = b_j$, $m_j = a_j$ nên $\mathbb{E}[D_j] = a_j = \mu_j$. Khi $a_j < b_j$, ta có $\alpha_j > 0, \beta_j > 0$ và $\alpha_j + \beta_j = 6$. Do $\mathbb{E}[X_j] = \alpha_j / (\alpha_j + \beta_j)$, suy ra:
   $$\mathbb{E}[D_j] = a_j + (b_j - a_j)\frac{\alpha_j}{6} = a_j + \frac{(b_j - a_j) + 4(m_j - a_j)}{6} = \frac{a_j + 4m_j + b_j}{6} = \mu_j.$$
2. Theo T2 (Phần 3), CPM trên thời lượng kỳ vọng $\mu_j$ cho đúng độ dài đường đi dài nhất: $\mu_{\text{PERT}} = \max_{p \in \mathcal{P}} \mathbb{E}[L_p]$ (nhờ tính tuyến tính của kỳ vọng). Hàm $f(x_1, \dots, x_m) = \max_{1 \le r \le m} x_r$ là hàm lồi. Áp dụng bất đẳng thức Jensen đa biến:
   $$\mathbb{E}[T] = \mathbb{E}\!\left[\max_{p \in \mathcal{P}} L_p\right] \ge \max_{p \in \mathcal{P}} \mathbb{E}[L_p] = \mu_{\text{PERT}}.$$
   Vì $T \ge L_p$ với mọi $p$, dấu bằng xảy ra khi và chỉ khi tồn tại $p^* \in \arg\max_p \mathbb{E}[L_p]$ sao cho $\mathbb{E}[T - L_{p^*}] = 0$, tức $L_{p^*} = T$ hầu chắc chắn. $\blacksquare$

*(Thực nghiệm minh họa 50.000 mẫu xem tại `docs/Phan_2_PERT_Monte_Carlo.docx`: Merge-Event Bias = +1.016 ngày, xác suất kịp hạn $D = 19$ giảm từ 72.19% xuống 50.85%.)*
