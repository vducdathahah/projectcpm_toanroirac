import time
from typing import Dict, List, Tuple

class RCPSPInstance:
    def __init__(self, n_jobs: int, durations: List[int], capacities: List[int],
                 requests: List[List[int]], successors: Dict[int, List[int]]):
        self.n_jobs = n_jobs # Bao gồm cả node giả 0 và n+1
        self.durations = durations
        self.capacities = capacities
        self.n_res = len(capacities)
        self.requests = requests # requests[j][k]
        self.successors = successors
        self.predecessors = {i: [] for i in range(n_jobs)}
        for u, nbrs in successors.items():
            for v in nbrs:
                self.predecessors[v].append(u)

def serial_sgs(inst: RCPSPInstance, priority_list: List[int]) -> Dict[int, int]:
    """Serial Schedule Generation Scheme (SSGS)"""
    start_times = {0: 0}
    finish_times = {0: 0}
    scheduled = {0}
    
    # Dùng mảng quản lý tài nguyên theo thời gian (max_horizon = tổng duration)
    horizon = sum(inst.durations) + 1
    usage = [[0] * horizon for _ in range(inst.n_res)]
    
    remaining = [j for j in priority_list if j != 0]
    
    while remaining:
        # Chọn công việc đầu tiên trong danh sách ưu tiên thỏa mãn tiền nhiệm
        chosen = None
        for j in remaining:
            if all(p in scheduled for p in inst.predecessors[j]):
                chosen = j
                break
        remaining.remove(chosen)
        
        est = max([finish_times[p] for p in inst.predecessors[chosen]], default=0)
        d = inst.durations[chosen]
        
        # Tìm thời điểm bắt đầu sớm nhất thỏa mãn tài nguyên
        t = est
        while True:
            feasible = True
            for k in range(inst.n_res):
                req = inst.requests[chosen][k]
                if req > 0:
                    cap = inst.capacities[k]
                    for tau in range(t, t + d):
                        if usage[k][tau] + req > cap:
                            feasible = False
                            break
                if not feasible:
                    break
            if feasible:
                break
            t += 1
            
        start_times[chosen] = t
        finish_times[chosen] = t + d
        scheduled.add(chosen)
        
        # Cập nhật tài nguyên
        for k in range(inst.n_res):
            req = inst.requests[chosen][k]
            if req > 0:
                for tau in range(t, t + d):
                    usage[k][tau] += req
                    
    return start_times

def parallel_sgs(inst: RCPSPInstance, priority_list: List[int]) -> Dict[int, int]:
    """Parallel Schedule Generation Scheme (PSGS)"""
    start_times = {0: 0}
    finish_times = {0: 0}
    scheduled = {0}
    priority_rank = {job: idx for idx, job in enumerate(priority_list)}
    
    t = 0
    active = set() # Tập công việc đang chạy tại thời điểm t
    rem_cap = list(inst.capacities)
    
    while len(scheduled) < inst.n_jobs:
        # Giải phóng tài nguyên từ các công việc đã hoàn thành tại t
        finished_now = [j for j in active if finish_times[j] <= t]
        for j in finished_now:
            active.remove(j)
            for k in range(inst.n_res):
                rem_cap[k] += inst.requests[j][k]
                
        # Tìm tập eligible D_t
        eligible = [
            j for j in range(inst.n_jobs)
            if j not in scheduled and all(p in scheduled and finish_times[p] <= t for p in inst.predecessors[j])
        ]
        # Sắp xếp theo danh sách ưu tiên
        eligible.sort(key=lambda j: priority_rank.get(j, float('inf')))
        
        for j in eligible:
            if all(inst.requests[j][k] <= rem_cap[k] for k in range(inst.n_res)):
                start_times[j] = t
                finish_times[j] = t + inst.durations[j]
                scheduled.add(j)
                if inst.durations[j] > 0:
                    active.add(j)
                    for k in range(inst.n_res):
                        rem_cap[k] -= inst.requests[j][k]
                        
        # Nhảy thời gian tới thời điểm hoàn thành tiếp theo
        if active:
            t = min(finish_times[j] for j in active)
        elif len(scheduled) < inst.n_jobs:
            t += 1
            
    return start_times

def fbi_improve(inst: RCPSPInstance, initial_starts: Dict[int, int]) -> Dict[int, int]:
    """Forward-Backward Improvement (FBI)"""
    def reverse_instance(instance: RCPSPInstance) -> RCPSPInstance:
        return RCPSPInstance(
            n_jobs=instance.n_jobs,
            durations=instance.durations,
            capacities=instance.capacities,
            requests=instance.requests,
            successors=instance.predecessors
        )
    
    # Backward pass: sắp xếp theo thời gian kết thúc giảm dần
    finish_times = {j: initial_starts[j] + inst.durations[j] for j in range(inst.n_jobs)}
    bwd_order = sorted(range(inst.n_jobs), key=lambda j: -finish_times[j])
    rev_inst = reverse_instance(inst)
    bwd_starts_rev = serial_sgs(rev_inst, bwd_order)
    
    # Quy đổi lại mốc thời gian thực
    makespan_bwd = max(bwd_starts_rev[j] + inst.durations[j] for j in range(inst.n_jobs))
    bwd_starts = {j: makespan_bwd - (bwd_starts_rev[j] + inst.durations[j]) for j in range(inst.n_jobs)}
    
    # Forward pass: sắp xếp theo thời gian bắt đầu tăng dần của bước backward
    fwd_order = sorted(range(inst.n_jobs), key=lambda j: bwd_starts[j])
    fwd_starts = serial_sgs(inst, fwd_order)
    
    return fwd_starts
