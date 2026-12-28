"""Core CPM algorithms on DAGs (T1-T3, F2, F5).

Self-implemented in O(|J| + |A|) using Kahn's topological sort and
dynamic programming forward/backward passes with dense integer-indexed
arrays (R8 optimization). Zero external solver dependencies.
"""

from __future__ import annotations

import math
from collections import deque
from typing import Optional

from .models import CPMResult, PrecedenceEdge, Project, TaskSchedule
from .validators import ValidationError, validate_project

EPS = 1e-9


def find_cycle(task_ids: list[int], edges: list[PrecedenceEdge]) -> Optional[list[int]]:
    """Find a directed cycle using iterative 3-color DFS. Returns None if DAG."""
    n = len(task_ids)
    if n == 0:
        return None
    id_to_idx = {tid: i for i, tid in enumerate(task_ids)}
    adj: list[list[int]] = [[] for _ in range(n)]
    for e in edges:
        iu = id_to_idx.get(e.u)
        iv = id_to_idx.get(e.v)
        if iu is not None and iv is not None:
            adj[iu].append(iv)

    color = [0] * n  # 0=white, 1=gray, 2=black
    parent = [-1] * n

    for start in range(n):
        if color[start] != 0:
            continue
        stack: list[tuple[int, int]] = [(start, 0)]
        color[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj[u]
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                cv = color[v]
                if cv == 1:
                    cycle = [task_ids[v]]
                    cur = u
                    while cur != -1 and cur != v:
                        cycle.append(task_ids[cur])
                        cur = parent[cur]
                    cycle.append(task_ids[v])
                    cycle.reverse()
                    return cycle
                if cv == 0:
                    parent[v] = u
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return None


def topological_sort(task_ids: list[int], edges: list[PrecedenceEdge]) -> list[int]:
    """Kahn's O(|J| + |A|) topological sort. Raises ValueError on cycle."""
    n = len(task_ids)
    if n == 0:
        return []
    id_to_idx = {tid: i for i, tid in enumerate(task_ids)}
    adj: list[list[int]] = [[] for _ in range(n)]
    indeg = [0] * n
    for e in edges:
        iu = id_to_idx[e.u]
        iv = id_to_idx[e.v]
        adj[iu].append(iv)
        indeg[iv] += 1

    # Stable deterministic order via ascending initial task_id
    queue = deque(sorted((i for i in range(n) if indeg[i] == 0), key=lambda i: task_ids[i]))
    order: list[int] = []
    append_order = order.append
    while queue:
        u = queue.popleft()
        append_order(task_ids[u])
        for v in adj[u]:
            nv = indeg[v] - 1
            indeg[v] = nv
            if nv == 0:
                queue.append(v)

    if len(order) != n:
        cyc = find_cycle(task_ids, edges)
        msg = "Đồ thị chứa chu trình"
        if cyc:
            msg += ": " + " -> ".join(map(str, cyc))
        raise ValueError(msg)
    return order


def solve_cpm(
    project: Project,
    *,
    max_critical_paths: int = 50,
    validate: bool = True,
    release_times: Optional[dict[int, float]] = None,
    fixed_starts: Optional[dict[int, float]] = None,
    duration_overrides: Optional[dict[int, float]] = None,
    topo_order_cache: Optional[list[int]] = None,
    default_release_time: float = 0.0,
) -> CPMResult:
    """Compute ES, EF, LS, LF, Total Float, Free Float, and critical paths (T1-T3).

    Time complexity for ES/EF/LS/LF/TF/FF: O(|J| + |A|).
    Uses dense 0..n-1 arrays and avoids redundant DFS cycle checks (Kahn detects
    cycles directly in a single pass; 3-color DFS runs only if a cycle exists).
    """
    if validate:
        # check_dag=False avoids double cycle check: Kahn's sort below detects cycles in O(|J|+|A|)
        report = validate_project(project, check_dag=False)
        if not report.valid:
            raise ValidationError(report.errors)

    tasks = project.tasks
    n = len(tasks)
    if n == 0:
        return CPMResult(
            project_duration=0.0,
            topo_order=[],
            schedules={},
            critical_tasks=[],
            critical_paths=[],
            critical_paths_truncated=False,
        )

    task_ids = [t.id for t in tasks]
    task_names = [t.name for t in tasks]
    if duration_overrides:
        durs = [duration_overrides.get(t.id, t.duration) for t in tasks]
    else:
        durs = [t.duration for t in tasks]

    # Fast path when task IDs are already dense 0..n-1
    is_dense = True
    for i, tid in enumerate(task_ids):
        if tid != i:
            is_dense = False
            break
    id_to_idx: Optional[dict[int, int]] = None if is_dense else {tid: i for i, tid in enumerate(task_ids)}

    # Build dense adjacency lists directly without edge tuple deduplication dicts.
    # Mathematically, duplicate (u, v) edges with lag1, lag2 satisfy:
    #   max(ef[u]+lag1, ef[u]+lag2) == ef[u]+max(lag1, lag2)
    #   min(ls[v]-lag1, ls[v]-lag2) == ls[v]-max(lag1, lag2)
    #   min(es[v]-lag1-ef[u], ...)  == es[v]-max(lag1, lag2)-ef[u]
    # and Kahn's in-degree decrements remain exact.
    adj_v: list[list[int]] = [[] for _ in range(n)]
    adj_lag: list[list[float]] = [[] for _ in range(n)]
    pred_u: list[list[int]] = [[] for _ in range(n)]
    pred_lag: list[list[float]] = [[] for _ in range(n)]
    indeg = [0] * n

    if is_dense:
        for e in project.edges:
            u = e.u
            v = e.v
            lag = e.lag
            adj_v[u].append(v)
            adj_lag[u].append(lag)
            pred_u[v].append(u)
            pred_lag[v].append(lag)
            indeg[v] += 1
    else:
        assert id_to_idx is not None
        for e in project.edges:
            u = id_to_idx[e.u]
            v = id_to_idx[e.v]
            lag = e.lag
            adj_v[u].append(v)
            adj_lag[u].append(lag)
            pred_u[v].append(u)
            pred_lag[v].append(lag)
            indeg[v] += 1

    # Single-pass Kahn's topological sort (or reuse validated cached order)
    if topo_order_cache is not None and len(topo_order_cache) == n:
        if is_dense:
            topo_idx = topo_order_cache
            topo_ids = topo_order_cache
        else:
            assert id_to_idx is not None
            topo_idx = [id_to_idx[tid] for tid in topo_order_cache]
            topo_ids = topo_order_cache
    else:
        if is_dense:
            queue = deque(i for i in range(n) if indeg[i] == 0)
        else:
            queue = deque(sorted((i for i in range(n) if indeg[i] == 0), key=lambda i: task_ids[i]))
        topo_idx = []
        append_idx = topo_idx.append
        while queue:
            u = queue.popleft()
            append_idx(u)
            for v in adj_v[u]:
                nv = indeg[v] - 1
                indeg[v] = nv
                if nv == 0:
                    queue.append(v)

        if len(topo_idx) != n:
            cyc = find_cycle(task_ids, project.edges)
            msg = "Đồ thị chứa chu trình (không phải DAG)"
            if cyc:
                msg += ": " + " -> ".join(map(str, cyc))
            raise ValidationError([msg])
        topo_ids = topo_idx if is_dense else [task_ids[i] for i in topo_idx]

    # Map fixed_starts / release_times to dense arrays (O(n) or O(|overrides|))
    has_fixed = bool(fixed_starts)
    fixed_arr: Optional[list[Optional[float]]] = None
    if has_fixed and fixed_starts is not None:
        fixed_arr = [None] * n
        if is_dense:
            for tid, val in fixed_starts.items():
                if 0 <= tid < n:
                    fixed_arr[tid] = val
        else:
            assert id_to_idx is not None
            for tid, val in fixed_starts.items():
                if tid in id_to_idx:
                    fixed_arr[id_to_idx[tid]] = val

    if release_times:
        rel_arr = [default_release_time] * n
        if is_dense:
            for tid, val in release_times.items():
                if 0 <= tid < n:
                    rel_arr[tid] = val
        else:
            assert id_to_idx is not None
            for tid, val in release_times.items():
                if tid in id_to_idx:
                    rel_arr[id_to_idx[tid]] = val
    else:
        rel_arr = [default_release_time] * n

    # Forward pass (T1)
    es = [0.0] * n
    ef = [0.0] * n
    T = 0.0
    for u in topo_idx:
        fv = fixed_arr[u] if fixed_arr is not None else None
        if fv is not None:
            es_u = fv
        else:
            es_u = rel_arr[u]
            pu = pred_u[u]
            if pu:
                pl = pred_lag[u]
                for idx_p in range(len(pu)):
                    cand = ef[pu[idx_p]] + pl[idx_p]
                    if cand > es_u:
                        es_u = cand
        es[u] = es_u
        ef_u = es_u + durs[u]
        ef[u] = ef_u
        if ef_u > T:
            T = ef_u

    # Backward pass (T1)
    ls = [0.0] * n
    lf = [0.0] * n
    for u in reversed(topo_idx):
        fv = fixed_arr[u] if fixed_arr is not None else None
        if fv is not None:
            ls_u = fv
            ls[u] = ls_u
            lf[u] = ls_u + durs[u]
        else:
            av = adj_v[u]
            if not av:
                lf_u = T
            else:
                al = adj_lag[u]
                lf_u = ls[av[0]] - al[0]
                for idx_a in range(1, len(av)):
                    cand = ls[av[idx_a]] - al[idx_a]
                    if cand < lf_u:
                        lf_u = cand
            lf[u] = lf_u
            ls[u] = lf_u - durs[u]

    # Build schedules, slacks, and critical flags in dense loop
    schedules: dict[int, TaskSchedule] = {}
    critical_idx: list[int] = []
    is_crit_arr = [False] * n
    eps = EPS
    ts_cls = TaskSchedule

    for u in range(n):
        du = durs[u]
        es_u = es[u]
        ef_u = ef[u]
        ls_u = ls[u]
        lf_u = lf[u]
        tf = lf_u - du - es_u
        if -eps < tf < eps:
            tf = 0.0
        av = adj_v[u]
        if not av:
            ff = T - ef_u
        else:
            al = adj_lag[u]
            ff = es[av[0]] - al[0] - ef_u
            for idx_a in range(1, len(av)):
                cand = es[av[idx_a]] - al[idx_a] - ef_u
                if cand < ff:
                    ff = cand
        if -eps < ff < eps:
            ff = 0.0
        is_crit = (-eps <= tf <= eps)
        if is_crit:
            is_crit_arr[u] = True
            critical_idx.append(u)
        tid = task_ids[u]
        schedules[tid] = ts_cls(
            id=tid,
            name=task_names[u],
            duration=du,
            es=es_u,
            ef=ef_u,
            ls=ls_u,
            lf=lf_u,
            total_float=tf,
            free_float=ff,
            is_critical=is_crit,
        )

    critical_tasks = critical_idx if is_dense else sorted(task_ids[u] for u in critical_idx)

    # Enumerate critical paths (tight edges among critical tasks) iteratively
    critical_paths: list[list[int]] = []
    truncated = False

    if max_critical_paths > 0 and critical_idx:
        crit_sources: list[int] = []
        for u in topo_idx:
            if not is_crit_arr[u]:
                continue
            if abs(es[u] - rel_arr[u]) > eps:
                continue
            pu = pred_u[u]
            pl = pred_lag[u]
            has_tight_pred = False
            for idx_p in range(len(pu)):
                p = pu[idx_p]
                if is_crit_arr[p] and abs(ef[p] + pl[idx_p] - es[u]) <= eps:
                    has_tight_pred = True
                    break
            if not has_tight_pred:
                crit_sources.append(u)

        if not crit_sources:
            for u in topo_idx:
                if is_crit_arr[u] and not pred_u[u]:
                    crit_sources.append(u)

        # Build tight adjacency lazily only for critical nodes (deduplicated)
        crit_adj: dict[int, list[int]] = {}
        for u in critical_idx:
            av = adj_v[u]
            al = adj_lag[u]
            ef_u = ef[u]
            nxts: list[int] = []
            seen_v: set[int] = set()
            for idx_a in range(len(av)):
                v = av[idx_a]
                if is_crit_arr[v] and v not in seen_v and abs(ef_u + al[idx_a] - es[v]) <= eps:
                    seen_v.add(v)
                    nxts.append(v)
            crit_adj[u] = nxts

        for src in crit_sources:
            if len(critical_paths) >= max_critical_paths:
                truncated = True
                break
            stack_cp: list[tuple[int, list[int]]] = [(src, [task_ids[src]])]
            while stack_cp:
                node, path = stack_cp.pop()
                nexts = crit_adj[node]
                if not nexts:
                    if abs(ef[node] - T) <= eps:
                        critical_paths.append(path)
                        if len(critical_paths) >= max_critical_paths:
                            truncated = True
                            break
                else:
                    for nxt in reversed(nexts):
                        stack_cp.append((nxt, path + [task_ids[nxt]]))

    return CPMResult(
        project_duration=T,
        topo_order=topo_ids,
        schedules=schedules,
        critical_tasks=critical_tasks,
        critical_paths=critical_paths,
        critical_paths_truncated=truncated,
    )


def update_progress(
    project: Project,
    status_date: float,
    completed_tasks: dict[int, tuple[float, float]] | None = None,
    in_progress_remaining: dict[int, float] | None = None,
    *,
    max_critical_paths: int = 50,
    baseline_duration: Optional[float] = None,
    topo_order_cache: Optional[list[int]] = None,
) -> CPMResult:
    """F5: Update project schedule given actual progress at `status_date`.

    Args:
        project: Baseline project definition.
        status_date: Current reporting time (>= 0).
        completed_tasks: {task_id: (actual_start, actual_duration)}.
        in_progress_remaining: {task_id: remaining_duration} (starts at status_date).
        baseline_duration: Optional precomputed baseline makespan to skip recomputation.
        topo_order_cache: Optional precomputed topological order to skip Kahn's pass.
    """
    completed = completed_tasks or {}
    in_prog = in_progress_remaining or {}

    if not math.isfinite(status_date) or status_date < 0:
        raise ValidationError([f"Ngày cập nhật tiến độ (status_date) phải hữu hạn và >= 0, nhận {status_date}."])
    valid_ids = {t.id for t in project.tasks}
    bad_completed = sorted(tid for tid in completed if tid not in valid_ids)
    bad_in_prog = sorted(tid for tid in in_prog if tid not in valid_ids)
    prog_errors: list[str] = []
    if bad_completed:
        prog_errors.append(f"completed_tasks chứa mã công việc không tồn tại: {bad_completed}.")
    if bad_in_prog:
        prog_errors.append(f"in_progress_remaining chứa mã công việc không tồn tại: {bad_in_prog}.")
    for tid, (a_start, a_dur) in completed.items():
        if not (math.isfinite(a_start) and math.isfinite(a_dur)) or a_start < 0 or a_dur < 0:
            prog_errors.append(
                f"Công việc {tid}: thời điểm bắt đầu/thời lượng thực tế phải hữu hạn và >= 0 (nhận {a_start}, {a_dur})."
            )
    for tid, rem in in_prog.items():
        if not math.isfinite(rem) or rem < 0:
            prog_errors.append(
                f"Công việc {tid}: thời gian còn lại phải hữu hạn và >= 0 (nhận {rem})."
            )
    if prog_errors:
        raise ValidationError(prog_errors)

    if baseline_duration is None or topo_order_cache is None:
        baseline = solve_cpm(project, max_critical_paths=0, validate=True)
        base_T = baseline.project_duration if baseline_duration is None else baseline_duration
        cached_topo = baseline.topo_order if topo_order_cache is None else topo_order_cache
    else:
        base_T = baseline_duration
        cached_topo = topo_order_cache

    duration_overrides: dict[int, float] = {}
    fixed_starts: dict[int, float] = {}
    for tid, (a_start, a_dur) in completed.items():
        duration_overrides[tid] = float(a_dur)
        fixed_starts[tid] = float(a_start)
    for tid, rem in in_prog.items():
        duration_overrides[tid] = max(0.0, float(rem))

    res = solve_cpm(
        project,
        max_critical_paths=max_critical_paths,
        validate=False,
        default_release_time=status_date,
        fixed_starts=fixed_starts,
        duration_overrides=duration_overrides,
        topo_order_cache=cached_topo,
    )
    res.status_date = status_date
    res.baseline_duration = base_T
    res.delta_duration = res.project_duration - base_T
    return res