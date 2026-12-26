"""Profiling script for RCPSP solver (R8)."""

from __future__ import annotations

import cProfile
import io
import pstats

from .io_psplib import generate_synthetic_rcpsp, parse_psplib_sm
from .models import RCPSPInstance
from .rcpsp import solve_rcpsp


def profile_instance(inst: RCPSPInstance) -> str:
    """Run cProfile on solve_rcpsp(method='best', use_fbi=True)."""
    pr = cProfile.Profile()
    pr.enable()
    solve_rcpsp(inst, method="best", priority_rule="LFT", use_fbi=True)
    pr.disable()

    buf = io.StringIO()
    ps = pstats.Stats(pr, stream=buf).sort_stats("cumtime")
    ps.print_stats(15)
    return buf.getvalue()


if __name__ == "__main__":
    # Thay bằng parse_psplib_sm("data/j1201_1.sm") khi chạy với bộ PSPLIB thật
    inst_120 = generate_synthetic_rcpsp(n_real_jobs=120, seed=42)
    print(profile_instance(inst_120))
