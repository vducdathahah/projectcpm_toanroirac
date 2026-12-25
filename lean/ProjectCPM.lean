/-!
  ProjectCPM - Hình thức hóa Định lý T2 (yêu cầu M6)
  Thuần Lean 4 core (không phụ thuộc Mathlib, không sorry, không axiom tự tạo).

  Chứng minh hai phần của T2:
  1. `exists_critical_path`: Tồn tại ít nhất một đường găng chặt từ công việc
     nguồn (không có tiền nhiệm, ES = 0) đến công việc đích (không có hậu nhiệm, LF = T).
  2. `tight_critical_path_length_eq_T`: Mọi đường đi găng chặt từ nguồn (ES = 0)
     tới đích (LF = T) đều có tổng thời lượng bằng đúng T.
-/

namespace ProjectCPM

/-- Đồ thị DAG hữu hạn kèm lịch CPM hợp lệ (đầu ra của thuật toán T1). -/
structure CPMSchedule where
  adj : Nat → Nat → Prop
  dur : Nat → Nat
  es : Nat → Nat
  lf : Nat → Nat
  T : Nat
  /-- Thứ tự tô-pô làm chứng cho tính phi chu trình của DAG. -/
  rank : Nat → Nat
  maxRank : Nat
  h_rank_le : ∀ v, rank v ≤ maxRank
  h_acyclic : ∀ u v, adj u v → rank u < rank v
  /-- Dự trữ không âm: ES_v + d_v ≤ LF_v (tránh phép trừ trên Nat). -/
  h_slack_nonneg : ∀ v, es v + dur v ≤ lf v
  /-- Mọi công việc kết thúc muộn không vượt quá T. -/
  h_lf_le_T : ∀ v, lf v ≤ T
  /-- Bất đẳng thức ràng buộc thứ tự cho lượt xuôi và lượt ngược. -/
  h_edge_es : ∀ u v, adj u v → es u + dur u ≤ es v
  h_edge_lf : ∀ u v, adj u v → lf u + dur v ≤ lf v
  /-- Tối ưu lượt xuôi (T1): hoặc là đỉnh nguồn ES = 0, hoặc có tiền nhiệm u đạt chặt. -/
  h_fwd_tight : ∀ v,
    ((∀ u, ¬ adj u v) ∧ es v = 0) ∨
    ∃ u, adj u v ∧ es u + dur u = es v
  /-- Tối ưu lượt ngược (T1): hoặc là đỉnh đích LF = T, hoặc có hậu nhiệm w đạt chặt. -/
  h_bwd_tight : ∀ v,
    ((∀ w, ¬ adj v w) ∧ lf v = T) ∨
    ∃ w, adj v w ∧ lf v + dur w = lf w
  /-- Tồn tại công việc vStar đạt giá trị cực đại T = max_j (ES_j + d_j). -/
  vStar : Nat
  h_attains_T : es vStar + dur vStar = T

def isSource (s : CPMSchedule) (v : Nat) : Prop :=
  ∀ u, ¬ s.adj u v

def isSink (s : CPMSchedule) (v : Nat) : Prop :=
  ∀ w, ¬ s.adj v w

/-- Công việc găng: LF_v = ES_v + d_v (tương đương Total Float = 0). -/
def isCritical (s : CPMSchedule) (v : Nat) : Prop :=
  s.lf v = s.es v + s.dur v

/-- Cạnh chặt: EF_u = ES_v. -/
def isTightEdge (s : CPMSchedule) (u v : Nat) : Prop :=
  s.adj u v ∧ s.es u + s.dur u = s.es v

/-- Tổng thời lượng các công việc trên đường đi. -/
def pathDuration (dur : Nat → Nat) : List Nat → Nat
  | [] => 0
  | v :: vs => dur v + pathDuration dur vs

/-- Đường đi găng chặt từ u đến z: mọi đỉnh đều găng và mọi cạnh liên tiếp đều chặt. -/
inductive TightCritPath (s : CPMSchedule) : Nat → Nat → List Nat → Prop where
  | single (v : Nat) :
      isCritical s v →
      TightCritPath s v v [v]
  | cons (u v z : Nat) (rest : List Nat) :
      isCritical s u →
      isTightEdge s u v →
      TightCritPath s v z rest →
      TightCritPath s u z (u :: rest)

/-- Nối hai đường đi găng chặt chung đỉnh giữa m. -/
theorem TightCritPath.append {s : CPMSchedule} {a m b : Nat} {p q : List Nat}
    (hp : TightCritPath s a m p) (hq : TightCritPath s m b q) :
    TightCritPath s a b (p ++ q.tail) := by
  induction hp with
  | single v _ =>
    cases hq with
    | single _ hcrit =>
      simpa using TightCritPath.single v hcrit
    | cons _ v2 z2 rest hcrit hedge htail =>
      simpa using TightCritPath.cons v v2 z2 rest hcrit hedge htail
  | cons u v _ rest hcrit hedge _ ih =>
    simp only [List.cons_append]
    exact TightCritPath.cons u v b (rest ++ q.tail) hcrit hedge (ih hq)

theorem TightCritPath.end_critical {s : CPMSchedule} {u z : Nat} {p : List Nat}
    (hp : TightCritPath s u z p) : isCritical s z := by
  induction hp with
  | single v hcrit => exact hcrit
  | cons _ _ _ _ _ _ _ ih => exact ih

/-- Đỉnh vStar đạt thời gian dự án T luôn là công việc găng. -/
theorem vStar_critical (s : CPMSchedule) : isCritical s s.vStar := by
  unfold isCritical
  have h1 := s.h_slack_nonneg s.vStar
  have h2 := s.h_lf_le_T s.vStar
  have h3 := s.h_attains_T
  omega

