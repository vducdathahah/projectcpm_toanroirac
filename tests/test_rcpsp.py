"""Unit tests for RCPSP solver, feasibility, FBI monotonicity, and SRCPSP (T7, F6)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.io_psplib import generate_synthetic_rcpsp
from core.rcpsp import solve_rcpsp, solve_stochastic_rcpsp, verify_rcpsp_feasibility


def test_rcpsp_feasible_and_fbi_monotone() -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=20, seed=42)
    res_no_fbi = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=False)
    res_fbi = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=True)

    ok1, viols1 = verify_rcpsp_feasibility(inst, res_no_fbi.start_times)
    ok2, viols2 = verify_rcpsp_feasibility(inst, res_fbi.start_times)

    assert ok1, viols1
    assert ok2, viols2
    assert res_fbi.makespan <= res_no_fbi.makespan


def test_rcpsp_best_mode() -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=15, seed=42)
    res = solve_rcpsp(inst, method="best", use_fbi=True)
    assert res.feasible
    assert res.makespan >= res.best_lower_bound


def test_srcpsp_extension() -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=10, seed=42)
    res = solve_stochastic_rcpsp(inst, n_scenarios=20, seed=42)
    assert res.best_policy in res.policies
    assert res.policies[res.best_policy]["mean"] > 0
