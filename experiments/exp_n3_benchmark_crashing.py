"""Thực nghiệm N3:
1) Benchmark hiệu năng trên dự án 20.000 công việc (yêu cầu tính lại tiến độ < 1 giây).
2) Đối chứng trực tiếp core.solve_crashing_fulkerson với solver HiGHS
   (scipy.optimize.linprog) trên 25 ca thử đa dạng (mạng chuẩn + DAG ngẫu nhiên).

Đồng thời ghi nhận thông tin tái lập (R4, R5) và xuất báo cáo Markdown.
"""

from __future__ import annotations

import datetime
import os
import platform
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.cpm import solve_cpm, update_progress  # noqa: E402
from core.crashing import solve_crashing_fulkerson  # noqa: E402
from core.models import PrecedenceEdge, Project, Task  # noqa: E402

SEED = 42
N_BENCHMARK_TASKS = 20_000
BENCHMARK_RUNS = 5
N_RANDOM_CRASH_CASES = 23  # + 2 mạng chuẩn = 25 ca thử
TOL = 1e-5


def get_system_info(scipy_ver: str = "N/A", numpy_ver: str = "N/A") -> dict[str, str]:
    """Thu thập cấu hình máy và phiên bản môi trường cho yêu cầu R4/R5."""
    ram_gb = "Unknown"
    try:
        import psutil  # type: ignore

        ram_gb = f"{psutil.virtual_memory().total / (1024**3):.2f} GB"
    except Exception:
        if os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        ram_gb = f"{kb / (1024**2):.2f} GB"
                        break
        elif platform.system() == "Windows":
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
                ram_gb = f"{stat.ullTotalPhys / (1024**3):.2f} GB"
            except Exception:
                pass

    return {
        "Run Timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "OS": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "CPU": platform.processor() or "Unknown",
        "CPU Logical Cores": str(os.cpu_count()),
        "RAM": ram_gb,
        "Python": sys.version.split()[0],
        "SciPy (HiGHS)": scipy_ver,
        "NumPy": numpy_ver,
        "Seed": str(SEED),
        "Data Source": "DAG tổng hợp 20.000 việc + 25 ca thử Crashing (seed=42)",
    }


def build_large_dag(n_tasks: int, seed: int) -> Project:
    """Sinh DAG quy mô lớn (20.000 công việc, ~60.000 cạnh) với ID dày 0..n-1."""
    rng = random.Random(seed)
    tasks = [
        Task(id=i, name=f"Task_{i}", duration=float(rng.randint(1, 20)))
        for i in range(n_tasks)
    ]
    edges: list[PrecedenceEdge] = []
    # Mỗi công việc nối tới 3 công việc sau trong cửa sổ cục bộ để tạo mạng dự án thực tế
    for u in range(n_tasks - 1):
        max_v = min(n_tasks - 1, u + 50)
        k = min(3, max_v - u)
        targets = rng.sample(range(u + 1, max_v + 1), k)
        for v in targets:
            edges.append(PrecedenceEdge(u=u, v=v, lag=0.0))
    return Project(name=f"Benchmark_DAG_{n_tasks}", tasks=tasks, edges=edges)


