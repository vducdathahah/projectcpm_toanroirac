# Mô hình hóa toán học (M1) và Chứng minh định lý (T1, T2)

## 1. Mô hình hóa toán học mạng công việc (M1)

### 1.1. Đồ thị công việc dạng AoN (Activity-on-Node)
Một dự án gồm $n$ công việc thật được mô hình hóa bởi đồ thị có hướng phi chu trình (**DAG**) $G = (V, E)$, trong đó:
* **Tập đỉnh $V$:** $V = \{0, 1, \dots, n, n+1\}$ với:
  * $0$ là công việc **Bắt đầu** ảo ($d_0 = 0$), không có tiền nhiệm.
  * $1, \dots, n$ là các công việc thật với thời lượng $d_j \ge 0$ (trong bản hình thức hóa Lean 4 rời rạc hóa về $d_j \in \mathbb{N}$).
  * $n+1$ là công việc **Kết thúc** ảo ($d_{n+1} = 0$), không có hậu nhiệm.
* **Tập cung $E \subseteq V \times V$:** $(u, v) \in E$ nghĩa là công việc $u$ phải hoàn thành trước khi $v$ được phép bắt đầu (quan hệ Finish-to-Start, ký hiệu `adj u v` trong Lean 4). Với mỗi đỉnh $v \in V$:
  * $\mathrm{Pred}(v) = \{u \in V \mid (u, v) \in E\}$ (đỉnh **nguồn** khi $\mathrm{Pred}(v) = \emptyset$).
  * $\mathrm{Succ}(v) = \{w \in V \mid (v, w) \in E\}$ (đỉnh **đích** khi $\mathrm{Succ}(v) = \emptyset$).
* **Điều kiện DAG (phi chu trình):** tồn tại hàm thứ tự tô-pô $\mathrm{rank}: V \to \{0, \dots, R\}$ sao cho với mọi $(u, v) \in E$, ta có $\mathrm{rank}(u) < \mathrm{rank}(v)$. (Trong mạng chuẩn một nguồn $0$ và một đích $n+1$, mọi đỉnh đều nằm trên ít nhất một đường đi từ $0$ đến $n+1$.)

### 1.2. Các đại lượng thời gian và ràng buộc lịch biểu
Với mỗi công việc $j \in V$:
* $ES_j$: thời điểm bắt đầu sớm nhất (*Earliest Start*).
* $EF_j = ES_j + d_j$: thời điểm kết thúc sớm nhất (*Earliest Finish*).
* $LF_j$: thời điểm kết thúc muộn nhất (*Latest Finish*).
* $LS_j = LF_j - d_j$: thời điểm bắt đầu muộn nhất (*Latest Start*).
* $\mathrm{slack}_j = LF_j - EF_j = LF_j - (ES_j + d_j) = LS_j - ES_j$: độ dự trữ toàn phần (*Total Float*).
* $T = \max_{j \in V} (ES_j + d_j) = \max_{j \in V} EF_j$: thời gian hoàn thành dự án.

Một lịch biểu hợp lệ phải thỏa:
1. $ES_j \ge 0$ với mọi $j \in V$.
2. Với mọi $(u, v) \in E$: $ES_u + d_u \le ES_v$ (tức $EF_u \le ES_v$) và $LF_u + d_v \le LF_v$ (tức $LF_u \le LS_v$).
3. Với mọi $j \in V$: $ES_j + d_j \le LF_j$ (tức $\mathrm{slack}_j \ge 0$) và $LF_j \le T$.

### 1.3. Công việc găng, cạnh chặt và đường đi găng chặt
* **Công việc găng (`isCritical`):** $LF_v = ES_v + d_v$ (tương đương $\mathrm{slack}_v = 0$).
* **Cạnh chặt (`isTightEdge`):** $(u, v) \in E$ và $ES_u + d_u = ES_v$ (tức $EF_u = ES_v$).
* **Đường đi $p = (v_0, v_1, \dots, v_k)$** ($k \ge 0$, $(v_i, v_{i+1}) \in E$) có tổng thời lượng:
  $$D(p) = \sum_{i=0}^{k} d_{v_i}.$$
* **Đường đi găng chặt (`TightCritPath`):** đường đi $p = (v_0, \dots, v_k)$ mà mọi đỉnh $v_i$ đều găng và mọi cạnh $(v_i, v_{i+1})$ đều chặt.

