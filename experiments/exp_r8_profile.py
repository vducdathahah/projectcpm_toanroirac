"""Thực nghiệm R8: Đo hiệu năng hệ thống (median + IQR, lặp 15 lần) và cProfile trước/sau tối ưu.

So sánh hai vòng tối ưu thật:
  1) `core/cpm.py` (20.000 công việc): `update_progress` không cache vs có `topo_order_cache`.
  2) `core/rcpsp.py` (`serial_sgs` + `RBRS`): bản cơ sở (tìm đỉnh O(n^2) + generator expression)
     vs bản đã tối ưu theo profiling (min-heap O((n+m) log n) + swap-pop O(1) + specialized alpha=2).
"""

from __future__ import annotations

import cProfile
import datetime
import io
import os
import platform
import pstats
import random
import statistics
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.cpm import solve_cpm, update_progress  # noqa: E402
from core.io_psplib import generate_synthetic_rcpsp  # noqa: E402
from core.models import PrecedenceEdge, Project, RCPSPInstance, Task  # noqa: E402
from core.rcpsp import _build_predecessors, _priority_keys, _topo_order, serial_sgs, solve_rcpsp_multipass  # noqa: E402

SEED = 42
RUNS = 15


def _median_iqr(vals: list[float]) -> tuple[float, float, float, float]:
    med = statistics.median(vals)
    qs = statistics.quantiles(vals, n=4)
    return med, qs[2] - qs[0], min(vals), max(vals)


def _baseline_serial_sgs(inst: RCPSPInstance, activity_list: list[int], preds: list[list[int]]) -> list[int]:
    """Bản trước tối ưu của serial_sgs (quét tuyến tính O(n^2) để chọn đỉnh kế tiếp)."""
    n = inst.num_jobs
    K = len(inst.capacities)
    d = inst.durations
    horizon = max(sum(d) + 1, inst.horizon + 1)
    usage = [[0] * horizon for _ in range(K)]
    starts = [-1] * n
    finishes = [-1] * n
    scheduled = [False] * n
    remaining = list(activity_list)

    while remaining:
        chosen_idx = 0
        for idx, j in enumerate(remaining):
            if all(scheduled[p] for p in preds[j]):
                chosen_idx = idx
                break
        j = remaining.pop(chosen_idx)
        earliest = max((finishes[p] for p in preds[j]), default=0)
        dj = d[j]
        if dj == 0:
            t = earliest
        else:
            req = inst.demands[j]
            t = earliest
            while t + dj <= horizon:
                ok = True
                for k in range(K):
                    rk = req[k]
                    if rk == 0:
                        continue
                    cap_k = inst.capacities[k]
                    uk = usage[k]
                    for tau in range(t, t + dj):
                        if uk[tau] + rk > cap_k:
                            ok = False
                            t = tau + 1
                            break
                    if not ok:
                        break
                if ok:
                    break
            for k in range(K):
                rk = req[k]
                if rk == 0:
                    continue
                uk = usage[k]
                for tau in range(t, t + dj):
                    uk[tau] += rk
        starts[j] = t
        finishes[j] = t + dj
        scheduled[j] = True
    return starts


def _build_large_dag(n_tasks: int, seed: int) -> Project:
    rng = random.Random(seed)
    tasks = [Task(id=i, name=f"Task_{i}", duration=float(rng.randint(1, 20))) for i in range(n_tasks)]
    edges: list[PrecedenceEdge] = []
    for u in range(n_tasks - 1):
        max_v = min(n_tasks - 1, u + 50)
        for v in rng.sample(range(u + 1, max_v + 1), min(3, max_v - u)):
            edges.append(PrecedenceEdge(u=u, v=v, lag=0.0))
    return Project(name=f"DAG_{n_tasks}", tasks=tasks, edges=edges)


def _top_profile(fn, limit: int = 8) -> str:
    pr = cProfile.Profile()
    pr.enable()
    fn()
    pr.disable()
    buf = io.StringIO()
    pstats.Stats(pr, stream=buf).sort_stats("tottime").print_stats(limit)
    return buf.getvalue().strip()


def _ram_gb() -> str:
    if platform.system() == "Windows":
        try:
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return f"{stat.ullTotalPhys / (1024**3):.2f} GB"
        except Exception:
            pass
    return "Unknown"


