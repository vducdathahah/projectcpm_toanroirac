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

    Processes activities strictly in `activity_list` order (assumed precedence-
    feasible; repairs if necessary by choosing first eligible). Places each
    activity at the earliest feasible time t respecting precedence and resource
    capacities. Produces an active schedule.
    """
    n = inst.num_jobs
    K = len(inst.capacities)
    d = inst.durations if durations is None else durations
    if preds is None:
        preds = _build_predecessors(inst)
    horizon = max(sum(d) + 1, inst.horizon + 1)

    usage = [[0] * horizon for _ in range(K)]
    starts = [-1] * n
    finishes = [-1] * n
    scheduled = [False] * n
    remaining = list(activity_list)

    while remaining:
        # Pick first eligible job in activity_list order
        chosen_idx = 0
        for idx, j in enumerate(remaining):
            if all(scheduled[p] for p in preds[j]):
                chosen_idx = idx
                break
        j = remaining.pop(chosen_idx)
        earliest = max((finishes[p] for p in preds[j]), default=0)
        dj = d[j]
        if dj == 0:
            t = earliest
        else:
            req = inst.demands[j]
            t = earliest
            while t + dj <= horizon:
                ok = True
                for k in range(K):
                    rk = req[k]
                    if rk == 0:
                        continue
                    cap_k = inst.capacities[k]
                    uk = usage[k]
                    for tau in range(t, t + dj):
                        if uk[tau] + rk > cap_k:
                            ok = False
                            t = tau + 1
                            break
                    if not ok:
                        break
                if ok:
                    break
            for k in range(K):
                rk = req[k]
                if rk == 0:
                    continue
                uk = usage[k]
                for tau in range(t, t + dj):
                    uk[tau] += rk
        starts[j] = t
        finishes[j] = t + dj
        scheduled[j] = True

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
    """Forward-Backward Improvement (Li & Willis, 1992).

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