---

## 2. Định lý T1 — Tính đúng đắn của thuật toán CPM (Forward/Backward Pass)

**Thuật toán CPM:**
1. Sắp xếp tô-pô đồ thị $G$ để thu được thứ tự đỉnh tăng dần theo $\mathrm{rank}$.
2. **Lượt xuôi (*Forward pass*):** duyệt theo thứ tự tô-pô tăng dần:
   $$ES_v = \begin{cases} 0 & \text{nếu } \mathrm{Pred}(v) = \emptyset, \\ \max_{u \in \mathrm{Pred}(v)} (ES_u + d_u) & \text{nếu } \mathrm{Pred}(v) \ne \emptyset, \end{cases} \qquad EF_v = ES_v + d_v.$$
   Đặt $T = \max_{j \in V} EF_j$.
3. **Lượt ngược (*Backward pass*):** duyệt theo thứ tự tô-pô giảm dần:
   $$LF_v = \begin{cases} T & \text{nếu } \mathrm{Succ}(v) = \emptyset, \\ \min_{w \in \mathrm{Succ}(v)} (LF_w - d_w) & \text{nếu } \mathrm{Succ}(v) \ne \emptyset, \end{cases} \qquad LS_v = LF_v - d_v, \quad \mathrm{slack}_v = LF_v - EF_v.$$

**Định lý T1.** Kết quả của thuật toán CPM thỏa mãn toàn bộ các tiên đề của cấu trúc lịch biểu hợp lệ (`CPMSchedule`), đồng thời chạy trong thời gian $O(|V| + |E|)$.

**Chứng minh.**
1. **Xác định duy nhất và không vòng lặp:** Do $G$ là DAG hữu hạn nên tồn tại thứ tự tô-pô $\mathrm{rank}$ sao cho mọi $(u, v) \in E$ thỏa $\mathrm{rank}(u) < \mathrm{rank}(v)$. Khi tính $ES_v$ theo thứ tự tăng dần, mọi $u \in \mathrm{Pred}(v)$ đã có $ES_u$ xác định; khi tính $LF_v$ theo thứ tự giảm dần, mọi $w \in \mathrm{Succ}(v)$ đã có $LF_w$ xác định.
2. **Ràng buộc cạnh và tính đạt chặt:**
   * Với mọi $(u, v) \in E$, do $u \in \mathrm{Pred}(v)$ nên $ES_v = \max_{x \in \mathrm{Pred}(v)}(ES_x + d_x) \ge ES_u + d_u$. Hơn nữa, nếu $\mathrm{Pred}(v) \ne \emptyset$ hữu hạn thì tồn tại $u \in \mathrm{Pred}(v)$ đạt cực đại: $ES_u + d_u = ES_v$; ngược lại $ES_v = 0$. Đây chính là điều kiện `h_edge_es` và `h_fwd_tight`.
   * Với mọi $(u, v) \in E$, do $v \in \mathrm{Succ}(u)$ nên $LF_u = \min_{w \in \mathrm{Succ}(u)}(LF_w - d_w) \le LF_v - d_v$, tức $LF_u + d_v \le LF_v$. Nếu $\mathrm{Succ}(u) \ne \emptyset$ hữu hạn thì tồn tại $w \in \mathrm{Succ}(u)$ đạt cực tiểu: $LF_u + d_w = LF_w$; ngược lại $LF_u = T$. Đây chính là điều kiện `h_edge_lf` và `h_bwd_tight`.
3. **Đỉnh đạt cực đại $T$ (`vStar`, `h_attains_T`):** Do $V$ hữu hạn và khác rỗng, tồn tại $v^* \in V$ sao cho $ES_{v^*} + d_{v^*} = T$. (Trong mạng chuẩn có một đích $n+1$ với $d_{n+1} = 0$, ta có $T = ES_{n+1} = EF_{n+1}$.)
4. **Không vượt quá $T$ (`h_lf_le_T`) và dự trữ không âm (`h_slack_nonneg`):** Chứng minh đồng thời bằng quy nạp ngược theo $k = R - \mathrm{rank}(v)$:
   * *Trường hợp $\mathrm{Succ}(v) = \emptyset$:* $LF_v = T \le T$, và theo định nghĩa $T = \max_{j \in V}(ES_j + d_j) \ge ES_v + d_v$.
   * *Trường hợp $\mathrm{Succ}(v) \ne \emptyset$:* Theo bước (2), tồn tại $w \in \mathrm{Succ}(v)$ sao cho $LF_v + d_w = LF_w$. Do $\mathrm{rank}(w) > \mathrm{rank}(v)$, giả thiết quy nạp cho $LF_w \le T$ và $ES_w + d_w \le LF_w$.
     * Vì $d_w \ge 0$, suy ra $LF_v = LF_w - d_w \le LF_w \le T$.
     * Kết hợp `h_edge_es` ($ES_v + d_v \le ES_w$), ta có:
       $$ES_v + d_v + d_w \le ES_w + d_w \le LF_w = LF_v + d_w \implies ES_v + d_v \le LF_v.$$