/-- Truy ngược từ mọi công việc găng về một công việc nguồn (ES = 0). -/
theorem extend_backward (s : CPMSchedule) :
    ∀ r v, s.rank v ≤ r → isCritical s v →
      ∃ u p, isSource s u ∧ s.es u = 0 ∧ TightCritPath s u v p := by
  intro r
  induction r with
  | zero =>
    intro v hrank hcrit
    rcases s.h_fwd_tight v with ⟨hsrc, hes0⟩ | ⟨u, hadj, _⟩
    · exact ⟨v, [v], hsrc, hes0, TightCritPath.single v hcrit⟩
    · have hlt := s.h_acyclic u v hadj
      omega
  | succ r ih =>
    intro v hrank hcrit
    rcases s.h_fwd_tight v with ⟨hsrc, hes0⟩ | ⟨u, hadj, htight⟩
    · exact ⟨v, [v], hsrc, hes0, TightCritPath.single v hcrit⟩
    · have hlt := s.h_acyclic u v hadj
      have hrank_u : s.rank u ≤ r := by omega
      have hcrit_u : isCritical s u := by
        unfold isCritical at hcrit ⊢
        have hl := s.h_edge_lf u v hadj
        have hs := s.h_slack_nonneg u
        omega
      rcases ih u hrank_u hcrit_u with ⟨src, p, hsrc, hes0, hp⟩
      have hedge : isTightEdge s u v := ⟨hadj, htight⟩
      have hstep : TightCritPath s u v [u, v] :=
        TightCritPath.cons u v v [v] hcrit_u hedge (TightCritPath.single v hcrit)
      exact ⟨src, p ++ [u, v].tail, hsrc, hes0, TightCritPath.append hp hstep⟩

/-- Truy xuôi từ mọi công việc găng tới một công việc đích (LF = T). -/
theorem extend_forward (s : CPMSchedule) :
    ∀ k v, s.maxRank - s.rank v ≤ k → isCritical s v →
      ∃ z p, isSink s z ∧ s.lf z = s.T ∧ TightCritPath s v z p := by
  intro k
  induction k with
  | zero =>
    intro v hrem hcrit
    rcases s.h_bwd_tight v with ⟨hsnk, hlfT⟩ | ⟨w, hadj, _⟩
    · exact ⟨v, [v], hsnk, hlfT, TightCritPath.single v hcrit⟩
    · have hlt := s.h_acyclic v w hadj
      have hb := s.h_rank_le w
      omega
  | succ k ih =>
    intro v hrem hcrit
    rcases s.h_bwd_tight v with ⟨hsnk, hlfT⟩ | ⟨w, hadj, htight_lf⟩
    · exact ⟨v, [v], hsnk, hlfT, TightCritPath.single v hcrit⟩
    · have hlt := s.h_acyclic v w hadj
      have hb := s.h_rank_le w
      have hrem_w : s.maxRank - s.rank w ≤ k := by omega
      have hcrit_w : isCritical s w := by
        unfold isCritical at hcrit ⊢
        have he := s.h_edge_es v w hadj
        have hs := s.h_slack_nonneg w
        omega
      have htight_es : s.es v + s.dur v = s.es w := by
        unfold isCritical at hcrit hcrit_w
        have he := s.h_edge_es v w hadj
        omega
      rcases ih w hrem_w hcrit_w with ⟨z, p, hsnk, hlfT, hp⟩
      exact ⟨z, v :: p, hsnk, hlfT, TightCritPath.cons v w z p hcrit ⟨hadj, htight_es⟩ hp⟩

/-- T2 (Phần 1 — M6): Tồn tại ít nhất một đường găng chặt từ nguồn đến đích. -/
theorem exists_critical_path (s : CPMSchedule) :
    ∃ u z p, isSource s u ∧ s.es u = 0 ∧ isSink s z ∧ s.lf z = s.T ∧ TightCritPath s u z p := by
  have hcv : isCritical s s.vStar := vStar_critical s
  have hb := s.h_rank_le s.vStar
  rcases extend_backward s s.maxRank s.vStar hb hcv with ⟨u, p1, hsrc, hes0, hp1⟩
  rcases extend_forward s s.maxRank s.vStar (Nat.sub_le _ _) hcv with ⟨z, p2, hsnk, hlfT, hp2⟩
  exact ⟨u, z, p1 ++ p2.tail, hsrc, hes0, hsnk, hlfT, TightCritPath.append hp1 hp2⟩

/-- Bất biến rút gọn (telescoping) dọc theo đường đi găng chặt. -/
theorem tight_crit_path_telescope {s : CPMSchedule} {u z : Nat} {p : List Nat}
    (hp : TightCritPath s u z p) :
    s.es u + pathDuration s.dur p = s.es z + s.dur z := by
  induction hp with
  | single v _ =>
    simp [pathDuration]
  | cons u v z rest _ hedge _ ih =>
    simp only [pathDuration]
    have htight := hedge.2
    omega

/-- T2 (Phần 2): Mọi đường đi găng chặt từ nguồn (ES = 0) đến đích (LF = T)
    đều có tổng thời lượng bằng đúng T. -/
theorem tight_critical_path_length_eq_T {s : CPMSchedule} {u z : Nat} {p : List Nat}
    (hp : TightCritPath s u z p)
    (h_es0 : s.es u = 0)
    (h_lfT : s.lf z = s.T) :
    pathDuration s.dur p = s.T := by
  have htele := tight_crit_path_telescope hp
  have hcz := TightCritPath.end_critical hp
  unfold isCritical at hcz
  omega

end ProjectCPM