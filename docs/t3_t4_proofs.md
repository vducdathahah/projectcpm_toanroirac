# Chứng minh các Định lý T3 và T4 — ProjectCPM
## Định lý T3 — Độ phức tạp bài toán đường đi dài nhất (Đồ thị tổng quát vs. DAG)

### 1. Phát biểu
1. **Trên đồ thị có hướng tổng quát** $G = (V, E)$ (có thể chứa chu trình) với trọng số cạnh dương $w(e) \ge 0$, bài toán tìm **đường đi đơn (simple path) dài nhất** (Longest Simple Path — LSP) là **NP-khó** (phiên bản quyết định là **NP-đầy đủ**).
2. **Trên đồ thị có hướng không chu trình (DAG)** $G = (J, A)$ của mạng công việc CPM với thời lượng $d_j \ge 0$ (hoặc trọng số cạnh bất kỳ), bài toán tìm đường đi dài nhất giải chính xác trong thời gian tuyến tính **$O(|J| + |A|)$**.

> *Lưu ý vì sao xét đường đi đơn:* Nếu cho phép lặp đỉnh (walk) trên đồ thị có chu trình trọng số dương, ta có thể đi vòng quanh chu trình vô hạn lần nên độ dài cực đại là $+\infty$ (không xác định; trong lập lịch dự án, chu trình phụ thuộc cũng làm bài toán vô nghiệm). Ràng buộc *đường đi đơn* khiến bài toán xác định nhưng trở nên NP-khó.

### 2. Chứng minh trên đồ thị tổng quát là NP-khó (giảm từ Hamiltonian Path)
Xét phiên bản quyết định của bài toán:
- **Hamiltonian Path (HP):** Cho đồ thị có hướng $G = (V, E)$ với $|V| = n \ge 1$. Hỏi có tồn tại đường đi đơn đi qua mỗi đỉnh của $V$ đúng một lần hay không? *(Đã biết HP là NP-đầy đủ.)*
- **Longest Simple Path (LSP):** Cho đồ thị có hướng $G' = (V', E')$, hàm trọng số cạnh $w: E' \to \mathbb{Z}_{\ge 0}$ và số nguyên $k$. Hỏi có tồn tại đường đi đơn trong $G'$ có tổng trọng số $\ge k$ hay không?

**Thuộc NP:** Cho trước một dãy đỉnh $(v_1, \dots, v_m)$, ta kiểm tra trong thời gian đa thức $O(|V'| + |E'|)$ rằng các đỉnh đôi một khác nhau, mỗi cặp $(v_i, v_{i+1}) \in E'$ và $\sum_{i=1}^{m-1} w(v_i, v_{i+1}) \ge k$.

**Giảm đa thức ($\text{HP} \le_p \text{LSP}$):** Cho thực thể $(G = (V, E))$ của HP với $n = |V|$:
- Giữ nguyên đồ thị $G' = G$.
- Gán mọi trọng số cạnh $w(e) = 1$ với mọi $e \in E$.
- Đặt ngưỡng $k = n - 1$.

Phép biến đổi chạy trong thời gian tuyến tính $O(|V| + |E|)$.

**Chứng minh tính tương đương:**
- $(\Rightarrow)$ Nếu $G$ có đường đi Hamilton $v_1 \to v_2 \to \dots \to v_n$, đây là một đường đi đơn gồm đúng $n - 1$ cạnh, do đó có tổng trọng số $n - 1 = k$. Vậy thực thể LSP trả lời **Có**.
- $(\Leftarrow)$ Ngược lại, nếu $G'$ có đường đi đơn $P$ có tổng trọng số $\ge n - 1$, vì mỗi cạnh nặng $1$ nên $P$ có ít nhất $n - 1$ cạnh, tức là chứa ít nhất $n$ đỉnh. Do $P$ là đường đi đơn và $|V| = n$, $P$ không thể chứa quá $n$ đỉnh. Vậy $P$ đi qua mỗi đỉnh của $V$ đúng một lần — tức là một đường đi Hamilton của $G$.

