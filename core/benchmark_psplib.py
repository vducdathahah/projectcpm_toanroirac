"""PSPLIB (J30, J120) benchmark comparing SGS/FBI vs OR-Tools CP-SAT.

Uses core.io_psplib.parse_psplib_sm / generate_synthetic_rcpsp and
core.rcpsp.solve_rcpsp directly. Fixed default seed = 42 per conventions.md.
"""

from __future__ import annotations

import time
from typing import Any

from .io_psplib import generate_synthetic_rcpsp, parse_psplib_sm
from .models import RCPSPInstance
from .rcpsp import solve_rcpsp


def solve_ortools_cpsat(
    inst: RCPSPInstance,
    time_limit_sec: float = 10.0,
) -> tuple[int, float]:
    """Compare against OR-Tools CP-SAT solver (optional dependency)."""
    from ortools.sat.python import cp_model  # type: ignore[import-not-found]

    model: Any = cp_model.CpModel()
    horizon = inst.horizon if inst.horizon > 0 else sum(inst.durations)
    starts = [model.NewIntVar(0, horizon, f"s_{j}") for j in range(inst.num_jobs)]
    ends = [model.NewIntVar(0, horizon, f"e_{j}") for j in range(inst.num_jobs)]
    intervals = [
        model.NewIntervalVar(starts[j], inst.durations[j], ends[j], f"i_{j}")
        for j in range(inst.num_jobs)
    ]

    for u in range(inst.num_jobs):
        for v in inst.successors[u]:
            model.Add(starts[v] >= ends[u])

    for k in range(len(inst.capacities)):
        model.AddCumulative(
            intervals,
            [inst.demands[j][k] for j in range(inst.num_jobs)],
            inst.capacities[k],
        )

    model.Minimize(starts[-1])
    solver: Any = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return int(solver.ObjectiveValue()), elapsed_ms
    return -1, elapsed_ms


def run_benchmark(
    inst: RCPSPInstance,
    *,
    use_ortools: bool = True,
    time_limit_sec: float = 10.0,
) -> dict[str, Any]:
    """Benchmark SSGS, PSGS, BEST+FBI on a single RCPSPInstance."""
    r_ssgs = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=False)
    r_ssgs_fbi = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=True)
    r_psgs_fbi = solve_rcpsp(inst, method="parallel", priority_rule="LFT", use_fbi=True)
    r_best = solve_rcpsp(inst, method="best", priority_rule="LFT", use_fbi=True)

    summary: dict[str, Any] = {
        "instance": inst.name,
        "num_jobs": inst.num_jobs,
        "best_lb": r_best.best_lower_bound,
        "ssgs_lft": (r_ssgs.makespan, r_ssgs.gap_to_lb_pct, r_ssgs.runtime_ms),
        "ssgs_lft_fbi": (r_ssgs_fbi.makespan, r_ssgs_fbi.gap_to_lb_pct, r_ssgs_fbi.runtime_ms),
        "psgs_lft_fbi": (r_psgs_fbi.makespan, r_psgs_fbi.gap_to_lb_pct, r_psgs_fbi.runtime_ms),
        "best_fbi": (r_best.makespan, r_best.gap_to_lb_pct, r_best.runtime_ms),
    }

    if use_ortools:
        ms_cp, t_cp = solve_ortools_cpsat(inst, time_limit_sec=time_limit_sec)
        summary["ortools_cpsat"] = (ms_cp, t_cp)

    return summary


def print_benchmark_report(summary: dict[str, Any]) -> None:
    print(f"Instance: {summary['instance']} (n={summary['num_jobs']}, LB={summary['best_lb']})")
    for key, label in (
        ("ssgs_lft", "SSGS-LFT    "),
        ("ssgs_lft_fbi", "SSGS-LFT+FBI"),
        ("psgs_lft_fbi", "PSGS-LFT+FBI"),
        ("best_fbi", "BEST+FBI    "),
    ):
        ms, gap, rt = summary[key]
        print(f"  {label}: MS={ms:>4} | Gap={gap:5.2f}% | Time={rt:.2f} ms")
    if "ortools_cpsat" in summary:
        ms_cp, t_cp = summary["ortools_cpsat"]
        print(f"  OR-Tools CP : MS={ms_cp:>4} | Time={t_cp:.2f} ms")


if __name__ == "__main__":
    # Thay bằng parse_psplib_sm("data/j301_1.sm") khi có file .sm thật
    sample = generate_synthetic_rcpsp(n_real_jobs=30, seed=42)
    print_benchmark_report(run_benchmark(sample, use_ortools=False))
