import time
from typing import Tuple
from ortools.sat.python import cp_model
from core.rcpsp_solver import RCPSPInstance


def solve_with_cpsat(inst: RCPSPInstance, time_limit_sec: float = 10.0) -> Tuple[int, float]:
    model = cp_model.CpModel()
    horizon = sum(inst.durations)

    starts = {}
    ends = {}
    intervals = {}

    for j in range(inst.n_jobs):
        d = inst.durations[j]
        starts[j] = model.NewIntVar(0, horizon, f'start_{j}')
        ends[j] = model.NewIntVar(0, horizon, f'end_{j}')
        intervals[j] = model.NewIntervalVar(starts[j], d, ends[j], f'interval_{j}')

    # Ràng buộc thứ tự
    for u, nbrs in inst.successors.items():
        for v in nbrs:
            model.Add(starts[v] >= ends[u])

    # Ràng buộc tài nguyên Cumulative
    for k in range(inst.n_res):
        res_intervals = [intervals[j] for j in range(inst.n_jobs) if inst.requests[j][k] > 0]
        res_demands = [inst.requests[j][k] for j in range(inst.n_jobs) if inst.requests[j][k] > 0]
        if res_intervals:
            model.AddCumulative(res_intervals, res_demands, inst.capacities[k])

    # Hàm mục tiêu: Cực tiểu hóa thời gian hoàn thành node cuối
    model.Minimize(ends[inst.n_jobs - 1])

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - t0

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return int(solver.ObjectiveValue()), elapsed
    return -1, elapsed
