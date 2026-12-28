"""Resource-Constrained Project Scheduling Problem (RCPSP) solver (T7, F6)
and Stochastic RCPSP extension (SRCPSP).

Self-implemented:
  - Priority rules: LFT, LST, EFT, EST, MTS (Most Total Successors), GRPW
  - Serial Schedule Generation Scheme (SSGS)
  - Parallel Schedule Generation Scheme (PSGS)
  - Forward-Backward Improvement (FBI, Li & Willis 1992)
  - Exact feasibility verifier (precedence + renewable resource capacity)
  - Classical lower bounds: LB_CPM and LB_res = max_k ceil(sum_j d_j*r_jk / R_k)
  - Stochastic RCPSP extension: reactive policy evaluation under Monte Carlo
    random durations (LogNormal / Beta-PERT / Triangular, fixed seed).
"""

from __future__ import annotations

import heapq
import math
import random
import time
from collections import deque
from typing import Literal, Optional

from .models import RCPSPInstance, RCPSPResult, SRCPSPResult

PriorityRule = Literal["LFT", "LST", "EFT", "EST", "MTS", "GRPW"]
SGSMethod = Literal["serial", "parallel", "best"]


def _build_predecessors(inst: RCPSPInstance) -> list[list[int]]:
    preds: list[list[int]] = [[] for _ in range(inst.num_jobs)]
    for u in range(inst.num_jobs):
        for v in inst.successors[u]:
            preds[v].append(u)
    return preds