Vì $\text{HP}$ là NP-đầy đủ nên phiên bản quyết định của LSP là **NP-đầy đủ**, suy ra phiên bản tối ưu tìm đường đi đơn dài nhất trên đồ thị tổng quát là **NP-khó**.

*(Nhận xét: Đổi dấu toàn bộ trọng số $w'(e) = -w(e)$ biến đường đi đơn dài nhất thành đường đi đơn ngắn nhất khi có chu trình âm, nên bài toán đường đi đơn ngắn nhất tổng quát có trọng số âm cũng NP-khó; vì vậy các thuật toán kiểu Dijkstra/Bellman-Ford không giải được LSP tổng quát.)*

### 3. Chứng minh trên DAG giải trong thời gian tuyến tính $O(|J| + |A|)$
Với mạng công việc Activity-on-Node (AoN) là một DAG $G = (J, A)$, thời lượng $d_j \ge 0$ (với mọi $j \in J$):

**Chìa khóa cấu trúc:** Do $G$ không có chu trình có hướng:
1. Mọi lối đi (walk) đều tự động là đường đi đơn (không thể lặp lại đỉnh).
2. Tồn tại một **thứ tự tôpô (topological ordering)** $\pi = (v_1, v_2, \dots, v_{|J|})$ sao cho với mọi cung $(u, v) \in A$, đỉnh $u$ đứng trước $v$ trong $\pi$.

**Quy hoạch động (Forward Pass):**
Đặt $ES(v)$ là thời điểm bắt đầu sớm nhất và $EF(v) = ES(v) + d_v$ là thời điểm kết thúc sớm nhất của công việc $v$. Duyệt $v$ lần lượt theo thứ tự tôpô $\pi$:
$$
ES(v) = \begin{cases}
0, & \text{nếu } \mathrm{Pred}(v) = \emptyset, \\
\max_{(u, v) \in A} EF(u), & \text{ngược lại,}
\end{cases}
\qquad EF(v) = ES(v) + d_v.
$$
*(Đối với bài toán trọng số trên cung $w(u, v)$, công thức tương đương là $\mathrm{dist}(v) = \max_{(u, v) \in A} (\mathrm{dist}(u) + w(u, v))$, với $\mathrm{dist}(v) = 0$ khi $\mathrm{Pred}(v) = \emptyset$.)*

**Chứng minh tính đúng đắn (quy nạp mạnh theo vị trí $i$ trong $\pi$):**
- *Cơ sở ($i = 1$):* Đỉnh $v_1$ không có đỉnh tiền nhiệm ($\mathrm{Pred}(v_1) = \emptyset$), nên đường đi duy nhất kết thúc tại $v_1$ chỉ gồm chính $v_1$, cho $ES(v_1) = 0$ và $EF(v_1) = d_{v_1}$ là chính xác.
- *Bước quy nạp:* Giả sử với mọi $k < i$, $EF(v_k)$ đúng bằng độ dài lớn nhất của một đường đi kết thúc tại $v_k$ (tính cả $d_{v_k}$). Xét $v_i$: nếu $\mathrm{Pred}(v_i) = \emptyset$ thì hiển nhiên $ES(v_i) = 0$, $EF(v_i) = d_{v_i}$. Nếu $\mathrm{Pred}(v_i) \ne \emptyset$, mọi đường đi kết thúc tại $v_i$ có độ dài $> d_{v_i}$ đều phải đi vào $v_i$ qua một cung cuối $(u, v_i) \in A$. Do tính chất thứ tự tôpô, $u = v_k$ với $k < i$. Gỡ $v_i$ ta được đường đi kết thúc tại $u$ dài tối đa $EF(u)$ (theo giả thiết quy nạp); ngược lại, nối thêm $(u, v_i)$ vào đường đi tối ưu của $u$ luôn tạo đường đi hợp lệ (vì đồ thị không có chu trình) dài $EF(u) + d_{v_i}$. Lấy cực đại theo mọi $(u, v_i) \in A$ suy ra $ES(v_i)$ và $EF(v_i)$ đạt đúng giá trị lớn nhất.

**Đánh giá độ phức tạp thời gian và bộ nhớ:**
- *Tìm thứ tự tôpô (Kahn hoặc DFS):* Mỗi đỉnh được đưa vào và lấy ra khỏi hàng đợi đúng $1$ lần ($O(|J|)$), mỗi cung được xét giảm bậc vào đúng $1$ lần ($O(|A|)$) $\Rightarrow O(|J| + |A|)$.
- *Lượt Forward Pass (và đối xứng là Backward Pass cho $LS, LF$):* Duyệt qua từng đỉnh $v \in J$ theo $\pi$ ($O(|J|)$), mỗi cung $(u, v) \in A$ được cập nhật giá trị cực đại đúng $1$ lần ($O(|A|)$) $\Rightarrow O(|J| + |A|)$.
- **Tổng thời gian:** $O(|J| + |A|)$. **Bộ nhớ:** $O(|J| + |A|)$ khi lưu đồ thị bằng danh sách kề.

*(Liên hệ phần mở rộng T5: Khi bổ sung ràng buộc tổng quát FS/SS/FF/SF kèm max-lag làm đồ thị ràng buộc có thể xuất hiện chu trình, thứ tự tôpô không còn tồn tại và hệ thống chuyển sang Bellman-Ford với độ phức tạp $O(|J| \cdot |A|)$.)*
*(Tiếp nối `docs/m1_theory_t1_t2.md` theo chuẩn ký hiệu M1; hỗ trợ độ trễ FS $\ell_{uv}$, trường hợp chuẩn $\ell_{uv} = 0$.)*

## 1. Định lý T3 — Dự trữ toàn phần ($TF$), dự trữ tự do ($FF$) và độ nhạy tiến độ

Với mọi công việc $j \in V$, đặt dự trữ toàn phần $TF_j = \mathrm{slack}_j = LF_j - d_j - ES_j = LS_j - ES_j$ và dự trữ tự do:
$$FF_j = \begin{cases} \min_{(j,k) \in E} (ES_k - \ell_{jk} - EF_j) & \text{nếu } \mathrm{Succ}(j) \ne \emptyset, \\ T - EF_j & \text{nếu } \mathrm{Succ}(j) = \emptyset. \end{cases}$$

**Định lý T3.** Với đầu ra CPM của T1 trên DAG $G = (V, E)$:
1. $0 \le FF_j \le TF_j$ với mọi $j \in V$. Đặc biệt, nếu $j$ găng ($TF_j = 0$) thì $FF_j = 0$.
2. Nếu riêng công việc $j$ bị trễ một lượng $\Delta \in [0, FF_j]$ (tức $S'_j = ES_j + \Delta$) thì $ES$ của mọi hậu nhiệm trực tiếp và thời gian dự án $T$ không đổi.
3. Nếu riêng công việc $j$ bị trễ một lượng $\Delta \in [0, TF_j]$ thì vẫn tồn tại lịch khả thi hoàn thành trong thời gian $T$. Ngược lại, nếu $\Delta > TF_j$ thì mọi lịch khả thi $S'$ có $S'_j \ge ES_j + \Delta$ đều thỏa $T' \ge T + (\Delta - TF_j)$.

**Chứng minh.**
1. **Chứng minh $0 \le FF_j \le TF_j$:**
   - Nếu $\mathrm{Succ}(j) = \emptyset$: theo T1, $LF_j = T$ nên $FF_j = T - EF_j = LF_j - EF_j = TF_j \ge 0$.
   - Nếu $\mathrm{Succ}(j) \ne \emptyset$: với mọi $(j, k) \in E$, theo lượt xuôi $ES_k \ge EF_j + \ell_{jk}$ nên $ES_k - \ell_{jk} - EF_j \ge 0$, suy ra $FF_j \ge 0$. Mặt khác, theo T1, $ES_k \le LS_k = LF_k - d_k$, do đó:
     $$FF_j \le \min_{(j,k) \in E} (LS_k - \ell_{jk} - EF_j) = LF_j - EF_j = TF_j.$$
   - Khi $TF_j = 0$, ta có $0 \le FF_j \le 0 \implies FF_j = 0$.

2. **Chứng minh tính chất trễ $\Delta \in [0, FF_j]$:**
   - Với mọi $(j, k) \in E$:
     $$S'_j + d_j + \ell_{jk} = EF_j + \Delta + \ell_{jk} \le EF_j + FF_j + \ell_{jk} \le ES_k.$$
   - Nếu $\mathrm{Succ}(j) = \emptyset$: $S'_j + d_j = EF_j + \Delta \le EF_j + FF_j = T$.
   - Vì mọi ràng buộc sang hậu nhiệm trực tiếp vẫn thỏa với $ES_k$ cũ (và không vượt $T$), $ES$ của mọi hậu nhiệm và thời gian dự án $T$ đều giữ nguyên.

3. **Chứng minh tính chất trễ $\Delta$ so với $TF_j$:**
   - Nếu $\Delta \le TF_j$: ta có $ES_j + \Delta \le ES_j + TF_j = LS_j$, nên lịch muộn $S' = LS$ thỏa $S'_j \ge ES_j + \Delta$, khả thi trên mọi cạnh và hoàn thành đúng trong thời gian $T$.
   - Nếu $\Delta > TF_j$: mọi lịch khả thi $S'$ với $S'_j \ge ES_j + \Delta$ thỏa $S'_j - LS_j \ge \Delta - TF_j$. Theo tính đạt chặt của lượt ngược (`h_bwd_tight` mở rộng với $\ell$), bắt đầu từ $v_0 = j$ ta truy xuôi được chuỗi $j = v_0 \to v_1 \to \dots \to v_r = z$ với $\mathrm{Succ}(z) = \emptyset$, $LF_z = T$ và mỗi cạnh $(v_i, v_{i+1})$ thỏa $LF_{v_i} + \ell_{v_i, v_{i+1}} = LS_{v_{i+1}}$. Quy nạp theo $i$:
     $$S'_{v_{i+1}} - LS_{v_{i+1}} \ge (S'_{v_i} + d_{v_i} + \ell_{v_i, v_{i+1}}) - (LF_{v_i} + \ell_{v_i, v_{i+1}}) = S'_{v_i} - LS_{v_i} \ge \Delta - TF_j.$$
     Tại đỉnh đích $z$:
     $$T' \ge S'_z + d_z \ge LS_z + d_z + (\Delta - TF_j) = LF_z + (\Delta - TF_j) = T + (\Delta - TF_j). \quad \blacksquare$$

---

## 2. Định lý T4 — PERT giải tích và sai số lạc quan (Merge-Event Bias)

Mỗi công việc $j$ có bộ ba ước lượng thời lượng lạc quan, khả dĩ nhất và bi quan thỏa $0 \le a_j \le m_j \le b_j$. Kỳ vọng và phương sai PERT là:
$$\mu_j = \frac{a_j + 4m_j + b_j}{6}, \qquad \sigma_j^2 = \left(\frac{b_j - a_j}{6}\right)^2.$$

Mô phỏng Monte Carlo lấy mẫu thời lượng ngẫu nhiên $D_j = a_j + (b_j - a_j) X_j$ với $X_j \sim \mathrm{Beta}(\alpha_j, \beta_j)$ (khi $a_j < b_j$; nếu $a_j = b_j$ thì $D_j = a_j$ xác định), trong đó:
$$\alpha_j = 1 + 4\frac{m_j - a_j}{b_j - a_j}, \qquad \beta_j = 1 + 4\frac{b_j - m_j}{b_j - a_j}.$$

**Định lý T4.**
1. Kỳ vọng của phân phối Beta-PERT khớp đúng với kỳ vọng giải tích: $\mathbb{E}[D_j] = \mu_j$.
2. Gọi $\mathcal{P}$ là tập tất cả các đường đi từ nguồn đến đích trên DAG, $L_p = \sum_{j \in p} D_j + \sum_{(u,v) \in p} \ell_{uv}$ là độ dài ngẫu nhiên của đường $p$, $T = \max_{p \in \mathcal{P}} L_p$, và $\mu_{\text{PERT}}$ là thời gian dự án tính bằng CPM trên các thời lượng kỳ vọng $\mu_j$. Khi đó:
   $$\mathbb{E}[T] \ge \mu_{\text{PERT}}.$$
   Dấu bằng xảy ra khi và chỉ khi tồn tại một đường đi $p^* \in \mathcal{P}$ thống trị mọi đường còn lại hầu chắc chắn ($L_{p^*} = \max_{p \in \mathcal{P}} L_p$ h.c.c.).

**Chứng minh.**
1. Khi $a_j = b_j$, hiển nhiên $m_j = a_j$ và $\mathbb{E}[D_j] = a_j = \mu_j$. Khi $a_j < b_j$, ta có $\alpha_j > 0$, $\beta_j > 0$ và $\alpha_j + \beta_j = 2 + 4\frac{b_j - a_j}{b_j - a_j} = 6$. Do $\mathbb{E}[X_j] = \frac{\alpha_j}{\alpha_j + \beta_j}$, suy ra:
   $$\mathbb{E}[D_j] = a_j + (b_j - a_j)\frac{\alpha_j}{6} = a_j + \frac{(b_j - a_j) + 4(m_j - a_j)}{6} = \frac{a_j + 4m_j + b_j}{6} = \mu_j.$$
2. Theo Định lý T2 (Phần 3), CPM trên thời lượng kỳ vọng $\mu_j$ cho đúng độ dài đường đi dài nhất: $\mu_{\text{PERT}} = \max_{p \in \mathcal{P}} \mathbb{E}[L_p]$ (nhờ tính tuyến tính của kỳ vọng). Mặt khác, hàm $f(x_1, \dots, x_m) = \max_{1 \le r \le m} x_r$ là hàm lồi (cực đại từng điểm của các hàm tuyến tính). Áp dụng bất đẳng thức Jensen đa biến:
   $$\mathbb{E}[T] = \mathbb{E}\!\left[\max_{p \in \mathcal{P}} L_p\right] \ge \max_{p \in \mathcal{P}} \mathbb{E}[L_p] = \mu_{\text{PERT}}.$$
   Vì với mọi $p \in \mathcal{P}$ ta có $T \ge L_p$ nên $\mathbb{E}[T - L_p] \ge 0$; dấu bằng $\mathbb{E}[T] = \max_p \mathbb{E}[L_p]$ xảy ra khi và chỉ khi tồn tại $p^* \in \arg\max_p \mathbb{E}[L_p]$ thỏa $\mathbb{E}[T - L_{p^*}] = 0$, tương đương $L_{p^*} = T = \max_p L_p$ hầu chắc chắn. $\blacksquare$

*(Thực nghiệm 50.000 mẫu minh họa Merge-Event Bias xem tại `docs/Phan_2_PERT_Monte_Carlo.docx` sau khi nhánh `feat/cpm-pert-crashing` được merge. Ghi chú: trong `core/pert.py`, hàm `pert_analytical` lấy `cpm.critical_paths[0]` khi có nhiều đường găng song song, còn `experiments/part2_pert_monte_carlo.py` chọn đường găng có phương sai lớn nhất.)*