def run_part_a_benchmark_20k() -> dict[str, object]:
    """Đo thời gian tính CPM gốc và tính lại tiến độ (update_progress) trên 20.000 việc."""
    proj = build_large_dag(N_BENCHMARK_TASKS, SEED)

    # Khởi tạo dữ liệu cập nhật tiến độ thực tế (2.000 việc đã xong, 500 việc đang chạy)
    base_res = solve_cpm(proj, max_critical_paths=0, validate=True)
    status_date = base_res.project_duration * 0.25
    completed = {
        i: (base_res.schedules[i].es, proj.tasks[i].duration * 1.1)
        for i in range(2000)
    }
    in_progress = {i: max(1.0, proj.tasks[i].duration * 0.5) for i in range(2000, 2500)}

    cpm_full_times: list[float] = []
    recalc_cached_times: list[float] = []
    recalc_nocache_times: list[float] = []

    for _ in range(BENCHMARK_RUNS):
        t0 = time.perf_counter()
        res_base = solve_cpm(proj, max_critical_paths=0, validate=True)
        cpm_full_times.append(time.perf_counter() - t0)

        t1 = time.perf_counter()
        res_upd_cached = update_progress(
            proj,
            status_date=status_date,
            completed_tasks=completed,
            in_progress_remaining=in_progress,
            max_critical_paths=0,
            baseline_duration=res_base.project_duration,
            topo_order_cache=res_base.topo_order,
        )
        recalc_cached_times.append(time.perf_counter() - t1)

        t2 = time.perf_counter()
        _ = update_progress(
            proj,
            status_date=status_date,
            completed_tasks=completed,
            in_progress_remaining=in_progress,
            max_critical_paths=0,
        )
        recalc_nocache_times.append(time.perf_counter() - t2)

    return {
        "n_tasks": len(proj.tasks),
        "n_edges": len(proj.edges),
        "baseline_T": res_base.project_duration,
        "updated_T": res_upd_cached.project_duration,
        "cpm_mean_ms": statistics.mean(cpm_full_times) * 1000,
        "cpm_max_ms": max(cpm_full_times) * 1000,
        "recalc_cached_mean_ms": statistics.mean(recalc_cached_times) * 1000,
        "recalc_cached_max_ms": max(recalc_cached_times) * 1000,
        "recalc_nocache_mean_ms": statistics.mean(recalc_nocache_times) * 1000,
        "recalc_nocache_max_ms": max(recalc_nocache_times) * 1000,
        "pass_under_1s": max(recalc_cached_times) < 1.0 and max(cpm_full_times) < 1.0,
    }


def solve_crashing_highs(project: Project, target_duration: float) -> Optional[float]:
    """Giải bài toán LP Crashing chính xác tại mốc target_duration bằng HiGHS."""
    import numpy as np
    from scipy.optimize import linprog

    tasks = project.tasks
    n = len(tasks)
    id_to_idx = {t.id: i for i, t in enumerate(tasks)}

    # Biến x = [S_0..S_{n-1}, y_0..y_{n-1}], với y_j = d_max_j - d_j >= 0
    c = np.zeros(2 * n, dtype=float)
    bounds: list[tuple[float, Optional[float]]] = []
    for i, t in enumerate(tasks):
        bounds.append((0.0, None))  # S_i >= 0
    for i, t in enumerate(tasks):
        c[n + i] = t.crash_cost_per_unit
        max_crash = max(0.0, t.duration - t.eff_min_duration)
        bounds.append((0.0, max_crash))  # 0 <= y_i <= d_max - d_min

    rows = []
    rhs = []

    # Ràng buộc thứ tự: S_v - (S_u + d_max_u - y_u) >= lag
    # <=> S_u - S_v - y_u <= -(d_max_u + lag)
    for e in project.edges:
        iu = id_to_idx[e.u]
        iv = id_to_idx[e.v]
        row = np.zeros(2 * n, dtype=float)
        row[iu] = 1.0
        row[iv] = -1.0
        row[n + iu] = -1.0
        rows.append(row)
        rhs.append(-(tasks[iu].duration + e.lag))

    # Ràng buộc hạn chót dự án: S_i + (d_max_i - y_i) <= T_target
    # <=> S_i - y_i <= T_target - d_max_i
    for i, t in enumerate(tasks):
        row = np.zeros(2 * n, dtype=float)
        row[i] = 1.0
        row[n + i] = -1.0
        rows.append(row)
        rhs.append(target_duration - t.duration)

    res = linprog(
        c,
        A_ub=np.asarray(rows, dtype=float),
        b_ub=np.asarray(rhs, dtype=float),
        bounds=bounds,
        method="highs",
    )
    if not res.success:
        return None
    return float(res.fun)


