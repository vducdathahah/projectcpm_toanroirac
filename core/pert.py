"""PERT analytical approximation & Monte Carlo risk simulation (T4, F3).

Implements classical three-point Beta-PERT formulas:
    mu_j    = (a_j + 4*m_j + b_j) / 6
    sigma_j = (b_j - a_j) / 6
and compares against Monte Carlo simulation (Jensen's inequality E[max] >= max E)
under Beta-PERT or Triangular distributions with a fixed deterministic seed.
"""

from __future__ import annotations

import math
import random
from typing import Literal, Optional

from .cpm import solve_cpm, topological_sort
from .models import PERTResult, PrecedenceEdge, Project, Task
from .validators import ValidationError, validate_project

EPS = 1e-9
DistType = Literal["beta_pert", "triangular"]


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _task_triples(task: Task) -> tuple[float, float, float]:
    a = task.duration if task.optimistic is None else task.optimistic
    m = task.duration if task.most_likely is None else task.most_likely
    b = task.duration if task.pessimistic is None else task.pessimistic
    return a, m, b


def pert_mean_var(a: float, m: float, b: float) -> tuple[float, float]:
    mu = (a + 4.0 * m + b) / 6.0
    sigma = (b - a) / 6.0
    return mu, sigma * sigma


def _sample_beta_pert(rng: random.Random, a: float, m: float, b: float, lam: float = 4.0) -> float:
    if b - a <= EPS:
        return a
    alpha = 1.0 + lam * (m - a) / (b - a)
    beta = 1.0 + lam * (b - m) / (b - a)
    x = rng.betavariate(alpha, beta)
    return a + x * (b - a)


def _sample_triangular(rng: random.Random, a: float, m: float, b: float) -> float:
    if b - a <= EPS:
        return a
    return rng.triangular(a, b, m)


def _percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def pert_analytical(
    project: Project,
    deadline: Optional[float] = None,
) -> tuple[float, float, list[int], Optional[float]]:
    """Return (mean, std, analytical_critical_path, prob_on_time)."""
    report = validate_project(project, require_pert=True, check_dag=True)
    if not report.valid:
        raise ValidationError(report.errors)

    mean_tasks: list[Task] = []
    var_map: dict[int, float] = {}
    for t in project.tasks:
        a, m, b = _task_triples(t)
        mu, var = pert_mean_var(a, m, b)
        var_map[t.id] = var
        mean_tasks.append(
            Task(
                id=t.id,
                name=t.name,
                duration=mu,
                optimistic=a,
                most_likely=m,
                pessimistic=b,
            )
        )

    mean_proj = Project(name=project.name, tasks=mean_tasks, edges=project.edges)
    cpm = solve_cpm(mean_proj, max_critical_paths=10, validate=False)
    cp = cpm.critical_paths[0] if cpm.critical_paths else cpm.critical_tasks
    total_var = sum(var_map[u] for u in cp)
    std = math.sqrt(total_var)
    mean = cpm.project_duration

    prob: Optional[float] = None
    if deadline is not None:
        if std <= EPS:
            prob = 1.0 if mean <= deadline + EPS else 0.0
        else:
            prob = _norm_cdf((deadline - mean) / std)

    return mean, std, cp, prob