5. **Độ phức tạp:** Sắp xếp tô-pô (Kahn/DFS) tốn $O(|V| + |E|)$. Lượt xuôi và lượt ngược mỗi lượt thăm mỗi đỉnh một lần và duyệt mỗi cạnh đúng một lần nên tổng thời gian là $O(|V| + |E|)$, bộ nhớ phụ $O(|V|)$. $\blacksquare$

---

## 3. Định lý T2 — Định lý đường găng (khớp 1–1 với `lean/ProjectCPM.lean`)

**Định lý T2.** Với mọi lịch biểu CPM hợp lệ trên DAG hữu hạn (`CPMSchedule`):
1. **Tồn tại (`exists_critical_path`):** Tồn tại ít nhất một đường đi găng chặt $p$ từ một công việc nguồn $u$ ($ES_u = 0$) đến một công việc đích $z$ ($LF_z = T$). (Với mạng chuẩn một nguồn ảo $0$ và một đích ảo $n+1$, ta có $u = 0, z = n+1$.)
2. **Độ dài đúng bằng $T$ (`tight_critical_path_length_eq_T`):** Mọi đường đi găng chặt $p$ từ nguồn $u$ ($ES_u = 0$) đến đích $z$ ($LF_z = T$) đều thỏa $D(p) = T$.
3. **Tính tối đại & chiều ngược (bổ sung lý thuyết):** Mọi đường đi bất kỳ $q$ từ nguồn ($ES = 0$) đến đích ($LF = T$) đều thỏa $D(q) \le T$. Ngược lại, nếu $D(q) = T$ thì $q$ bắt buộc là một đường đi găng chặt. Do đó $T$ chính là độ dài đường đi dài nhất trên DAG.

**Chứng minh.**

* **Bổ đề 1 (`vStar_critical`):** Đỉnh $v^*$ đạt $ES_{v^*} + d_{v^*} = T$ luôn găng.
  Thật vậy, từ `h_slack_nonneg` và `h_lf_le_T`:
  $$T = ES_{v^*} + d_{v^*} \le LF_{v^*} \le T \implies LF_{v^*} = ES_{v^*} + d_{v^*}.$$

