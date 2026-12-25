import time
import re
from ortools.sat.python import cp_model
from rcpsp_core import RCPSPInstance, serial_sgs, parallel_sgs, fbi_improve, solve_ga_fbi, random_topological_sort
import random

def parse_psplib_sm(filepath: str) -> RCPSPInstance:
    """Đọc file .sm chuẩn của PSPLIB (J30, J60, J90, J120)."""
    with open(filepath, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]

    n_jobs = 0
    n_res = 0
    for line in lines:
        if line.startswith("jobs (incl. supersource/sink ):"):
            n_jobs = int(line.split(":")[1].strip())
        elif line.startswith("- renewable"):
            n_res = int(re.findall(r"\d+", line)[0])

    # Precedence relations
    succ = [[] for _ in range(n_jobs)]
    pred = [[] for _ in range(n_jobs)]
    p_idx = next(i for i, l in enumerate(lines) if "PRECEDENCE RELATIONS" in l) + 2
    for i in range(n_jobs):
        parts = list(map(int, lines[p_idx + i].split()))
        job = parts[0] - 1
        n_succ = parts[2]
        for s in parts[3 : 3 + n_succ]:
            succ[job].append(s - 1)
            pred[s - 1].append(job)

    # Requests / durations
    r_idx = next(i for i, l in enumerate(lines) if "REQUESTS/DURATIONS" in l) + 3
    durations = [0] * n_jobs
    demands = [[0] * n_res for _ in range(n_jobs)]
    for i in range(n_jobs):
        parts = list(map(int, lines[r_idx + i].split()))
        job = parts[0] - 1
        durations[job] = parts[2]
        demands[job] = parts[3 : 3 + n_res]

    # Capacities
    c_idx = next(i for i, l in enumerate(lines) if "RESOURCEAVAILABILITIES" in l) + 2
    capacities = list(map(int, lines[c_idx].split()[:n_res]))

    return RCPSPInstance(n_jobs, n_res, capacities, durations, demands, succ, pred)


def solve_ortools_cpsat(inst: RCPSPInstance, time_limit_sec: float = 10.0) -> Tuple[int, float]:
    """Đối chứng bằng OR-Tools CP-SAT."""
    model = cp_model.CpModel()
    H = inst.horizon
    starts = [model.NewIntVar(0, H, f"s_{j}") for j in range(inst.n_jobs)]
    ends = [model.NewIntVar(0, H, f"e_{j}") for j in range(inst.n_jobs)]
    intervals = [model.NewIntervalVar(starts[j], inst.durations[j], ends[j], f"i_{j}") for j in range(inst.n_jobs)]

    for i in range(inst.n_jobs):
        for j in inst.successors[i]:
            model.Add(starts[j] >= ends[i])

    for k in range(inst.n_resources):
        model.AddCumulative(intervals, [inst.demands[j][k] for j in range(inst.n_jobs)], inst.capacities[k])

    model.Minimize(starts[-1])
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - t0
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return int(solver.ObjectiveValue()), elapsed
    return -1, elapsed


def run_benchmark(filepath: str):
    inst = parse_psplib_sm(filepath)
    rng = random.Random(42)
    topo = random_topological_sort(inst, rng)

    t0 = time.perf_counter()
    s_ssgs = serial_sgs(inst, topo)
    t_ssgs = time.perf_counter() - t0

    t0 = time.perf_counter()
    s_fbi = fbi_improve(inst, s_ssgs)
    t_fbi = time.perf_counter() - t0

    t0 = time.perf_counter()
    ms_ga, _ = solve_ga_fbi(inst, pop_size=30, generations=40)
    t_ga = time.perf_counter() - t0

    ms_cp, t_cp = solve_ortools_cpsat(inst, time_limit_sec=10.0)

    print(f"File: {filepath} (n={inst.n_jobs})")
    print(f"  SSGS       : Makespan = {s_ssgs[-1]:>4} | Time = {t_ssgs*1000:.2f} ms")
    print(f"  SSGS + FBI : Makespan = {s_fbi[-1]:>4} | Time = {(t_ssgs+t_fbi)*1000:.2f} ms")
    print(f"  GA + FBI   : Makespan = {ms_ga:>4} | Time = {t_ga*1000:.2f} ms")
    print(f"  OR-Tools   : Makespan = {ms_cp:>4} | Time = {t_cp*1000:.2f} ms")

# Ví dụ gọi khi có file PSPLIB trong thư mục data/:
# run_benchmark("data/j301_1.sm")
# run_benchmark("data/j1201_1.sm")
