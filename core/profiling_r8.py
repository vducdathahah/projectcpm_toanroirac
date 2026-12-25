import cProfile
import io
import pstats
from typing import List
from core.rcpsp_solver import RCPSPInstance, serial_sgs, fbi_improve


def run_profiling(inst: RCPSPInstance, priority_list: List[int]) -> None:
    pr = cProfile.Profile()
    pr.enable()

    for _ in range(100):
        s = serial_sgs(inst, priority_list)
        _ = fbi_improve(inst, s)

    pr.disable()
    s_io = io.StringIO()
    ps = pstats.Stats(pr, stream=s_io).sort_stats('cumtime')
    ps.print_stats(10)
    print(s_io.getvalue())
