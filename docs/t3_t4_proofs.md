# Chứng minh các Định lý T3 và T4 — ProjectCPM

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