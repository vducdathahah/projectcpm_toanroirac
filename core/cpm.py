"""Core CPM algorithms on DAGs (T1-T3, F2, F5).

Self-implemented in O(|J| + |A|) using Kahn's topological sort and
dynamic programming forward/backward passes. Zero external solver dependencies.
"""

from __future__ import annotations

from collections import deque
from typing import Optional

from .models import CPMResult, PrecedenceEdge, Project, Task, TaskSchedule
from .validators import ValidationError, validate_project

EPS = 1e-9


def find_cycle(task_ids: list[int], edges: list[PrecedenceEdge]) -> Optional[list[int]]:
    """Find a directed cycle using iterative 3-color DFS. Returns None if DAG."""
    adj: dict[int, list[int]] = {u: [] for u in task_ids}
    for e in edges:
        if e.u in adj and e.v in adj:
            adj[e.u].append(e.v)

    color: dict[int, int] = {u: 0 for u in task_ids}  # 0=white, 1=gray, 2=black
    parent: dict[int, Optional[int]] = {u: None for u in task_ids}

    for start in task_ids:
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
                if color[v] == 1:
                    cycle = [v]
                    cur: Optional[int] = u
                    while cur is not None and cur != v:
                        cycle.append(cur)
                        cur = parent[cur]
                    cycle.append(v)
                    cycle.reverse()
                    return cycle
                if color[v] == 0:
                    parent[v] = u
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2
                stack.pop()
    return None