def build_crashing_test_suite() -> list[Project]:
    """Tạo 25 ca thử Crashing đa dạng (2 mạng chuẩn + 23 DAG ngẫu nhiên)."""
    cases: list[Project] = []

    # Ca 1: Mạng chuẩn 6 công việc kinh điển
    cases.append(
        Project(
            name="Classic_6_Tasks",
            tasks=[
                Task(1, "A", 4, crash_duration=2, crash_cost_per_unit=50),
                Task(2, "B", 6, crash_duration=3, crash_cost_per_unit=40),
                Task(3, "C", 5, crash_duration=2, crash_cost_per_unit=30),
                Task(4, "D", 8, crash_duration=5, crash_cost_per_unit=60),
                Task(5, "E", 4, crash_duration=2, crash_cost_per_unit=20),
                Task(6, "F", 3, crash_duration=1, crash_cost_per_unit=80),
            ],
            edges=[
                PrecedenceEdge(1, 2),
                PrecedenceEdge(1, 3),
                PrecedenceEdge(2, 4),
                PrecedenceEdge(3, 4),
                PrecedenceEdge(3, 5),
                PrecedenceEdge(4, 6),
                PrecedenceEdge(5, 6),
            ],
        )
    )

    # Ca 2: Mạng 10 công việc (nhánh song song + đường găng kép tiềm ẩn)
    cases.append(
        Project(
            name="Standard_10_Tasks",
            tasks=[
                Task(1, "T1", 4, crash_duration=2, crash_cost_per_unit=45),
                Task(2, "T2", 6, crash_duration=3, crash_cost_per_unit=30),
                Task(3, "T3", 5, crash_duration=3, crash_cost_per_unit=25),
                Task(4, "T4", 4, crash_duration=2, crash_cost_per_unit=35),
                Task(5, "T5", 8, crash_duration=4, crash_cost_per_unit=50),
                Task(6, "T6", 2, crash_duration=2, crash_cost_per_unit=0),  # Không rút được
                Task(7, "T7", 9, crash_duration=5, crash_cost_per_unit=70),
                Task(8, "T8", 5, crash_duration=2, crash_cost_per_unit=40),
                Task(9, "T9", 6, crash_duration=3, crash_cost_per_unit=55),
                Task(10, "T10", 3, crash_duration=1, crash_cost_per_unit=90),
            ],
            edges=[
                PrecedenceEdge(1, 2),
                PrecedenceEdge(1, 3),
                PrecedenceEdge(2, 4),
                PrecedenceEdge(2, 5),
                PrecedenceEdge(3, 5),
                PrecedenceEdge(4, 6),
                PrecedenceEdge(6, 7),
                PrecedenceEdge(5, 7),
                PrecedenceEdge(7, 8),
                PrecedenceEdge(7, 9),
                PrecedenceEdge(8, 10),
                PrecedenceEdge(9, 10),
            ],
        )
    )

    # Ca 3..25: 23 DAG ngẫu nhiên với seed cố định
    rng = random.Random(SEED + 100)
    for idx in range(N_RANDOM_CRASH_CASES):
        n = rng.randint(6, 20)
        edge_prob = rng.uniform(0.18, 0.40)
        tasks: list[Task] = []
        for i in range(1, n + 1):
            d_max = float(rng.randint(3, 15))
            if rng.random() < 0.2:
                # 20% công việc không thể rút ngắn
                d_min = d_max
                cost = 0.0
            else:
                d_min = float(rng.randint(1, int(d_max) - 1))
                cost = float(rng.randint(10, 150))
            tasks.append(
                Task(id=i, name=f"J{i}", duration=d_max, crash_duration=d_min, crash_cost_per_unit=cost)
            )

        edges: list[PrecedenceEdge] = []
        for u in range(1, n + 1):
            for v in range(u + 1, n + 1):
                if rng.random() < edge_prob:
                    edges.append(PrecedenceEdge(u=u, v=v, lag=0.0))
        # Đảm bảo đồ thị có ít nhất 1 chuỗi nối
        if not edges:
            for u in range(1, n):
                edges.append(PrecedenceEdge(u=u, v=u + 1, lag=0.0))

        cases.append(Project(name=f"Random_Crash_{idx + 1:02d}", tasks=tasks, edges=edges))

    return cases


