"""Exact Time-Cost Trade-off (Crashing) via Fulkerson's (1961) algorithm (T6, F4).

Solves the linear crashing problem:
    min  sum_j c_j * (d_max_j - d_j)
    s.t. S_{j_b} - S_{j_a} >= d_j,       d_min_j <= d_j <= d_max_j
         S_{v_a} - S_{u_b} >= 0          for all (u, v) in A
         S_sink - S_source <= T_target

Dual / Min-Cost Flow view (Fulkerson, 1961):
  Each task j is split into two events (j_a -> j_b) connected by two parallel arcs:
    - Normal arc: capacity c_j,  length d_max_j
    - Crash arc:  capacity inf,  length d_min_j
  Each precedence edge (u, v) becomes a dummy arc (u_b -> v_a) of cap inf, length 0.
  We maintain dual-feasible event times t_i and flow f on the admissible subgraph,
  alternating max-flow augmentation (Edmonds-Karp) and potential decreases on
  the min-cut complement S_bar until hitting T_min. Every breakpoint returned is
  globally optimal on the convex piecewise-linear Time-Cost Pareto frontier.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Optional

from .cpm import solve_cpm
from .models import CrashingPoint, CrashingResult, Project, Task
from .validators import ValidationError, validate_project

EPS = 1e-9
INF = 1e18


@dataclass
class _Arc:
    kind: str       # "normal" | "crash" | "dummy"
    task_id: Optional[int]
    u: int
    v: int
    cap: float
    length: float
    flow: float = 0.0


def _build_aoa_network(project: Project) -> tuple[int, int, int, list[_Arc], dict[int, tuple[int, int, Task]]]:
    """Convert Activity-on-Node project to split-node AoA network for Fulkerson."""
    tmap = project.task_map()
    tasks = list(project.tasks)
    # Assign node indices: task j -> (2*i, 2*i+1), plus super_source, super_sink
    node_pair: dict[int, tuple[int, int, Task]] = {}
    idx = 0
    for t in tasks:
        node_pair[t.id] = (idx, idx + 1, t)
        idx += 2
    super_s = idx
    super_t = idx + 1
    num_nodes = idx + 2

    arcs: list[_Arc] = []
    indeg: dict[int, int] = {t.id: 0 for t in tasks}
    outdeg: dict[int, int] = {t.id: 0 for t in tasks}

    # Gộp các cạnh trùng lặp (u, v) theo độ trễ lớn nhất (nhất quán với validators.py và solve_cpm)
    max_edge_lag: dict[tuple[int, int], float] = {}
    for e in project.edges:
        key = (e.u, e.v)
        if key not in max_edge_lag or e.lag > max_edge_lag[key]:
            max_edge_lag[key] = e.lag
    for (u_id, v_id), lag in max_edge_lag.items():
        _, ub, _ = node_pair[u_id]
        va, _, _ = node_pair[v_id]
        arcs.append(_Arc(kind="dummy", task_id=None, u=ub, v=va, cap=INF, length=lag))
        indeg[v_id] += 1
        outdeg[u_id] += 1

    # Connect sources and sinks
    for t in tasks:
        ta, tb, _ = node_pair[t.id]
        if indeg[t.id] == 0:
            arcs.append(_Arc(kind="dummy", task_id=None, u=super_s, v=ta, cap=INF, length=0.0))
        if outdeg[t.id] == 0:
            arcs.append(_Arc(kind="dummy", task_id=None, u=tb, v=super_t, cap=INF, length=0.0))

    # Parallel normal and crash arcs per task
    for t in tasks:
        ta, tb, _ = node_pair[t.id]
        d_max = t.duration
        d_min = t.eff_min_duration
        c = t.crash_cost_per_unit
        if d_max - d_min > EPS:
            # Normal arc allows crashing down to d_min at marginal cost c
            arcs.append(_Arc(kind="normal", task_id=t.id, u=ta, v=tb, cap=c, length=d_max))
        # Crash arc enforces hard lower bound d_min with infinite capacity
        arcs.append(_Arc(kind="crash", task_id=t.id, u=ta, v=tb, cap=INF, length=d_min))

    return num_nodes, super_s, super_t, arcs, node_pair


def _longest_paths_init(num_nodes: int, super_s: int, arcs: list[_Arc]) -> list[float]:
    """Initialize event times t_i = ES_i using normal/max lengths (DAG Kahn DP)."""
    # For each task, use max length across parallel arcs (d_max for normal/crash)
    adj: list[list[tuple[int, float]]] = [[] for _ in range(num_nodes)]
    indeg = [0] * num_nodes
    # Group parallel (u, v) by max length
    max_len: dict[tuple[int, int], float] = {}
    for a in arcs:
        key = (a.u, a.v)
        if key not in max_len or a.length > max_len[key]:
            max_len[key] = a.length
    for (u, v), w in max_len.items():
        adj[u].append((v, w))
        indeg[v] += 1

    q = deque(i for i in range(num_nodes) if indeg[i] == 0)
    dist = [0.0] * num_nodes
    while q:
        u = q.popleft()
        for v, w in adj[u]:
            if dist[u] + w > dist[v]:
                dist[v] = dist[u] + w
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return dist


def _edmonds_karp_admissible(
    num_nodes: int,
    super_s: int,
    super_t: int,
    arcs: list[_Arc],
    t_pot: list[float],
) -> tuple[float, set[int]]:
    """Augment flow to maximum on the zero-reduced-cost residual graph.

    An arc a=(u,v) is admissible (tight) when (t[v] - t[u]) == a.length.
    Wait: normal arcs with t[v] - t[u] < a.length are strictly crashed and
    must stay saturated at a.cap (NOT admissible!).

    Returns (current_total_flow_out_of_s, reachable_set_S).
    """
    # Tạo danh sách cung kề một lần để mỗi lượt BFS chạy O(|E|) thay vì O(|V|*|E|)
    out_arcs: list[list[int]] = [[] for _ in range(num_nodes)]
    in_arcs: list[list[int]] = [[] for _ in range(num_nodes)]
    for idx, a in enumerate(arcs):
        out_arcs[a.u].append(idx)
        in_arcs[a.v].append(idx)

    while True:
        # Build admissible residual adjacency
        parent: list[Optional[tuple[int, int, int, float]]] = [None] * num_nodes
        # parent[v] = (prev_node, arc_idx, direction (+1 fwd / -1 bwd), res_cap)
        visited = [False] * num_nodes
        visited[super_s] = True
        q = deque([super_s])

        while q and not visited[super_t]:
            u = q.popleft()
            tu = t_pot[u]
            for idx in out_arcs[u]:
                a = arcs[idx]
                if not visited[a.v] and abs((t_pot[a.v] - tu) - a.length) <= EPS:
                    rem = a.cap - a.flow
                    if rem > EPS:
                        visited[a.v] = True
                        parent[a.v] = (u, idx, 1, rem)
                        q.append(a.v)
            for idx in in_arcs[u]:
                a = arcs[idx]
                if not visited[a.u] and abs((tu - t_pot[a.u]) - a.length) <= EPS:
                    if a.flow > EPS:
                        visited[a.u] = True
                        parent[a.u] = (u, idx, -1, a.flow)
                        q.append(a.u)

        if not visited[super_t]:
            S = {i for i in range(num_nodes) if visited[i]}
            # Total flow leaving super_s
            total_flow = sum(a.flow for a in arcs if a.u == super_s) - sum(
                a.flow for a in arcs if a.v == super_s
            )
            return total_flow, S

        # Find bottleneck capacity along augmenting path
        bottleneck = INF
        cur = super_t
        while cur != super_s:
            info = parent[cur]
            assert info is not None
            prev, _, _, rem = info
            if rem < bottleneck:
                bottleneck = rem
            cur = prev

        if bottleneck >= INF / 2:
            # Unbounded flow => cannot crash further (hit minimum duration cut!)
            return INF, {super_s}

        # Augment
        cur = super_t
        while cur != super_s:
            info = parent[cur]
            assert info is not None
            prev, arc_idx, direction, _ = info
            arcs[arc_idx].flow += direction * bottleneck
            cur = prev


def _snapshot_point(
    duration: float,
    cost: float,
    slope: float,
    node_pair: dict[int, tuple[int, int, Task]],
    t_pot: list[float],
    cut_tasks: list[int],
) -> CrashingPoint:
    task_durs: dict[int, float] = {}
    crashed: dict[int, float] = {}
    for tid, (ta, tb, task) in node_pair.items():
        raw = t_pot[tb] - t_pot[ta]
        d_eff = max(task.eff_min_duration, min(task.duration, raw))
        if abs(d_eff - round(d_eff)) < EPS:
            d_eff = float(round(d_eff))
        amt = max(0.0, task.duration - d_eff)
        if amt < EPS:
            amt = 0.0
        task_durs[tid] = d_eff
        if amt > EPS:
            crashed[tid] = amt
    return CrashingPoint(
        duration=duration,
        total_crash_cost=cost,
        marginal_slope=slope,
        task_durations=task_durs,
        crashed_amounts=crashed,
        critical_cut_tasks=sorted(set(cut_tasks)),
    )


def solve_crashing_fulkerson(
    project: Project,
    target_duration: Optional[float] = None,
    *,
    max_iterations: int = 10000,
    validate: bool = True,
) -> CrashingResult:
    """Compute the exact optimal Time-Cost trade-off curve using Fulkerson (1961).

    If `target_duration` is given, also interpolates the exact optimal crashing
    schedule at that duration in `target_point`.
    """
    if target_duration is not None and (not math.isfinite(target_duration) or target_duration < 0):
        raise ValidationError([f"target_duration phải hữu hạn và >= 0, nhận {target_duration}."])
    if validate:
        report = validate_project(project, require_crashing=True, check_dag=True)
        if not report.valid:
            raise ValidationError(report.errors)

    # Check normal duration and min duration via CPM
    normal_cpm = solve_cpm(project, max_critical_paths=0, validate=False)
    normal_T = normal_cpm.project_duration
    min_tasks = [
        Task(id=t.id, name=t.name, duration=t.eff_min_duration) for t in project.tasks
    ]
    min_cpm = solve_cpm(Project(name="min", tasks=min_tasks, edges=project.edges), max_critical_paths=0, validate=False)
    min_T = min_cpm.project_duration

    num_nodes, super_s, super_t, arcs, node_pair = _build_aoa_network(project)
    t_pot = _longest_paths_init(num_nodes, super_s, arcs)

    cost = 0.0
    points: list[CrashingPoint] = []
    # Initial point (slope will be filled on first cut)
    points.append(_snapshot_point(normal_T, 0.0, 0.0, node_pair, t_pot, []))

    for _ in range(max_iterations):
        cur_T = t_pot[super_t] - t_pot[super_s]
        if cur_T <= min_T + EPS:
            break

        # Step 1: Max flow on zero-reduced-cost admissible graph
        flow_val, S = _edmonds_karp_admissible(num_nodes, super_s, super_t, arcs, t_pot)
        if flow_val >= INF / 2 or super_t in S:
            break

        # Identify min-cut tasks (normal arcs crossing S -> S_bar that are tight or crashed)
        cut_tasks: list[int] = []
        cut_slope = 0.0
        for a in arcs:
            if a.kind == "normal":
                diff = t_pot[a.v] - t_pot[a.u]
                if a.u in S and a.v not in S and diff <= a.length + EPS:
                    if a.task_id is not None:
                        cut_tasks.append(a.task_id)
                    cut_slope += a.cap
                elif a.u not in S and a.v in S and diff < a.length - EPS:
                    # Strictly crashed arc going backwards across cut gets relaxed!
                    cut_slope -= a.cap

        # Sanity: cut_slope equals dual flow value F (strong duality)
        # Step 2: Compute maximum step theta keeping dual feasibility
        theta = INF
        for a in arcs:
            diff = t_pot[a.v] - t_pot[a.u]
            if a.u in S and a.v not in S:
                slack = diff - a.length
                if slack > EPS and slack < theta:
                    theta = slack
            elif a.u not in S and a.v in S and a.kind == "normal":
                # Strictly crashed normal arc moving toward equality
                if diff < a.length - EPS:
                    gap = a.length - diff
                    if gap > EPS and gap < theta:
                        theta = gap

        if theta >= INF / 2:
            break

        # Avoid overshooting min_T by floating rounding
        if cur_T - theta < min_T:
            theta = cur_T - min_T
            if theta <= EPS:
                break

        # Update potentials for S_bar and accumulate cost
        for i in range(num_nodes):
            if i not in S:
                t_pot[i] -= theta
        cost += cut_slope * theta
        new_T = t_pot[super_t] - t_pot[super_s]

        pt = _snapshot_point(new_T, cost, cut_slope, node_pair, t_pot, cut_tasks)
        # Merge collinear points (same slope)
        if len(points) >= 2 and abs(points[-1].marginal_slope - cut_slope) <= 1e-6:
            points[-1] = pt
        else:
            if len(points) == 1 and points[0].total_crash_cost == 0.0 and points[0].marginal_slope == 0.0:
                points[0].marginal_slope = cut_slope
                points[0].critical_cut_tasks = sorted(set(cut_tasks))
            points.append(pt)

    # Interpolate target_duration if requested
    target_point: Optional[CrashingPoint] = None
    feasible_target = True
    msg = f"Rút ngắn tối đa từ {normal_T:g} xuống {min_T:g} với tổng chi phí {points[-1].total_crash_cost:g}."

    if target_duration is not None:
        if target_duration < min_T - EPS:
            feasible_target = False
            msg = (
                f"Không thể rút ngắn xuống {target_duration:g} "
                f"(thời gian ngắn nhất khả thi là {min_T:g})."
            )
        elif target_duration >= normal_T - EPS:
            target_point = points[0]
            msg = f"Mục tiêu {target_duration:g} >= thời gian bình thường {normal_T:g}; chi phí rút ngắn = 0."
        else:
            for i in range(len(points) - 1):
                p_hi = points[i]       # larger duration
                p_lo = points[i + 1]   # smaller duration
                if p_lo.duration - EPS <= target_duration <= p_hi.duration + EPS:
                    span = p_hi.duration - p_lo.duration
                    alpha = 0.0 if span <= EPS else (p_hi.duration - target_duration) / span
                    interp_cost = p_hi.total_crash_cost + alpha * (
                        p_lo.total_crash_cost - p_hi.total_crash_cost
                    )
                    interp_durs: dict[int, float] = {}
                    interp_crashed: dict[int, float] = {}
                    for t in project.tasks:
                        d_val = p_hi.task_durations[t.id] + alpha * (
                            p_lo.task_durations[t.id] - p_hi.task_durations[t.id]
                        )
                        interp_durs[t.id] = d_val
                        amt = max(0.0, t.duration - d_val)
                        if amt > EPS:
                            interp_crashed[t.id] = amt
                    target_point = CrashingPoint(
                        duration=target_duration,
                        total_crash_cost=interp_cost,
                        marginal_slope=p_lo.marginal_slope,
                        task_durations=interp_durs,
                        crashed_amounts=interp_crashed,
                        critical_cut_tasks=p_lo.critical_cut_tasks,
                    )
                    msg = f"Đạt mục tiêu {target_duration:g} với chi phí tối ưu {interp_cost:g}."
                    break

    return CrashingResult(
        normal_duration=normal_T,
        min_duration=min_T,
        points=points,
        target_point=target_point,
        feasible_target=feasible_target,
        message=msg,
    )