def _topo_order(inst: RCPSPInstance, preds: list[list[int]]) -> list[int]:
    indeg = [len(preds[j]) for j in range(inst.num_jobs)]
    q = deque(j for j in range(inst.num_jobs) if indeg[j] == 0)
    order: list[int] = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in inst.successors[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    if len(order) != inst.num_jobs:
        raise ValueError("RCPSP instance contains a precedence cycle.")
    return order


def _cpm_bounds(
    inst: RCPSPInstance,
    preds: list[list[int]],
    topo: list[int],
    durations: Optional[list[int]] = None,
) -> tuple[list[int], list[int], list[int], list[int], int]:
    d = inst.durations if durations is None else durations
    n = inst.num_jobs
    es = [0] * n
    ef = [0] * n
    for j in topo:
        if preds[j]:
            es[j] = max(ef[p] for p in preds[j])
        ef[j] = es[j] + d[j]
    cpm_T = max(ef) if ef else 0
    lf = [cpm_T] * n
    ls = [0] * n
    for j in reversed(topo):
        if inst.successors[j]:
            lf[j] = min(ls[s] for s in inst.successors[j])
        ls[j] = lf[j] - d[j]
    return es, ef, ls, lf, cpm_T


def _priority_keys(
    inst: RCPSPInstance,
    rule: PriorityRule,
    preds: list[list[int]],
    topo: list[int],
) -> list[tuple[float, int]]:
    """Lower tuple value = higher scheduling priority."""
    es, ef, ls, lf, _ = _cpm_bounds(inst, preds, topo)
    n = inst.num_jobs
    if rule == "LFT":
        return [(lf[j], j) for j in range(n)]
    if rule == "LST":
        return [(ls[j], j) for j in range(n)]
    if rule == "EFT":
        return [(ef[j], j) for j in range(n)]
    if rule == "EST":
        return [(es[j], j) for j in range(n)]
    if rule == "MTS":
        # Most Total Successors (transitive closure count)
        desc: list[set[int]] = [set() for _ in range(n)]
        for j in reversed(topo):
            s = set(inst.successors[j])
            for nxt in inst.successors[j]:
                s |= desc[nxt]
            desc[j] = s
        return [(-len(desc[j]), j) for j in range(n)]
    if rule == "GRPW":
        # Greatest Rank Positional Weight (d_j + sum immediate successors d_s)
        grpw = [
            inst.durations[j] + sum(inst.durations[s] for s in inst.successors[j])
            for j in range(n)
        ]
        return [(-grpw[j], j) for j in range(n)]
    raise ValueError(f"Unknown priority rule: {rule}")


def _compute_resource_lb(inst: RCPSPInstance) -> int:
    lb = 0
    for k, cap in enumerate(inst.capacities):
        if cap > 0:
            work = sum(inst.durations[j] * inst.demands[j][k] for j in range(inst.num_jobs))
            lb = max(lb, math.ceil(work / cap))
    return lb


def serial_sgs(
    inst: RCPSPInstance,
    activity_list: list[int],
    *,
    preds: Optional[list[list[int]]] = None,
    durations: Optional[list[int]] = None,
) -> list[int]:
    """Serial Schedule Generation Scheme (SSGS).

    Duyệt công việc theo thứ tự ưu tiên `activity_list` bằng min-heap dựa trên
    vị trí ưu tiên (`pos[j]`) và bộ đếm tiền nhiệm chưa lập lịch (O((n+m) log n)
    cho bước chọn đỉnh thay vì quét tuyến tính O(n^2)). Mỗi công việc được đặt
    tại thời điểm sớm nhất khả thi thỏa thứ tự và sức chứa tài nguyên, tạo ra
    một lịch tích cực (active schedule).
    """
    n = inst.num_jobs
    K = len(inst.capacities)
    d = inst.durations if durations is None else durations
    if preds is None:
        preds = _build_predecessors(inst)
    horizon = max(sum(d) + 1, inst.horizon + 1)

    for j in range(n):
        req = inst.demands[j]
        for k in range(K):
            if req[k] > inst.capacities[k]:
                raise ValueError(
                    f"Job {j} demand R{k+1}={req[k]} exceeds capacity {inst.capacities[k]}."
                )

    pos = [n] * n
    for idx, j in enumerate(activity_list):
        pos[j] = idx

    unsched_preds = [len(preds[j]) for j in range(n)]
    elig_heap: list[tuple[int, int]] = [
        (pos[j], j) for j in range(n) if unsched_preds[j] == 0
    ]
    heapq.heapify(elig_heap)

    usage = [[0] * horizon for _ in range(K)]
    caps = inst.capacities
    demands = inst.demands
    succs = inst.successors
    starts = [-1] * n
    finishes = [-1] * n
    scheduled_count = 0

    while elig_heap:
        _, j = heapq.heappop(elig_heap)
        earliest = 0
        for p in preds[j]:
            fp = finishes[p]
            if fp > earliest:
                earliest = fp
        dj = d[j]
        if dj == 0:
            t = earliest
        else:
            req = demands[j]
            active_k = [k for k in range(K) if req[k] > 0]
            t = earliest
            placed = False
            while t + dj <= horizon:
                jump_to = -1
                for k in active_k:
                    rk = req[k]
                    cap_k = caps[k]
                    uk = usage[k]
                    # Quét ngược để nhảy xa hơn khi gặp điểm quá tải
                    for tau in range(t + dj - 1, t - 1, -1):
                        if uk[tau] + rk > cap_k:
                            cand = tau + 1
                            if cand > jump_to:
                                jump_to = cand
                            break
                if jump_to == -1:
                    placed = True
                    break
                t = jump_to
            if not placed:
                raise ValueError(f"Cannot schedule job {j} within horizon {horizon}.")
            for k in active_k:
                rk = req[k]
                uk = usage[k]
                for tau in range(t, t + dj):
                    uk[tau] += rk
        starts[j] = t
        finishes[j] = t + dj
        scheduled_count += 1
        for nxt in succs[j]:
            rem_p = unsched_preds[nxt] - 1
            unsched_preds[nxt] = rem_p
            if rem_p == 0:
                heapq.heappush(elig_heap, (pos[nxt], nxt))

    if scheduled_count != n:
        raise ValueError("RCPSP instance contains a precedence cycle.")

    return starts


def parallel_sgs(
    inst: RCPSPInstance,
    priority_keys: list[tuple[float, int]],
    *,
    preds: Optional[list[list[int]]] = None,
    durations: Optional[list[int]] = None,
) -> list[int]:
    """Parallel Schedule Generation Scheme (PSGS).

    Time-incrementing event-driven simulation advancing t_g to the next finish
    time, starting eligible activities in order of `priority_keys` while
    capacities allow. Produces a non-delay schedule.
    """
    n = inst.num_jobs
    K = len(inst.capacities)
    d = inst.durations if durations is None else durations
    if preds is None:
        preds = _build_predecessors(inst)

    starts = [-1] * n
    finishes = [-1] * n
    completed = [False] * n
    active: set[int] = set()
    scheduled_count = 0
    rem_cap = list(inst.capacities)
    t = 0

    while scheduled_count < n:
        # Complete activities finishing at or before t
        newly_done = [j for j in active if finishes[j] <= t]
        for j in newly_done:
            active.remove(j)
            completed[j] = True
            for k in range(K):
                rem_cap[k] += inst.demands[j][k]

        # Schedule zero-duration eligible tasks immediately, then positive-duration ones
        while True:
            eligible = [
                j for j in range(n)
                if starts[j] == -1 and all(completed[p] for p in preds[j])
            ]
            eligible.sort(key=lambda j: (0 if d[j] == 0 else 1, priority_keys[j]))
            started_any = False
            for j in eligible:
                if d[j] == 0:
                    starts[j] = t
                    finishes[j] = t
                    completed[j] = True
                    scheduled_count += 1
                    started_any = True
                elif all(inst.demands[j][k] <= rem_cap[k] for k in range(K)):
                    starts[j] = t
                    finishes[j] = t + d[j]
                    active.add(j)
                    scheduled_count += 1
                    for k in range(K):
                        rem_cap[k] -= inst.demands[j][k]
                    started_any = True
            if not started_any:
                break

        if scheduled_count < n:
            if not active:
                raise ValueError("Instance infeasible: activity demand exceeds capacity.")
            t = min(finishes[j] for j in active)

    return starts


def _reverse_instance(inst: RCPSPInstance) -> RCPSPInstance:
    n = inst.num_jobs
    rev_succ: list[list[int]] = [[] for _ in range(n)]
    # Map old j -> new (n - 1 - j)
    for u in range(n):
        for v in inst.successors[u]:
            rev_succ[n - 1 - v].append(n - 1 - u)
    return RCPSPInstance(
        name=inst.name + "_rev",
        num_jobs=n,
        durations=list(reversed(inst.durations)),
        successors=rev_succ,
        demands=list(reversed(inst.demands)),
        capacities=list(inst.capacities),
        horizon=inst.horizon,
    )


def apply_fbi(
    inst: RCPSPInstance,
    starts: list[int],
    *,
    preds: Optional[list[list[int]]] = None,
    max_rounds: int = 10,
) -> list[int]:
    """Forward-Backward Improvement (Li & Willis, 1992; Valls, Ballestín & Quintanilla, 2005).

    Alternates right-justifying (on reversed graph ordered by decreasing finish
    time) and left-justifying (on forward graph ordered by increasing start time)
    until makespan stops strictly improving.
    """
    n = inst.num_jobs
    if preds is None:
        preds = _build_predecessors(inst)
    rev_inst = _reverse_instance(inst)
    rev_preds = _build_predecessors(rev_inst)

    best_starts = list(starts)
    best_ms = max(best_starts[j] + inst.durations[j] for j in range(n))

    for _ in range(max_rounds):
        # Backward pass: order by decreasing finish time
        fin = [best_starts[j] + inst.durations[j] for j in range(n)]
        bwd_order_orig = sorted(range(n), key=lambda j: (-fin[j], -best_starts[j], j))
        bwd_order_rev = [n - 1 - j for j in bwd_order_orig]
        rev_starts = serial_sgs(rev_inst, bwd_order_rev, preds=rev_preds)
        rev_ms = max(rev_starts[j] + rev_inst.durations[j] for j in range(n))
        # Map back to forward starts
        bwd_starts = [rev_ms - rev_starts[n - 1 - j] - inst.durations[j] for j in range(n)]

        # Forward pass: order by increasing start time of backward schedule
        fwd_order = sorted(range(n), key=lambda j: (bwd_starts[j], bwd_starts[j] + inst.durations[j], j))
        new_starts = serial_sgs(inst, fwd_order, preds=preds)
        new_ms = max(new_starts[j] + inst.durations[j] for j in range(n))

        if new_ms < best_ms:
            best_starts = new_starts
            best_ms = new_ms
        else:
            break

    return best_starts


def build_resource_profile(inst: RCPSPInstance, starts: list[int]) -> list[list[int]]:
    n = inst.num_jobs
    K = len(inst.capacities)
    makespan = max((starts[j] + inst.durations[j] for j in range(n)), default=0)
    profile = [[0] * makespan for _ in range(K)]
    for j in range(n):
        st, fn = starts[j], starts[j] + inst.durations[j]
        for k in range(K):
            rk = inst.demands[j][k]
            if rk > 0:
                pk = profile[k]
                for t in range(st, fn):
                    pk[t] += rk
    return profile


def verify_rcpsp_feasibility(inst: RCPSPInstance, starts: list[int]) -> tuple[bool, list[str]]:
    """Verify precedence and renewable resource constraints at every time slot."""
    n = inst.num_jobs
    violations: list[str] = []
    if len(starts) != n:
        return False, [f"Length mismatch: expected {n}, got {len(starts)}."]
    for j in range(n):
        if starts[j] < 0:
            violations.append(f"Job {j} has negative start {starts[j]}.")
    for u in range(n):
        fu = starts[u] + inst.durations[u]
        for v in inst.successors[u]:
            if starts[v] < fu:
                violations.append(f"Precedence ({u}->{v}) violated: S[{v}]={starts[v]} < F[{u}]={fu}.")
    profile = build_resource_profile(inst, starts)
    for k, cap in enumerate(inst.capacities):
        for t, val in enumerate(profile[k]):
            if val > cap:
                violations.append(f"Resource R{k+1} exceeded at t={t}: {val} > {cap}.")
                break
    return (len(violations) == 0), violations


def solve_rcpsp(
    inst: RCPSPInstance,
    *,
    method: SGSMethod = "best",
    priority_rule: PriorityRule = "LFT",
    use_fbi: bool = True,
) -> RCPSPResult:
    """Solve single-mode RCPSP instance using SSGS/PSGS + optional FBI."""
    if inst.num_jobs < 1:
        raise ValueError("RCPSP instance trống (num_jobs < 1).")
    t0 = time.perf_counter()
    preds = _build_predecessors(inst)
    topo = _topo_order(inst, preds)
    _, _, _, _, cpm_lb = _cpm_bounds(inst, preds, topo)
    res_lb = _compute_resource_lb(inst)
    best_lb = max(cpm_lb, res_lb)

    if method == "best":
        candidates: list[tuple[str, PriorityRule]] = []
        for r in ("LFT", "LST", "MTS", "GRPW", "EFT", "EST"):
            candidates.append(("serial", r))
            candidates.append(("parallel", r))
    else:
        candidates = [(method, priority_rule)]

    best_ms = 10**12
    best_starts: list[int] = []
    best_method = candidates[0][0]
    best_rule: str = candidates[0][1]

    for m, r in candidates:
        keys = _priority_keys(inst, r, preds, topo)
        if m == "serial":
            act_list = sorted(range(inst.num_jobs), key=lambda j: keys[j])
            st = serial_sgs(inst, act_list, preds=preds)
        else:
            st = parallel_sgs(inst, keys, preds=preds)
        if use_fbi:
            st = apply_fbi(inst, st, preds=preds)
        ms = max(st[j] + inst.durations[j] for j in range(inst.num_jobs))
        if ms < best_ms:
            best_ms = ms
            best_starts = st
            best_method = m
            best_rule = r

    dt_ms = (time.perf_counter() - t0) * 1000.0
    finishes = [best_starts[j] + inst.durations[j] for j in range(inst.num_jobs)]
    profile = build_resource_profile(inst, best_starts)
    ok, viols = verify_rcpsp_feasibility(inst, best_starts)
    gap = 0.0 if best_lb == 0 else (best_ms - best_lb) / best_lb * 100.0

    return RCPSPResult(
        method=best_method,
        priority_rule=best_rule,
        fbi_applied=use_fbi,
        makespan=best_ms,
        cpm_lower_bound=cpm_lb,
        resource_lower_bound=res_lb,
        best_lower_bound=best_lb,
        gap_to_lb_pct=gap,
        start_times=best_starts,
        finish_times=finishes,
        resource_profile=profile,
        feasible=ok,
        violations=viols,
        runtime_ms=dt_ms,
    )


def _sample_regret_activity_list(
    inst: RCPSPInstance,
    preds_count: list[int],
    priority_vals: list[float],
    rng: random.Random,
    alpha: float = 2.0,
) -> list[int]:
    """Sinh activity list theo lấy mẫu ngẫu nhiên có trọng số regret (RBRS, Kolisch 1996).

    Đã tối ưu theo profiling (R8): bỏ generator expression trong vòng lặp,
    chuyên biệt phép bình phương khi alpha=2 và dùng swap-pop O(1) thay vì list.pop(i).
    """
    unsched_preds = preds_count.copy()
    eligible = [j for j, c in enumerate(unsched_preds) if c == 0]
    order: list[int] = []
    append_order = order.append
    succs = inst.successors
    rand = rng.random
    is_sq = alpha == 2.0
    is_lin = alpha == 1.0

    while eligible:
        m = len(eligible)
        if m == 1:
            chosen = eligible.pop()
        else:
            max_p = priority_vals[eligible[0]]
            for idx in range(1, m):
                pv = priority_vals[eligible[idx]]
                if pv > max_p:
                    max_p = pv
            base = max_p + 1.0
            weights: list[float] = [0.0] * m
            total_w = 0.0
            if is_sq:
                for idx in range(m):
                    d = base - priority_vals[eligible[idx]]
                    w = d * d
                    weights[idx] = w
                    total_w += w
            elif is_lin:
                for idx in range(m):
                    w = base - priority_vals[eligible[idx]]
                    weights[idx] = w
                    total_w += w
            else:
                for idx in range(m):
                    w = (base - priority_vals[eligible[idx]]) ** alpha
                    weights[idx] = w
                    total_w += w
            r = rand() * total_w
            acc = 0.0
            pick_idx = m - 1
            for idx in range(m):
                acc += weights[idx]
                if r <= acc:
                    pick_idx = idx
                    break
            chosen = eligible[pick_idx]
            last = eligible.pop()
            if pick_idx < m - 1:
                eligible[pick_idx] = last
        append_order(chosen)
        for nxt in succs[chosen]:
            rem = unsched_preds[nxt] - 1
            unsched_preds[nxt] = rem
            if rem == 0:
                eligible.append(nxt)
    return order


def solve_rcpsp_multipass(
    inst: RCPSPInstance,
    *,
    max_schedules: int = 5000,
    seed: int = 42,
    use_fbi: bool = True,
    alpha: float = 2.0,
) -> tuple[RCPSPResult, int]:
    """Giải RCPSP theo ngân sách đúng tối đa `max_schedules` lịch được sinh (yêu cầu N1).

    Gồm:
      - Pha 1: chạy xác định SSGS + PSGS trên 6 luật ưu tiên (LFT, LST, MTS, GRPW, EFT, EST)
        kèm cải tiến hai chiều FBI (đếm đủ cả lịch forward & backward).
      - Pha 2: lặp lấy mẫu ngẫu nhiên có trọng số regret (RBRS, Kolisch 1996) với LFT/LST/MTS
        kết hợp 1 lượt FBI (tối đa 3 lịch/ứng viên: init + backward + forward) cho tới khi
        chạm đúng giới hạn `max_schedules`.

    Trả về (best_result, schedules_generated).
    """
    if max_schedules < 1:
        raise ValueError("max_schedules phải >= 1.")
    if inst.num_jobs < 1:
        raise ValueError("RCPSP instance trống (num_jobs < 1).")

    if inst.num_jobs < 1:
        raise ValueError("RCPSP instance trống (num_jobs < 1).")
    t0 = time.perf_counter()
    preds = _build_predecessors(inst)
    topo = _topo_order(inst, preds)
    _, _, _, _, cpm_lb = _cpm_bounds(inst, preds, topo)
    res_lb = _compute_resource_lb(inst)
    best_lb = max(cpm_lb, res_lb)
    rev_inst = _reverse_instance(inst)
    rev_preds = _build_predecessors(rev_inst)
    n = inst.num_jobs
    durs = inst.durations

    best_ms = 10**12
    best_starts: list[int] = []
    best_method = "serial"
    best_rule = "LFT"
    best_fbi = False
    generated = 0

    def _eval_with_optional_fbi(
        st: list[int],
        method_tag: str,
        rule_tag: str,
    ) -> None:
        nonlocal best_ms, best_starts, best_method, best_rule, best_fbi, generated
        generated += 1
        ms = max(st[j] + durs[j] for j in range(n))
        if ms < best_ms:
            best_ms = ms
            best_starts = st
            best_method = method_tag
            best_rule = rule_tag
            best_fbi = False

        if use_fbi and generated + 2 <= max_schedules:
            # 1 vòng FBI = 1 lịch backward + 1 lịch forward = 2 lịch
            fin = [st[j] + durs[j] for j in range(n)]
            bwd_orig = sorted(range(n), key=lambda j: (-fin[j], -st[j], j))
            bwd_rev = [n - 1 - j for j in bwd_orig]
            rev_st = serial_sgs(rev_inst, bwd_rev, preds=rev_preds)
            rev_ms = max(rev_st[j] + rev_inst.durations[j] for j in range(n))
            generated += 1

            bwd_st = [rev_ms - rev_st[n - 1 - j] - durs[j] for j in range(n)]
            fwd_ord = sorted(range(n), key=lambda j: (bwd_st[j], bwd_st[j] + durs[j], j))
            fwd_st = serial_sgs(inst, fwd_ord, preds=preds)
            fwd_ms = max(fwd_st[j] + durs[j] for j in range(n))
            generated += 1

            if fwd_ms < best_ms:
                best_ms = fwd_ms
                best_starts = fwd_st
                best_method = method_tag
                best_rule = rule_tag
                best_fbi = True

    # Pha 1: các heuristic xác định
    rule_names: tuple[PriorityRule, ...] = ("LFT", "LST", "MTS", "GRPW", "EFT", "EST")
    rule_keys: dict[PriorityRule, list[tuple[float, int]]] = {
        r: _priority_keys(inst, r, preds, topo) for r in rule_names
    }
    for r in rule_names:
        if generated >= max_schedules:
            break
        keys = rule_keys[r]
        act_list = sorted(range(n), key=lambda j: keys[j])
        st_s = serial_sgs(inst, act_list, preds=preds)
        _eval_with_optional_fbi(st_s, "serial", r)
        if generated >= max_schedules:
            break
        st_p = parallel_sgs(inst, keys, preds=preds)
        _eval_with_optional_fbi(st_p, "parallel", r)

    # Pha 2: lấy mẫu ngẫu nhiên RBRS với hạt giống cố định (seed)
    preds_count = [len(preds[j]) for j in range(n)]
    rng = random.Random(seed)
    sampling_rules: tuple[PriorityRule, ...] = ("LFT", "LST", "MTS", "GRPW")
    sampling_vals: dict[PriorityRule, list[float]] = {
        r: [rule_keys[r][j][0] for j in range(n)] for r in sampling_rules
    }
    step = 0
    while generated < max_schedules:
        r = sampling_rules[step % len(sampling_rules)]
        cur_alpha = alpha if (step // len(sampling_rules)) % 2 == 0 else alpha * 0.5
        act_list = _sample_regret_activity_list(
            inst, preds_count, sampling_vals[r], rng, alpha=cur_alpha
        )
        st = serial_sgs(inst, act_list, preds=preds)
        _eval_with_optional_fbi(st, "rbrs_serial", r)
        step += 1

    dt_ms = (time.perf_counter() - t0) * 1000.0
    finishes = [best_starts[j] + durs[j] for j in range(n)]
    profile = build_resource_profile(inst, best_starts)
    ok, viols = verify_rcpsp_feasibility(inst, best_starts)
    gap = 0.0 if best_lb == 0 else (best_ms - best_lb) / best_lb * 100.0

    return (
        RCPSPResult(
            method=best_method,
            priority_rule=best_rule,
            fbi_applied=best_fbi,
            makespan=best_ms,
            cpm_lower_bound=cpm_lb,
            resource_lower_bound=res_lb,
            best_lower_bound=best_lb,
            gap_to_lb_pct=gap,
            start_times=best_starts,
            finish_times=finishes,
            resource_profile=profile,
            feasible=ok,
            violations=viols,
            runtime_ms=dt_ms,
        ),
        generated,
    )


def _simulate_priority_policy(
    inst: RCPSPInstance,
    priority_list: list[int],
    realized_durs: list[int],
    preds: list[list[int]],
) -> int:
    """Execute a reactive priority-list policy (SGS) under realized durations."""
    # Realized durations reveal dynamically; SSGS/PSGS obeys non-anticipativity
    st = parallel_sgs(
        inst,
        [(pos, j) for pos, j in sorted(enumerate(priority_list), key=lambda x: x[1])],
        preds=preds,
        durations=realized_durs,
    )
    return max(st[j] + realized_durs[j] for j in range(inst.num_jobs))


def _simulate_baseline_policy(
    inst: RCPSPInstance,
    baseline_starts: list[int],
    realized_durs: list[int],
    preds: list[list[int]],
) -> int:
    """Resource-based policy (RB-policy): release jobs only at >= baseline_starts[j]."""
    n = inst.num_jobs
    K = len(inst.capacities)
    starts = [-1] * n
    finishes = [-1] * n
    completed = [False] * n
    active: set[int] = set()
    rem_cap = list(inst.capacities)
    scheduled = 0
    order = sorted(range(n), key=lambda j: (baseline_starts[j], j))
    t = 0
    while scheduled < n:
        for j in list(active):
            if finishes[j] <= t:
                active.remove(j)
                completed[j] = True
                for k in range(K):
                    rem_cap[k] += inst.demands[j][k]
        while True:
            started_any = False
            for j in order:
                if starts[j] != -1:
                    continue
                if t < baseline_starts[j]:
                    continue
                if not all(completed[p] for p in preds[j]):
                    continue
                dj = realized_durs[j]
                if dj == 0:
                    starts[j] = t
                    finishes[j] = t
                    completed[j] = True
                    scheduled += 1
                    started_any = True
                elif all(inst.demands[j][k] <= rem_cap[k] for k in range(K)):
                    starts[j] = t
                    finishes[j] = t + dj
                    active.add(j)
                    scheduled += 1
                    for k in range(K):
                        rem_cap[k] -= inst.demands[j][k]
                    started_any = True
            if not started_any:
                break
        if scheduled < n:
            next_times = [finishes[j] for j in active]
            # Wait until next baseline release if no active job blocks
            pending_releases = [
                baseline_starts[j]
                for j in order
                if starts[j] == -1 and baseline_starts[j] > t and all(completed[p] for p in preds[j])
            ]
            cands = next_times + pending_releases
            if not cands:
                raise ValueError("Simulation deadlock in RB-policy.")
            t = min(cands)
    return max(finishes)


def solve_stochastic_rcpsp(
    inst: RCPSPInstance,
    *,
    n_scenarios: int = 300,
    cv: float = 0.25,
    distribution: Literal["triangular", "lognormal"] = "triangular",
    seed: int = 42,
) -> SRCPSPResult:
    """Extension: Stochastic RCPSP (SRCPSP) policy comparison via Monte Carlo.

    Compares three scheduling policies under random activity durations:
      1. RB_det_FBI: Resource-based policy respecting deterministic SGS+FBI baseline starts.
      2. List_LFT:   Reactive priority-list policy sorted by deterministic LFT.
      3. List_FBI:   Reactive priority-list policy sorted by deterministic SGS+FBI start order.
    """
    preds = _build_predecessors(inst)
    topo = _topo_order(inst, preds)
    det_res = solve_rcpsp(inst, method="best", use_fbi=True)
    lft_keys = _priority_keys(inst, "LFT", preds, topo)
    list_lft = sorted(range(inst.num_jobs), key=lambda j: lft_keys[j])
    list_fbi = sorted(range(inst.num_jobs), key=lambda j: (det_res.start_times[j], j))

    rng = random.Random(seed)
    results_ms: dict[str, list[float]] = {
        "RB_det_FBI": [],
        "List_LFT": [],
        "List_FBI": [],
    }

    for _ in range(n_scenarios):
        rdur = [0] * inst.num_jobs
        for j, d0 in enumerate(inst.durations):
            if d0 == 0:
                rdur[j] = 0
                continue
            if distribution == "triangular":
                low = max(1.0, d0 * (1.0 - 1.5 * cv))
                high = d0 * (1.0 + 2.0 * cv)
                rdur[j] = max(1, int(round(rng.triangular(low, high, float(d0)))))
            else:
                # Lognormal parameterized by mean = d0, std = cv * d0
                sigma2 = math.log(1.0 + cv * cv)
                mu = math.log(d0) - 0.5 * sigma2
                rdur[j] = max(1, int(round(rng.lognormvariate(mu, math.sqrt(sigma2)))))

        results_ms["RB_det_FBI"].append(
            float(_simulate_baseline_policy(inst, det_res.start_times, rdur, preds))
        )
        results_ms["List_LFT"].append(
            float(_simulate_priority_policy(inst, list_lft, rdur, preds))
        )
        results_ms["List_FBI"].append(
            float(_simulate_priority_policy(inst, list_fbi, rdur, preds))
        )

    summary: dict[str, dict[str, float]] = {}
    for pname, vals in results_ms.items():
        sv = sorted(vals)
        mean = sum(sv) / len(sv)
        var = sum((x - mean) ** 2 for x in sv) / max(1, len(sv) - 1)
        p90 = sv[min(len(sv) - 1, int(0.9 * len(sv)))]
        summary[pname] = {
            "mean": round(mean, 2),
            "std": round(math.sqrt(var), 2),
            "p50": round(sv[len(sv) // 2], 2),
            "p90": round(p90, 2),
            "min": round(sv[0], 2),
            "max": round(sv[-1], 2),
        }

    best_policy = min(summary.keys(), key=lambda p: summary[p]["mean"])
    return SRCPSPResult(
        n_scenarios=n_scenarios,
        seed=seed,
        distribution=distribution,
        cv=cv,
        policies=summary,
        sample_makespans=results_ms,
        best_policy=best_policy,
    )
