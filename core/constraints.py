"""Generalized precedence constraints & Bellman-Ford feasibility/cycle detection (T5).

Every constraint between tasks u and v is reduced to difference constraints
on start times S_j (with F_j = S_j + d_j):
    S_v - S_u >= w_{uv}

Conversion rules:
  FS(min=L): S_v - F_u >= L  => S_v - (S_u + d_u) >= L  => S_v - S_u >= d_u + L
  FS(max=U): S_v - F_u <= U  => S_u - S_v >= -d_u - U
  SS(min=L): S_v - S_u >= L  => S_v - S_u >= L
  SS(max=U): S_v - S_u <= U  => S_u - S_v >= -U
  FF(min=L): F_v - F_u >= L  => S_v - S_u >= d_u - d_v + L
  FF(max=U): F_v - F_u <= U  => S_u - S_v >= d_v - d_u - U
  SF(min=L): F_v - S_u >= L  => S_v - S_u >= L - d_v
  SF(max=U): F_v - S_u <= U  => S_u - S_v >= d_v - U

Feasibility Theorem (T5):
  The system has a feasible schedule (with S_j >= 0) iff the constraint graph
  contains NO positive-length directed cycle. Detected and extracted in
  O(|J| * |E|) via Bellman-Ford longest-path relaxation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .models import ConstraintResult, GeneralizedConstraint, Project, TaskSchedule
from .validators import ValidationError, validate_project

EPS = 1e-9


@dataclass(frozen=True)
class DiffEdge:
    """Represents S_v - S_u >= weight."""

    u: int
    v: int
    weight: float
    explanation: str


def compile_difference_edges(project: Project) -> list[DiffEdge]:
    """Convert standard edges + generalized constraints into S_v - S_u >= w."""
    tmap = project.task_map()
    edges: list[DiffEdge] = []

    for e in project.edges:
        du = tmap[e.u].duration
        edges.append(
            DiffEdge(
                u=e.u,
                v=e.v,
                weight=du + e.lag,
                explanation=f"FS({e.u}->{e.v}, min={e.lag}): S[{e.v}] - S[{e.u}] >= {du + e.lag:g}",
            )
        )

    for c in project.constraints:
        du = tmap[c.u].duration
        dv = tmap[c.v].duration
        tag = f" [{c.label}]" if c.label else ""
        if c.min_lag is not None:
            L = c.min_lag
            if c.rel == "FS":
                w = du + L
            elif c.rel == "SS":
                w = L
            elif c.rel == "FF":
                w = du - dv + L
            else:  # SF
                w = L - dv
            edges.append(
                DiffEdge(
                    u=c.u,
                    v=c.v,
                    weight=w,
                    explanation=f"{c.rel}_min({c.u}->{c.v}, L={L:g}){tag}: S[{c.v}] - S[{c.u}] >= {w:g}",
                )
            )
        if c.max_lag is not None:
            U = c.max_lag
            if c.rel == "FS":
                w = -du - U
            elif c.rel == "SS":
                w = -U
            elif c.rel == "FF":
                w = dv - du - U
            else:  # SF
                w = dv - U
            edges.append(
                DiffEdge(
                    u=c.v,
                    v=c.u,
                    weight=w,
                    explanation=f"{c.rel}_max({c.u}->{c.v}, U={U:g}){tag}: S[{c.u}] - S[{c.v}] >= {w:g}",
                )
            )

    return edges


def _extract_positive_cycle(
    trigger_node: int,
    parent_node: dict[int, Optional[int]],
    parent_edge: dict[int, Optional[DiffEdge]],
) -> tuple[list[int], float, list[str]]:
    """Trace back through predecessors to extract a simple positive cycle."""
    # Walk back |V| steps guaranteed to land inside the cycle
    steps = len(parent_node) + 1
    x = trigger_node
    for _ in range(steps):
        px = parent_node.get(x)
        if px is None:
            break
        x = px

    # Now collect cycle nodes until returning to x
    rev_nodes: list[int] = [x]
    rev_edges: list[DiffEdge] = []
    cur = x
    seen: set[int] = {x}
    while True:
        e = parent_edge.get(cur)
        pn = parent_node.get(cur)
        if e is None or pn is None:
            break
        rev_edges.append(e)
        if pn == x:
            rev_nodes.append(x)
            break
        if pn in seen:
            # Close at the repeated node to keep it simple
            idx = rev_nodes.index(pn)
            rev_nodes = rev_nodes[idx:]
            rev_edges = rev_edges[idx:]
            rev_nodes.append(pn)
            break
        seen.add(pn)
        rev_nodes.append(pn)
        cur = pn

    rev_nodes.reverse()
    rev_edges.reverse()
    total_w = sum(e.weight for e in rev_edges)
    explanations = [e.explanation for e in rev_edges]
    return rev_nodes, total_w, explanations


def _bellman_ford_longest(
    nodes: list[int],
    edges: list[DiffEdge],
    init_dist: dict[int, float],
) -> tuple[bool, dict[int, float], list[int], float, list[str]]:
    """Run Bellman-Ford longest paths.

    Returns (feasible, dist, cycle_nodes, cycle_weight, cycle_explanations).
    """
    dist = dict(init_dist)
    parent_node: dict[int, Optional[int]] = {u: None for u in nodes}
    parent_edge: dict[int, Optional[DiffEdge]] = {u: None for u in nodes}

    n = len(nodes)
    for it in range(n):
        updated = False
        last_trigger: Optional[int] = None
        for e in edges:
            cand = dist[e.u] + e.weight
            if cand > dist[e.v] + EPS:
                dist[e.v] = cand
                parent_node[e.v] = e.u
                parent_edge[e.v] = e
                updated = True
                last_trigger = e.v
        if not updated:
            return True, dist, [], 0.0, []
        if it == n - 1 and last_trigger is not None:
            cyc_nodes, cyc_w, cyc_exp = _extract_positive_cycle(
                last_trigger, parent_node, parent_edge
            )
            return False, dist, cyc_nodes, cyc_w, cyc_exp

    return True, dist, [], 0.0, []


def solve_generalized_constraints(
    project: Project,
    *,
    validate: bool = True,
) -> ConstraintResult:
    """Solve CPM with generalized precedence constraints (FS/SS/FF/SF + max-lag).

    Returns earliest/latest schedules if feasible, or extracts the conflicting
    positive cycle with human-readable explanations if infeasible.
    """
    if validate:
        report = validate_project(project, check_dag=False)
        if not report.valid:
            raise ValidationError(report.errors)

    tmap = project.task_map()
    nodes = [t.id for t in project.tasks]
    diff_edges = compile_difference_edges(project)

    # Forward pass: S_j >= 0, S_v - S_u >= w_{uv}
    init_es = {u: 0.0 for u in nodes}
    ok, es, cyc, cyc_w, cyc_exp = _bellman_ford_longest(nodes, diff_edges, init_es)
    if not ok:
        return ConstraintResult(
            feasible=False,
            positive_cycle=cyc,
            cycle_weight=cyc_w,
            cycle_explanations=cyc_exp,
        )

    T = max(es[u] + tmap[u].duration for u in nodes) if nodes else 0.0

    # Backward pass: minimize (-S_u) subject to (-S_u) - (-S_v) >= w_{uv}
    # Equivalently, let y_u = -S_u; S_u <= T - d_u => y_u >= d_u - T.
    rev_edges = [
        DiffEdge(u=e.v, v=e.u, weight=e.weight, explanation=e.explanation)
        for e in diff_edges
    ]
    init_neg_ls = {u: tmap[u].duration - T for u in nodes}
    ok_b, neg_ls, _, _, _ = _bellman_ford_longest(nodes, rev_edges, init_neg_ls)
    if not ok_b:
        return ConstraintResult(
            feasible=False,
            positive_cycle=cyc,
            cycle_weight=cyc_w,
            cycle_explanations=["Chu trình dương phát hiện ở lượt ngược."],
        )

    ls = {u: -neg_ls[u] for u in nodes}
    schedules: dict[int, TaskSchedule] = {}
    critical_tasks: list[int] = []

    out_edges: dict[int, list[DiffEdge]] = {u: [] for u in nodes}
    for e in diff_edges:
        out_edges[e.u].append(e)

    for u in nodes:
        du = tmap[u].duration
        es_u = es[u]
        ef_u = es_u + du
        ls_u = ls[u]
        lf_u = ls_u + du
        tf = ls_u - es_u
        if abs(tf) < EPS:
            tf = 0.0
        if out_edges[u]:
            # Chặn bởi cả T - ef_u để đảm bảo 0 <= FF <= TF ngay cả khi có SS/FF/SF/max-lag
            ff = min(
                T - ef_u,
                min(es[e.v] - es_u - e.weight for e in out_edges[u]),
            )
            ff = max(0.0, ff)
        else:
            ff = max(0.0, T - ef_u)
        if abs(ff) < EPS:
            ff = 0.0
        is_crit = abs(tf) <= EPS
        if is_crit:
            critical_tasks.append(u)
        schedules[u] = TaskSchedule(
            id=u,
            name=tmap[u].name,
            duration=du,
            es=es_u,
            ef=ef_u,
            ls=ls_u,
            lf=lf_u,
            total_float=tf,
            free_float=ff,
            is_critical=is_crit,
        )

    return ConstraintResult(
        feasible=True,
        project_duration=T,
        schedules=schedules,
        critical_tasks=sorted(critical_tasks),
    )