def run_part_b_crashing_vs_highs() -> tuple[list[dict[str, object]], float, int, int]:
    """Đối chứng core.solve_crashing_fulkerson với HiGHS trên tất cả các ca thử."""
    cases = build_crashing_test_suite()
    rows: list[dict[str, object]] = []
    global_max_err = 0.0
    total_points_checked = 0
    cases_passed = 0

    for proj in cases:
        t0 = time.perf_counter()
        fulk_res = solve_crashing_fulkerson(proj, validate=True)
        fulk_ms = (time.perf_counter() - t0) * 1000

        case_max_err = 0.0
        case_ok = True
        pts_checked = 0

        # 1) Đối chứng từng breakpoint trên đường cong Pareto
        for pt in fulk_res.points:
            lp_cost = solve_crashing_highs(proj, pt.duration)
            pts_checked += 1
            if lp_cost is None:
                case_ok = False
                break
            err = abs(pt.total_crash_cost - lp_cost)
            case_max_err = max(case_max_err, err)
            if err > TOL:
                case_ok = False

        # 2) Đối chứng thêm điểm nội suy ở giữa (target_duration)
        if case_ok and fulk_res.normal_duration - fulk_res.min_duration > 1e-6:
            mid_T = round((fulk_res.normal_duration + fulk_res.min_duration) / 2.0, 2)
            mid_res = solve_crashing_fulkerson(proj, target_duration=mid_T, validate=False)
            lp_mid = solve_crashing_highs(proj, mid_T)
            pts_checked += 1
            if mid_res.target_point is None or lp_mid is None:
                case_ok = False
            else:
                err_mid = abs(mid_res.target_point.total_crash_cost - lp_mid)
                case_max_err = max(case_max_err, err_mid)
                if err_mid > TOL:
                    case_ok = False

        # 3) Kiểm tra tính bất khả thi khi target < min_duration
        if case_ok and fulk_res.min_duration > 0.5:
            lp_infeas = solve_crashing_highs(proj, fulk_res.min_duration - 0.5)
            if lp_infeas is not None:
                case_ok = False

        total_points_checked += pts_checked
        global_max_err = max(global_max_err, case_max_err)
        if case_ok:
            cases_passed += 1

        rows.append(
            {
                "name": proj.name,
                "n_tasks": len(proj.tasks),
                "n_edges": len(proj.edges),
                "normal_T": fulk_res.normal_duration,
                "min_T": fulk_res.min_duration,
                "n_breakpoints": len(fulk_res.points),
                "pts_checked": pts_checked,
                "max_cost": fulk_res.points[-1].total_crash_cost if fulk_res.points else 0.0,
                "max_err": case_max_err,
                "fulk_ms": fulk_ms,
                "status": "PASS" if case_ok else "FAIL",
            }
        )

    return rows, global_max_err, total_points_checked, cases_passed