def main() -> None:
    print("=== THỰC NGHIỆM R8: MEDIAN/IQR & PROFILER TRƯỚC/SAU TỐI ƯU ===")

    # 1) Benchmark CPM 20.000 công việc (15 lần lặp)
    proj = _build_large_dag(20_000, SEED)
    base_res = solve_cpm(proj, max_critical_paths=0, validate=True)
    status_date = base_res.project_duration * 0.25
    completed = {i: (base_res.schedules[i].es, proj.tasks[i].duration * 1.1) for i in range(2000)}
    in_progress = {i: max(1.0, proj.tasks[i].duration * 0.5) for i in range(2000, 2500)}

    t_cpm: list[float] = []
    t_nocache: list[float] = []
    t_cached: list[float] = []
    for _ in range(RUNS):
        t0 = time.perf_counter()
        solve_cpm(proj, max_critical_paths=0, validate=True)
        t_cpm.append((time.perf_counter() - t0) * 1000.0)

        t1 = time.perf_counter()
        update_progress(proj, status_date, completed, in_progress, max_critical_paths=0)
        t_nocache.append((time.perf_counter() - t1) * 1000.0)

        t2 = time.perf_counter()
        update_progress(
            proj,
            status_date,
            completed,
            in_progress,
            max_critical_paths=0,
            baseline_duration=base_res.project_duration,
            topo_order_cache=base_res.topo_order,
        )
        t_cached.append((time.perf_counter() - t2) * 1000.0)

    # 2) Profiling trước/sau tối ưu serial_sgs trên bài toán 120 công việc (15 lần lặp × 20 lượt giải)
    inst_120 = generate_synthetic_rcpsp(n_real_jobs=120, seed=SEED)
    preds_120 = _build_predecessors(inst_120)
    topo_120 = _topo_order(inst_120, preds_120)
    lft_keys = _priority_keys(inst_120, "LFT", preds_120, topo_120)
    act_120 = sorted(range(inst_120.num_jobs), key=lambda j: lft_keys[j])

    t_sgs_before: list[float] = []
    t_sgs_after: list[float] = []
    for _ in range(RUNS):
        t0 = time.perf_counter()
        for _ in range(20):
            st_b = _baseline_serial_sgs(inst_120, act_120, preds_120)
        t_sgs_before.append((time.perf_counter() - t0) * 1000.0)

        t1 = time.perf_counter()
        for _ in range(20):
            st_a = serial_sgs(inst_120, act_120, preds=preds_120)
        t_sgs_after.append((time.perf_counter() - t1) * 1000.0)
        assert st_b == st_a, "Tối ưu serial_sgs phải bảo toàn đúng kết quả!"

    prof_before = _top_profile(lambda: [_baseline_serial_sgs(inst_120, act_120, preds_120) for _ in range(50)])
    prof_after = _top_profile(lambda: [serial_sgs(inst_120, act_120, preds=preds_120) for _ in range(50)])

    # 3) Multipass 500 lịch trên synthetic J120 (kiểm chứng thời gian sau tối ưu RBRS)
    t_mp: list[float] = []
    for _ in range(5):
        t0 = time.perf_counter()
        solve_rcpsp_multipass(inst_120, max_schedules=500, seed=SEED, use_fbi=True)
        t_mp.append((time.perf_counter() - t0) * 1000.0)

    c_med, c_iqr, c_min, c_max = _median_iqr(t_cpm)
    n_med, n_iqr, n_min, n_max = _median_iqr(t_nocache)
    ca_med, ca_iqr, ca_min, ca_max = _median_iqr(t_cached)
    b_med, b_iqr, b_min, b_max = _median_iqr(t_sgs_before)
    a_med, a_iqr, a_min, a_max = _median_iqr(t_sgs_after)
    mp_med, mp_iqr, mp_min, mp_max = _median_iqr(t_mp)

    md = [
        "# Kết quả Thực nghiệm R8: Hiệu năng (Median / IQR) & Tối ưu theo Profiler",
        "",
        "## 1. Cấu hình máy & thông tin tái lập (R4, R8)",
        "| Thông số | Giá trị |",
        "|---|---|",
        f"| Run Timestamp | {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} |",
        f"| OS | {platform.system()} {platform.release()} ({platform.machine()}) |",
        f"| CPU | {platform.processor() or 'Unknown'} |",
        f"| CPU Logical Cores | {os.cpu_count()} |",
        f"| RAM | {_ram_gb()} |",
        f"| Python | {sys.version.split()[0]} |",
        f"| Số lần lặp đo (`RUNS`) | `{RUNS}` (multipass: `5`) |",
        f"| Seed | `{SEED}` |",
        "",
        "## 2. Benchmark 20.000 công việc (59.994 cạnh — N3, lặp 15 lần)",
        "| Phép đo | Trung vị (ms) | IQR (ms) | Min–Max (ms) | Ngưỡng < 1.000 ms |",
        "|---|---:|---:|---:|:---:|",
        f"| `core.solve_cpm` (full + validate) | **{c_med:.2f}** | {c_iqr:.2f} | {c_min:.2f}–{c_max:.2f} | {'PASS' if c_max < 1000 else 'FAIL'} |",
        f"| `core.update_progress` (chưa cache) | **{n_med:.2f}** | {n_iqr:.2f} | {n_min:.2f}–{n_max:.2f} | {'PASS' if n_max < 1000 else 'FAIL'} |",
        f"| `core.update_progress` (có `topo_order_cache`) | **{ca_med:.2f}** | {ca_iqr:.2f} | {ca_min:.2f}–{ca_max:.2f} | {'PASS' if ca_max < 1000 else 'FAIL'} |",
        "",
        f"-> Tối ưu cache thứ tự tô-pô giúp giảm thời gian trung vị của `update_progress` từ **`{n_med:.2f} ms`** xuống **`{ca_med:.2f} ms`** (**nhanh hơn `{n_med/ca_med:.2f}×`**).",
        "",
        "## 3. Tối ưu `core.rcpsp.serial_sgs` (120 công việc thật, 20 lịch/lần, lặp 15 lần)",
        "Điểm nóng phát hiện bởi `cProfile`: (1) quét tuyến tính $O(n^2)$ danh sách `remaining` + `all(scheduled[p])`; (2) gọi `req[k] == 0` trong vòng trong cùng; (3) quét xuôi từ đầu cửa sổ khi gặp quá tải tài nguyên.",
        "Thay đổi tối ưu: chuyển sang **min-heap** theo vị trí ưu tiên + bộ đếm `unsched_preds` ($O((n+m)\\log n)$), lọc trước `active_k`, và **quét ngược** để nhảy xa hơn khi gặp điểm quá tải. Kết quả `st_b == st_a` khớp tuyệt đối 100%.",
        "",
        "| Phiên bản | Trung vị (ms) | IQR (ms) | Min–Max (ms) | Tăng tốc |",
        "|---|---:|---:|---:|---:|",
        f"| Trước tối ưu (`_baseline_serial_sgs`) | {b_med:.2f} | {b_iqr:.2f} | {b_min:.2f}–{b_max:.2f} | 1.00× |",
        f"| Sau tối ưu (`core.rcpsp.serial_sgs`) | **{a_med:.2f}** | {a_iqr:.2f} | {a_min:.2f}–{a_max:.2f} | **{b_med/a_med:.2f}×** |",
        f"| `solve_rcpsp_multipass` (500 lịch + FBI, tham chiếu) | {mp_med:.2f} | {mp_iqr:.2f} | {mp_min:.2f}–{mp_max:.2f} | — |",
        "",
        "### Kết quả `cProfile` trước tối ưu (50 lịch × 120 việc)",
        "```text",
        prof_before,
        "```",
        "",
        "### Kết quả `cProfile` sau tối ưu (50 lịch × 120 việc)",
        "```text",
        prof_after,
        "```",
        "",
    ]

    out_path = ROOT_DIR / "experiments" / "results_r8_profile.md"
    out_path.write_text("\n".join(md), encoding="utf-8")
    print(f"[R8] CPM med={c_med:.1f}ms | update cached med={ca_med:.1f}ms (vs {n_med:.1f}ms, {n_med/ca_med:.2f}x)")
    print(f"[R8] serial_sgs before={b_med:.2f}ms -> after={a_med:.2f}ms ({b_med/a_med:.2f}x)")
    print(f"[R8] Đã lưu báo cáo: {out_path}")


if __name__ == "__main__":
    main()