* **Bổ đề 2 (`extend_backward`):** Từ mọi đỉnh găng $v$, tồn tại nguồn $u$ ($ES_u = 0$) và đường găng chặt $p_1$ từ $u$ đến $v$.
  Chứng minh bằng quy nạp theo $r$ với giả thiết $\mathrm{rank}(v) \le r$:
  * Áp dụng `h_fwd_tight` tại $v$:
    * Nếu $v$ là nguồn và $ES_v = 0$: chọn $u = v$, $p_1 = [v]$ (`single`).
    * Nếu tồn tại $u'$ với $(u', v) \in E$ và $ES_{u'} + d_{u'} = ES_v$: vì $v$ găng và `h_edge_lf`,
      $$LF_{u'} + d_v \le LF_v = ES_v + d_v = (ES_{u'} + d_{u'}) + d_v \implies LF_{u'} \le ES_{u'} + d_{u'}.$$
      Kết hợp `h_slack_nonneg` cho $u'$ suy ra $u'$ găng. Do $\mathrm{rank}(u') < \mathrm{rank}(v)$, áp dụng giả thiết quy nạp cho $u'$ rồi nối thêm cạnh chặt $(u', v)$ (`TightCritPath.append`).

* **Bổ đề 3 (`extend_forward`):** Từ mọi đỉnh găng $v$, tồn tại đích $z$ ($LF_z = T$) và đường găng chặt $p_2$ từ $v$ đến $z$.
  Chứng minh bằng quy nạp theo $k$ với giả thiết $R - \mathrm{rank}(v) \le k$:
  * Áp dụng `h_bwd_tight` tại $v$:
    * Nếu $v$ là đích và $LF_v = T$: chọn $z = v$, $p_2 = [v]$ (`single`).
    * Nếu tồn tại $w$ với $(v, w) \in E$ và $LF_v + d_w = LF_w$: từ `h_edge_es`, $v$ găng và `h_slack_nonneg` tại $w$:
      $$ES_v + d_v + d_w \le ES_w + d_w \le LF_w = LF_v + d_w = ES_v + d_v + d_w.$$
      Suy ra đồng thời $LF_w = ES_w + d_w$ ($w$ găng) và $ES_v + d_v = ES_w$ (cạnh $(v, w)$ chặt). Do $R - \mathrm{rank}(w) < R - \mathrm{rank}(v)$, áp dụng giả thiết quy nạp cho $w$ rồi ghép đỉnh $v$ vào đầu đường (`cons`).

* **Chứng minh phần (1):** Áp dụng Bổ đề 1 cho $v^*$, rồi áp dụng Bổ đề 2 và Bổ đề 3 từ $v^*$ thu được $p_1$ (từ $u$ đến $v^*$) và $p_2$ (từ $v^*$ đến $z$). Nối hai đường tại đỉnh chung $v^*$ (`TightCritPath.append`) được đường đi găng chặt $p = p_1 \mathbin{\Vert} \mathrm{tail}(p_2)$ từ $u$ đến $z$.

* **Bổ đề 4 (`tight_crit_path_telescope`):** Với mọi đường găng chặt $p$ từ $u$ đến $z$,
  $$ES_u + D(p) = ES_z + d_z.$$
  Chứng minh bằng quy nạp cấu trúc trên $p$:
  * Cơ sở $p = [v]$: $D([v]) = d_v \implies ES_v + d_v = ES_v + d_v$.
  * Bước quy nạp $p = u :: \mathrm{rest}$ với $(u, v)$ chặt ($ES_u + d_u = ES_v$):
    $$ES_u + D(u :: \mathrm{rest}) = (ES_u + d_u) + D(\mathrm{rest}) = ES_v + D(\mathrm{rest}) \stackrel{\text{IH}}{=} ES_z + d_z.$$

* **Chứng minh phần (2):** Từ Bổ đề 4, `TightCritPath.end_critical` ($z$ găng: $LF_z = ES_z + d_z$), và giả thiết $ES_u = 0, LF_z = T$:
  $$D(p) = 0 + D(p) = ES_u + D(p) = ES_z + d_z = LF_z = T.$$

* **Chứng minh phần (3):** Với đường đi bất kỳ $q = (v_0, \dots, v_k)$ có $ES_{v_0} = 0, LF_{v_k} = T$, cộng dồn bất đẳng thức `h_edge_es` ($ES_{v_i} + d_{v_i} \le ES_{v_{i+1}}$) cho $i = 0, \dots, k-1$:
  $$D(q) = ES_{v_0} + \sum_{i=0}^{k-1} d_{v_i} + d_{v_k} \le ES_{v_k} + d_{v_k} \le LF_{v_k} = T.$$
  Nếu $D(q) = T$ thì mọi bất đẳng thức ở trên đều phải xảy ra dấu bằng: suy ra mọi cạnh $(v_i, v_{i+1})$ chặt và $v_k$ găng. Quy nạp ngược từ $k$ về $0$ (dùng `h_edge_lf` và `h_slack_nonneg` tương tự Bổ đề 2) suy ra mọi $v_i$ đều găng. $\blacksquare$

### Bảng đối chiếu 1–1 giữa chứng minh tay T2 và `lean/ProjectCPM.lean`

| Khái niệm / Bước chứng minh | Định danh trong `lean/ProjectCPM.lean` |
| --- | --- |
| Lịch biểu CPM hợp lệ (đầu ra T1) | `structure CPMSchedule` |
| Công việc nguồn / đích | `isSource`, `isSink` |
| Công việc găng ($\mathrm{slack}_v = 0$) | `isCritical` |
| Cạnh chặt ($EF_u = ES_v$) | `isTightEdge` |
| Tổng thời lượng $D(p)$ | `pathDuration` |
| Đường đi găng chặt | `inductive TightCritPath` |
| Bổ đề 1: $v^*$ găng | `vStar_critical` |
| Bổ đề 2: truy ngược về nguồn | `extend_backward` |
| Bổ đề 3: truy xuôi tới đích | `extend_forward` |
| Phần (1): tồn tại đường găng chặt | `exists_critical_path` |
| Bổ đề 4: bất biến rút gọn | `tight_crit_path_telescope` |
| Phần (2): mọi đường găng chặt có độ dài $T$ | `tight_critical_path_length_eq_T` |

---

## 4. Bổ sung chuẩn hóa M1 và hệ quả tối ưu của T1

### 4.1. Quy ước nút ảo và ánh xạ mở rộng với code (`core/models.py`, API)
- **Quy ước đầu vào API:** Các payload JSON (như `/api/sample-project`) chỉ cần gửi các công việc thật $1, \dots, n$; khi chuyển về mô hình lý thuyết, RCPSP hoặc mạng Fulkerson AoA, hệ thống tự bổ sung siêu nguồn $0$ (nối tới mọi đỉnh bậc vào $0$) và siêu đích $n+1$ (nhận cạnh từ mọi đỉnh bậc ra $0$).
- **Độ trễ FS ($\ell_{uv}$):** Code `core/cpm.py` hỗ trợ độ trễ $\ell_{uv}$ trên cung $(u, v)$ (khi đó công thức là $ES_v = \max(0, \max_u (ES_u + d_u + \ell_{uv}))$, $LF_u = \min_w (LF_w - d_w - \ell_{uw})$); bản hình thức hóa `lean/ProjectCPM.lean` xét trường hợp cốt lõi $\ell_{uv} = 0$ và $d_j \in \mathbb{N}$.

| Khái niệm | Chuẩn M1 / `core/models.py` | T5 (Bellman-Ford) | PERT (Phần 2) | T6 (Fulkerson AoA) |
| --- | --- | --- | --- | --- |
| Thời lượng công việc | $d_j \ge 0$ (`duration`) | $d_i$ | $\mu_i$ | $u_{ij}$ (thường), $l_{ij}$ (cực tiểu) |
| Khởi công / Kết thúc sớm | $ES_j, EF_j$ | $ES, EF$ (từ $S_i, F_i$) | — | Thế đỉnh $t_i$ |
| Dự trữ toàn phần / tự do | $\mathrm{slack}_j$ (`total_float`), $FF_j$ (`free_float`) | $TF = LS - ES$ | $TF_i^{(k)}$ | $\Delta_{ij} - u_{ij}$ |
| Tổng thời gian dự án | $T$ | $C_{\max}$ | $T_{\text{PERT}}$, hạn $D$ | $\lambda$ |
| Ước lượng 3 điểm PERT | $a_j \le m_j \le b_j$ | — | $(a_i, m_i, b_i)$ | — |
| Thông số Crashing | $\underline{d}_j$ (`crash_duration`), $c_j$ (`crash_cost_per_unit`) | — | — | $(l_{ij}, u_{ij}, c_{ij})$ |
| Ràng buộc tổng quát / RCPSP | `FS/SS/FF/SF`, $L$ (`min_lag`), $U$ (`max_lag`); $r_{jk}, R_k$ | `FS/SS/FF/SF`, min $L$, max $U$ | — | Quy đổi AoN $\to$ AoA |

### 4.2. Hệ quả tối ưu của Định lý T1 (mọi lịch khả thi $S$)
Với mọi lịch khả thi $S$ thỏa $S_v \ge 0$ và $S_v \ge S_u + d_u + \ell_{uv}$ ($\forall (u, v) \in E$):
1. **Cực tiểu theo từng tọa độ:** Quy nạp theo thứ tự tô-pô tăng dần cho $ES_v \le S_v$ với mọi $v \in V$. Suy ra $T = \max_{j \in V} (ES_j + d_j) \le \max_{j \in V} (S_j + d_j)$ là thời gian hoàn thành nhỏ nhất có thể.
2. **Cực đại theo từng tọa độ:** Nếu thêm điều kiện hoàn thành không muộn hơn $T$ ($S_j + d_j \le T$ với mọi $j$), quy nạp ngược theo thứ tự tô-pô cho $S_u \le LS_u = LF_u - d_u$ với mọi $u \in V$. $\blacksquare$