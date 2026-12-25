from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import random

@dataclass
class RCPSPInstance:
    n_jobs: int                  # Tổng số job (gồm 0 là dummy start và n_jobs-1 là dummy end)
    n_resources: int
    capacities: List[int]        # [R_1, R_2, ..., R_K]
    durations: List[int]         # [d_0, d_1, ..., d_{n+1}]
    demands: List[List[int]]     # demands[j][k]
    successors: List[List[int]]  # danh sách kề
    predecessors: List[List[int]]

    @property
    def horizon(self) -> int:
        return sum(self.durations)


def check_feasible(inst: RCPSPInstance, starts: List[int]) -> bool:
    """Kiểm tra tính khả thi của lịch trình (thứ tự + tài nguyên)."""
    # 1. Precedence
    for i in range(inst.n_jobs):
        for j in inst.successors[i]:
            if starts[j] < starts[i] + inst.durations[i]:
                return False
    # 2. Resource
    makespan = starts[-1]
    for t in range(makespan):
        for k in range(inst.n_resources):
            used = sum(
                inst.demands[j][k]
                for j in range(inst.n_jobs)
                if starts[j] <= t < starts[j] + inst.durations[j]
            )
            if used > inst.capacities[k]:
                return False
    return True


def _can_schedule(res_avail: List[List[int]], demands: List[int], start: int, dur: int) -> bool:
    for t in range(start, start + dur):
        for k, req in enumerate(demands):
            if res_avail[k][t] < req:
                return False
    return True


def _consume(res_avail: List[List[int]], demands: List[int], start: int, dur: int) -> None:
    for t in range(start, start + dur):
        for k, req in enumerate(demands):
            res_avail[k][t] -= req


def serial_sgs(inst: RCPSPInstance, priority_list: List[int]) -> List[int]:
    """Serial Schedule Generation Scheme (SSGS)."""
    n, K, H = inst.n_jobs, inst.n_resources, inst.horizon
    starts = [0] * n
    scheduled = [False] * n
    res_avail = [[inst.capacities[k]] * (H + 1) for k in range(K)]

    for j in priority_list:
        dur = inst.durations[j]
        est = max((starts[p] + inst.durations[p] for p in inst.predecessors[j]), default=0)
        if dur == 0:
            starts[j] = est
        else:
            t = est
            while not _can_schedule(res_avail, inst.demands[j], t, dur):
                t += 1
            starts[j] = t
            _consume(res_avail, inst.demands[j], t, dur)
        scheduled[j] = True
    return starts


def parallel_sgs(inst: RCPSPInstance, priority_map: Dict[int, float]) -> List[int]:
    """Parallel Schedule Generation Scheme (PSGS) - ưu tiên giá trị priority_map nhỏ hơn."""
    n, K, H = inst.n_jobs, inst.n_resources, inst.horizon
    starts = [-1] * n
    finishes = [10**18] * n
    scheduled_count = 0
    res_avail = [[inst.capacities[k]] * (H + 1) for k in range(K)]
    t = 0

    while scheduled_count < n:
        # Tập công việc đủ điều kiện tại thời điểm t
        eligible = [
            j for j in range(n)
            if starts[j] == -1 and all(finishes[p] <= t for p in inst.predecessors[j])
        ]
        eligible.sort(key=lambda j: priority_map.get(j, j))

        for j in eligible:
            dur = inst.durations[j]
            if dur == 0 or _can_schedule(res_avail, inst.demands[j], t, dur):
                starts[j] = t
                finishes[j] = t + dur
                if dur > 0:
                    _consume(res_avail, inst.demands[j], t, dur)
                scheduled_count += 1

        if scheduled_count < n:
            next_t = min((f for f in finishes if f > t), default=t + 1)
            t = max(next_t, t + 1)
    return starts


def fbi_improve(inst: RCPSPInstance, starts: List[int]) -> List[int]:
    """Forward-Backward Improvement (FBI) để giảm Makespan."""
    n, K = inst.n_jobs, inst.n_resources
    best_starts = starts[:]
    best_ms = best_starts[-1]

    # --- Backward Pass (dịch phải trên đồ thị đảo) ---
    finishes = [best_starts[j] + inst.durations[j] for j in range(n)]
    order_bwd = sorted(range(n), key=lambda j: (-finishes[j], -best_starts[j]))
    res_bwd = [[inst.capacities[k]] * (best_ms + 1) for k in range(K)]
    new_starts_bwd = [0] * n

    for j in order_bwd:
        dur = inst.durations[j]
        lft = min((new_starts_bwd[s] for s in inst.successors[j]), default=best_ms)
        if dur == 0:
            new_starts_bwd[j] = lft
        else:
            t = lft - dur
            while t >= 0 and not _can_schedule(res_bwd, inst.demands[j], t, dur):
                t -= 1
            new_starts_bwd[j] = max(0, t)
            _consume(res_bwd, inst.demands[j], new_starts_bwd[j], dur)

    # --- Forward Pass (dịch trái theo thứ tự bắt đầu của Backward) ---
    order_fwd = sorted(range(n), key=lambda j: (new_starts_bwd[j], j))
    new_starts_fwd = serial_sgs(inst, order_fwd)

    if new_starts_fwd[-1] < best_ms:
        return new_starts_fwd
    return best_starts


# ================= HƯỚNG MỞ RỘNG: Genetic Algorithm + FBI =================
def random_topological_sort(inst: RCPSPInstance, rng: random.Random) -> List[int]:
    in_deg = [len(inst.predecessors[j]) for j in range(inst.n_jobs)]
    avail = [j for j in range(inst.n_jobs) if in_deg[j] == 0]
    order = []
    while avail:
        j = rng.choice(avail)
        avail.remove(j)
        order.append(j)
        for s in inst.successors[j]:
            in_deg[s] -= 1
            if in_deg[s] == 0:
                avail.append(s)
    return order


def solve_ga_fbi(inst: RCPSPInstance, pop_size: int = 30, generations: int = 40, seed: int = 42) -> Tuple[int, List[int]]:
    """Hướng mở rộng: Metaheuristic Genetic Algorithm kết hợp Serial SGS + FBI."""
    rng = random.Random(seed)
    population = [random_topological_sort(inst, rng) for _ in range(pop_size)]

    def eval_ind(ind: List[int]) -> Tuple[int, List[int]]:
        s = serial_sgs(inst, ind)
        s = fbi_improve(inst, s)
        return s[-1], s

    best_ms, best_starts = float("inf"), []
    for _ in range(generations):
        scored = []
        for ind in population:
            ms, s = eval_ind(ind)
            scored.append((ms, ind, s))
            if ms < best_ms:
                best_ms, best_starts = ms, s
        scored.sort(key=lambda x: x[0])
        elites = [x[1] for x in scored[: pop_size // 3]]

        new_pop = elites[:]
        while len(new_pop) < pop_size:
            p1, p2 = rng.sample(elites, 2)
            cut = rng.randint(1, inst.n_jobs - 2)
            child = p1[:cut] + [j for j in p2 if j not in p1[:cut]]
            new_pop.append(child)
        population = new_pop

    return best_ms, best_starts