def pert_monte_carlo(
    project: Project,
    *,
    n_samples: int = 5000,
    seed: int = 42,
    distribution: DistType = "beta_pert",
    deadline: Optional[float] = None,
    n_bins: int = 25,
) -> PERTResult:
    """Run deterministic Monte Carlo PERT simulation and compute criticality index."""
    if n_samples < 1:
        raise ValueError("n_samples phải >= 1.")
    if distribution not in ("beta_pert", "triangular"):
        raise ValueError(f"Phân phối không được hỗ trợ: {distribution}.")
    if deadline is not None and (not math.isfinite(deadline) or deadline < 0):
        raise ValueError(f"deadline phải hữu hạn và >= 0, nhận {deadline}.")

    report = validate_project(project, require_pert=True, check_dag=True)
    if not report.valid:
        raise ValidationError(report.errors)

    a_mean, a_std, a_cp, a_prob = pert_analytical(project, deadline=deadline)

    task_ids = [t.id for t in project.tasks]
    tmap = project.task_map()
    triples = {t.id: _task_triples(t) for t in project.tasks}

    # Deduplicate parallel edges by max lag
    edge_lag: dict[tuple[int, int], float] = {}
    for e in project.edges:
        k = (e.u, e.v)
        if k not in edge_lag or e.lag > edge_lag[k]:
            edge_lag[k] = e.lag
    edges = [PrecedenceEdge(u=u, v=v, lag=lag) for (u, v), lag in edge_lag.items()]

    topo = topological_sort(task_ids, edges)
    idx_of = {u: i for i, u in enumerate(topo)}
    n = len(topo)

    preds_idx: list[list[tuple[int, float]]] = [[] for _ in range(n)]
    succs_idx: list[list[tuple[int, float]]] = [[] for _ in range(n)]
    for e in edges:
        iu, iv = idx_of[e.u], idx_of[e.v]
        preds_idx[iv].append((iu, e.lag))
        succs_idx[iu].append((iv, e.lag))

    rng = random.Random(seed)
    sampler = _sample_beta_pert if distribution == "beta_pert" else _sample_triangular
    tri_list = [triples[u] for u in topo]

    samples: list[float] = [0.0] * n_samples
    crit_counts: list[int] = [0] * n
    on_time = 0

    durs = [0.0] * n
    es = [0.0] * n
    ef = [0.0] * n
    lf = [0.0] * n

    for s in range(n_samples):
        for i in range(n):
            a, m, b = tri_list[i]
            durs[i] = sampler(rng, a, m, b)

        T = 0.0
        for i in range(n):
            best = 0.0
            for p, lag in preds_idx[i]:
                val = ef[p] + lag
                if val > best:
                    best = val
            es[i] = best
            ef_i = best + durs[i]
            ef[i] = ef_i
            if ef_i > T:
                T = ef_i

        for i in range(n - 1, -1, -1):
            succ = succs_idx[i]
            if not succ:
                lf_i = T
            else:
                lf_i = min(lf[v] - durs[v] - lag for v, lag in succ)
            lf[i] = lf_i
            if (lf_i - durs[i] - es[i]) <= EPS:
                crit_counts[i] += 1

        samples[s] = T
        if deadline is not None and T <= deadline + EPS:
            on_time += 1

    mc_mean = sum(samples) / n_samples
    mc_var = sum((x - mc_mean) ** 2 for x in samples) / max(1, n_samples - 1)
    mc_std = math.sqrt(mc_var)

    sorted_samples = sorted(samples)
    mc_min = sorted_samples[0]
    mc_max = sorted_samples[-1]

    percentiles = {
        "P10": _percentile(sorted_samples, 10),
        "P50": _percentile(sorted_samples, 50),
        "P80": _percentile(sorted_samples, 80),
        "P90": _percentile(sorted_samples, 90),
        "P95": _percentile(sorted_samples, 95),
        "P99": _percentile(sorted_samples, 99),
    }

    # Build histogram
    if mc_max - mc_min <= EPS:
        bins = [mc_min, mc_max + 1.0]
        counts = [n_samples]
    else:
        width = (mc_max - mc_min) / n_bins
        bins = [mc_min + i * width for i in range(n_bins + 1)]
        counts = [0] * n_bins
        for x in samples:
            b_idx = int((x - mc_min) / width)
            if b_idx >= n_bins:
                b_idx = n_bins - 1
            counts[b_idx] += 1

    ci_map = {topo[i]: crit_counts[i] / n_samples for i in range(n)}
    mc_prob = (on_time / n_samples) if deadline is not None else None

    return PERTResult(
        distribution=distribution,
        n_samples=n_samples,
        seed=seed,
        analytical_mean=a_mean,
        analytical_std=a_std,
        analytical_cp=a_cp,
        analytical_prob_on_time=a_prob,
        mc_mean=mc_mean,
        mc_std=mc_std,
        mc_min=mc_min,
        mc_max=mc_max,
        percentiles=percentiles,
        mc_prob_on_time=mc_prob,
        deadline=deadline,
        criticality_index=ci_map,
        histogram_bins=bins,
        histogram_counts=counts,
    )