def topological_sort(task_ids: list[int], edges: list[PrecedenceEdge]) -> list[int]:
    """Kahn's O(|J| + |A|) topological sort. Raises ValueError on cycle."""
    adj: dict[int, list[int]] = {u: [] for u in task_ids}
    indeg: dict[int, int] = {u: 0 for u in task_ids}
    for e in edges:
        adj[e.u].append(e.v)
        indeg[e.v] += 1

    # Stable deterministic order via ascending initial task_id
    queue = deque(sorted(u for u in task_ids if indeg[u] == 0))
    order: list[int] = []
    while queue:
        u = queue.popleft()
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)

    if len(order) != len(task_ids):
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
) -> CPMResult:
    """Compute ES, EF, LS, LF, Total Float, Free Float, and critical paths (T1-T3).

    Time complexity for ES/EF/LS/LF/TF/FF: O(|J| + |A|).
    """
    if validate:
        report = validate_project(project, check_dag=True)
        if not report.valid:
            raise ValidationError(report.errors)

    tmap = project.task_map()
    task_ids = [t.id for t in project.tasks]

    # Deduplicate parallel edges by keeping maximum lag
    edge_lag: dict[tuple[int, int], float] = {}
    for e in project.edges:
        key = (e.u, e.v)
        if key not in edge_lag or e.lag > edge_lag[key]:
            edge_lag[key] = e.lag
    edges = [PrecedenceEdge(u=u, v=v, lag=lag) for (u, v), lag in edge_lag.items()]

    adj: dict[int, list[tuple[int, float]]] = {u: [] for u in task_ids}
    pred: dict[int, list[tuple[int, float]]] = {u: [] for u in task_ids}
    for e in edges:
        adj[e.u].append((e.v, e.lag))
        pred[e.v].append((e.u, e.lag))

    topo = topological_sort(task_ids, edges)

    # Forward pass (T1)
    es: dict[int, float] = {}
    ef: dict[int, float] = {}
    for u in topo:
        if fixed_starts and u in fixed_starts:
            es_u = fixed_starts[u]
        else:
            base = release_times.get(u, 0.0) if release_times else 0.0
            es_u = base
            for p, lag in pred[u]:
                cand = ef[p] + lag
                if cand > es_u:
                    es_u = cand
        es[u] = es_u
        ef[u] = es_u + tmap[u].duration

    T = max(ef.values()) if ef else 0.0

    # Backward pass (T1)
    lf: dict[int, float] = {}
    ls: dict[int, float] = {}
    for u in reversed(topo):
        if fixed_starts and u in fixed_starts:
            ls[u] = fixed_starts[u]
            lf[u] = ls[u] + tmap[u].duration
        else:
            if not adj[u]:
                lf_u = T
            else:
                lf_u = min(ls[v] - lag for v, lag in adj[u])
            lf[u] = lf_u
            ls[u] = lf_u - tmap[u].duration

    # Compute slacks and critical status
    schedules: dict[int, TaskSchedule] = {}
    critical_tasks: list[int] = []
    for u in task_ids:
        tf = lf[u] - tmap[u].duration - es[u]
        if abs(tf) < EPS:
            tf = 0.0
        if not adj[u]:
            ff = T - ef[u]
        else:
            ff = min(es[v] - lag - ef[u] for v, lag in adj[u])
        if abs(ff) < EPS:
            ff = 0.0
        is_crit = abs(tf) <= EPS
        if is_crit:
            critical_tasks.append(u)
        schedules[u] = TaskSchedule(
            id=u,
            name=tmap[u].name,
            duration=tmap[u].duration,
            es=es[u],
            ef=ef[u],
            ls=ls[u],
            lf=lf[u],
            total_float=tf,
            free_float=ff,
            is_critical=is_crit,
        )

    # Enumerate critical paths (tight edges among critical tasks) from sources to sinks
    crit_set = set(critical_tasks)
    crit_sources = [
        u for u in topo
        if u in crit_set and abs(es[u] - (release_times.get(u, 0.0) if release_times else 0.0)) <= EPS
        and not any(p in crit_set and abs(ef[p] + lag - es[u]) <= EPS for p, lag in pred[u])
    ]
    # Also handle fixed-start completed tasks whose start is 0
    if not crit_sources and topo:
        crit_sources = [u for u in topo if u in crit_set and not pred[u]]

    critical_paths: list[list[int]] = []
    truncated = False

    # Iterative DFS to avoid recursion limit on huge graphs (e.g., n = 20,000)
    crit_adj: dict[int, list[int]] = {}
    for u in crit_set:
        crit_adj[u] = [
            v for v, lag in adj[u]
            if v in crit_set and abs(ef[u] + lag - es[v]) <= EPS
        ]

    if max_critical_paths > 0:
        for src in crit_sources:
            if len(critical_paths) >= max_critical_paths:
                truncated = True
                break
            stack: list[tuple[int, list[int]]] = [(src, [src])]
            while stack:
                node, path = stack.pop()
                nexts = crit_adj[node]
                if not nexts:
                    if abs(ef[node] - T) <= EPS:
                        critical_paths.append(path)
                        if len(critical_paths) >= max_critical_paths:
                            truncated = True
                            break
                else:
                    for nxt in reversed(nexts):
                        stack.append((nxt, path + [nxt]))

    return CPMResult(
        project_duration=T,
        topo_order=topo,
        schedules=schedules,
        critical_tasks=sorted(critical_tasks),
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
) -> CPMResult:
    """F5: Update project schedule given actual progress at `status_date`.

    Args:
        project: Baseline project definition.
        status_date: Current reporting time (>= 0).
        completed_tasks: {task_id: (actual_start, actual_duration)}.
        in_progress_remaining: {task_id: remaining_duration} (starts at status_date
            if actual start not completed).
    """
    baseline = solve_cpm(project, max_critical_paths=0)
    completed = completed_tasks or {}
    in_prog = in_progress_remaining or {}

    new_tasks: list[Task] = []
    release_times: dict[int, float] = {}
    fixed_starts: dict[int, float] = {}

    for t in project.tasks:
        if t.id in completed:
            a_start, a_dur = completed[t.id]
            new_tasks.append(
                Task(
                    id=t.id,
                    name=t.name,
                    duration=a_dur,
                    optimistic=t.optimistic,
                    most_likely=t.most_likely,
                    pessimistic=t.pessimistic,
                    crash_duration=t.crash_duration,
                    crash_cost_per_unit=t.crash_cost_per_unit,
                    resources=t.resources,
                )
            )
            fixed_starts[t.id] = a_start
        elif t.id in in_prog:
            rem = max(0.0, float(in_prog[t.id]))
            new_tasks.append(
                Task(
                    id=t.id,
                    name=t.name,
                    duration=rem,
                    optimistic=t.optimistic,
                    most_likely=t.most_likely,
                    pessimistic=t.pessimistic,
                    crash_duration=t.crash_duration,
                    crash_cost_per_unit=t.crash_cost_per_unit,
                    resources=t.resources,
                )
            )
            release_times[t.id] = status_date
        else:
            new_tasks.append(t)
            release_times[t.id] = status_date

    updated_project = Project(
        name=f"{project.name} (cập nhật t={status_date})",
        tasks=new_tasks,
        edges=project.edges,
        constraints=project.constraints,
        resource_capacities=project.resource_capacities,
        resource_names=project.resource_names,
    )
    res = solve_cpm(
        updated_project,
        max_critical_paths=max_critical_paths,
        release_times=release_times,
        fixed_starts=fixed_starts,
    )
    res.status_date = status_date
    res.baseline_duration = baseline.project_duration
    res.delta_duration = res.project_duration - baseline.project_duration
    return res