def main() -> None:
    print("=== THỰC NGHIỆM N3: BENCHMARK 20.000 VIỆC & ĐỐI CHỨNG CRASHING vs HiGHS ===")

    # Phần A: Chạy bằng thuần Python (không bị Windows Smart App Control chặn DLL)
    bench = run_part_a_benchmark_20k()
    print(
        f"[N3-A] Benchmark {bench['n_tasks']:,} việc ({bench['n_edges']:,} cạnh): "
        f"CPM={bench['cpm_mean_ms']:.1f}ms | "
        f"update_progress (cached)={bench['recalc_cached_mean_ms']:.1f}ms | "
        f"update_progress (no-cache)={bench['recalc_nocache_mean_ms']:.1f}ms | "
        f"(< 1s: {'PASS' if bench['pass_under_1s'] else 'FAIL'})"
    )

    # Phần B: Kiểm tra scipy/numpy (HiGHS)
    scipy_ver = "Blocked/Unavailable"
    numpy_ver = "Blocked/Unavailable"
    crash_rows: list[dict[str, object]] = []
    global_max_err = 0.0
    total_pts = 0
    cases_passed = 0
    highs_ran = False

    try:
        import numpy as np
        import scipy

        scipy_ver = scipy.__version__
        numpy_ver = np.__version__
        crash_rows, global_max_err, total_pts, cases_passed = run_part_b_crashing_vs_highs()
        highs_ran = True
        print(
            f"[N3-B] Crashing Fulkerson vs HiGHS: "
            f"{cases_passed}/{len(crash_rows)} ca thử PASS ({total_pts} mốc kiểm tra) | "
            f"max_err={global_max_err:.2e}"
        )
    except (ImportError, OSError) as exc:
        print(
            "[N3-B] Không thể nạp NumPy/SciPy trên máy cục bộ "
            f"(thường do Windows Smart App Control chặn DLL): {exc}"
        )
        print("=> Hãy chạy script này trên Google Colab để hoàn tất bảng đối chứng HiGHS!")

    sys_info = get_system_info(scipy_ver=scipy_ver, numpy_ver=numpy_ver)

    out_path = Path(__file__).resolve().parent / "results_n3_benchmark_crashing.md"
    md_lines = [
        "# Kết quả Thực nghiệm N3: Benchmark 20.000 công việc & Đối chứng Crashing vs HiGHS",
        "",
        "## 1. Thông tin tái lập (R4, R5)",
        "| Thông số | Giá trị |",
        "|---|---|",
    ]
    for k, v in sys_info.items():
        md_lines.append(f"| {k} | {v} |")

    md_lines += [
        "",
        "## 2. Benchmark hiệu năng 20.000 công việc (Yêu cầu < 1 giây)",
        f"- **Quy mô DAG:** `{bench['n_tasks']:,}` công việc, `{bench['n_edges']:,}` cạnh (seed = `{SEED}`).",
        f"- **Tiến độ gốc / sau cập nhật:** `{bench['baseline_T']:.1f}` → `{bench['updated_T']:.1f}` (2.000 việc hoàn thành, 500 việc đang thực hiện).",
        f"- **Số lần đo lặp:** `{BENCHMARK_RUNS}` lần.",
        "",
        "| Phép đo | Trung bình (ms) | Lớn nhất (ms) | Mục tiêu < 1.000 ms |",
        "|---|---:|---:|:---:|",
        f"| `core.solve_cpm` (full + validate) | {bench['cpm_mean_ms']:.2f} | {bench['cpm_max_ms']:.2f} | {'PASS' if bench['cpm_max_ms'] < 1000 else 'FAIL'} |",
        f"| `core.update_progress` (có `topo_order_cache`) | {bench['recalc_cached_mean_ms']:.2f} | {bench['recalc_cached_max_ms']:.2f} | {'PASS' if bench['recalc_cached_max_ms'] < 1000 else 'FAIL'} |",
        f"| `core.update_progress` (không cache) | {bench['recalc_nocache_mean_ms']:.2f} | {bench['recalc_nocache_max_ms']:.2f} | {'PASS' if bench['recalc_nocache_max_ms'] < 1000 else 'FAIL'} |",
        "",
        "## 3. Đối chứng `core.solve_crashing_fulkerson` vs `scipy.optimize.linprog` (HiGHS)",
    ]

    if highs_ran:
        md_lines += [
            f"- **Tổng số ca thử:** `{cases_passed} / {len(crash_rows)}` PASS (`{total_pts}` điểm kiểm tra bao gồm toàn bộ breakpoint + điểm nội suy trung gian).",
            f"- **Sai số chi phí lớn nhất toàn bộ ca thử:** `{global_max_err:.2e}`.",
            "",
            "| Ca thử | Số việc | Số cạnh | $T_{norm}$ | $T_{min}$ | Breakpoints | Mốc KT | Chi phí cực đại | Sai số max | Fulkerson (ms) | Kết quả |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|",
        ]
        for r in crash_rows:
            md_lines.append(
                f"| {r['name']} | {r['n_tasks']} | {r['n_edges']} | "
                f"{r['normal_T']:.1f} | {r['min_T']:.1f} | {r['n_breakpoints']} | "
                f"{r['pts_checked']} | {r['max_cost']:.1f} | `{r['max_err']:.2e}` | "
                f"{r['fulk_ms']:.2f} | **{r['status']}** |"
            )
    else:
        md_lines.append("- *(Chưa chạy phần HiGHS trên môi trường này do chặn DLL SciPy — hãy chạy trên Google Colab.)*")

    md_lines.append("")
    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Đã lưu báo cáo tại: {out_path}")

    assert bench["pass_under_1s"], "Benchmark 20.000 công việc vượt quá 1 giây!"
    if highs_ran:
        assert cases_passed == len(crash_rows), "Có ca thử Crashing bị lệch so với HiGHS!"


if __name__ == "__main__":
    main()