"""Thực nghiệm N2: Đối chứng core.solve_cpm với:
1) Dự án mẫu 10 công việc (tính tay chuẩn xác).
2) 1.000 đồ thị DAG ngẫu nhiên đối chứng bằng NetworkX (seed cố định).

Đồng thời ghi nhận thông tin tái lập (R4, R5) và xuất báo cáo Markdown.
"""

from __future__ import annotations

import datetime
import os
import platform
import random
import sys
import time
from pathlib import Path

# Đảm bảo import được package `core` khi chạy trực tiếp từ bất kỳ thư mục nào
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import networkx as nx  # noqa: E402

from core.cpm import solve_cpm  # noqa: E402
from core.models import PrecedenceEdge, Project, Task  # noqa: E402

SEED = 42
N_RANDOM_DAGS = 1000
TOL = 1e-7


def get_system_info() -> dict[str, str]:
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
        "NetworkX": nx.__version__,
        "Seed": str(SEED),
        "Data Source": "Dự án mẫu 10 công việc tự xây dựng + 1.000 DAG tổng hợp (seed=42)",
    }


def solve_cpm_networkx(project: Project) -> tuple[float, dict[int, dict[str, float | bool]]]:
    """Bộ giải đối chứng độc lập sử dụng NetworkX (dag_longest_path + Bellman-Ford)."""
    G = nx.DiGraph()
    G.add_node("S")
    G.add_node("T")

    durs = {t.id: t.duration for t in project.tasks}
    for t in project.tasks:
        G.add_node(t.id)
        # Mọi công việc đều có ES >= 0 và EF <= T_project
        G.add_edge("S", t.id, weight=0.0, neg_weight=0.0)
        G.add_edge(t.id, "T", weight=t.duration, neg_weight=-t.duration)

    succ_map: dict[int, list[tuple[int, float]]] = {t.id: [] for t in project.tasks}
    for e in project.edges:
        w = durs[e.u] + e.lag
        succ_map[e.u].append((e.v, e.lag))
        if G.has_edge(e.u, e.v):
            if w > G[e.u][e.v]["weight"]:
                G[e.u][e.v]["weight"] = w
                G[e.u][e.v]["neg_weight"] = -w
        else:
            G.add_edge(e.u, e.v, weight=w, neg_weight=-w)

    T_proj = float(nx.dag_longest_path_length(G, weight="weight"))
    dist_fwd = nx.single_source_bellman_ford_path_length(G, "S", weight="neg_weight")
    dist_bwd = nx.single_source_bellman_ford_path_length(
        G.reverse(copy=True), "T", weight="neg_weight"
    )

    ref: dict[int, dict[str, float | bool]] = {}
    for t in project.tasks:
        u = t.id
        es = float(-dist_fwd[u])
        ef = es + t.duration
        ls = T_proj - float(-dist_bwd[u])
        lf = ls + t.duration
        tf = ls - es
        if succ_map[u]:
            ff = min(float(-dist_fwd[v]) - lag - ef for v, lag in succ_map[u])
        else:
            ff = T_proj - ef
        ref[u] = {
            "es": es,
            "ef": ef,
            "ls": ls,
            "lf": lf,
            "tf": tf,
            "ff": ff,
            "is_critical": abs(tf) <= TOL,
        }
    return T_proj, ref


def run_part_a_hand_10_tasks() -> tuple[bool, list[str]]:
    """Đối chứng core.solve_cpm với bảng tính tay của dự án mẫu 10 công việc."""
    tasks = [
        Task(1, "Khảo sát hiện trạng", 4.0),
        Task(2, "Thiết kế kiến trúc", 6.0),
        Task(3, "Chuẩn bị mặt bằng", 5.0),
        Task(4, "Mua sắm vật tư", 4.0),
        Task(5, "Thi công móng", 8.0),
        Task(6, "Lắp đặt hạ tầng phụ", 2.0),
        Task(7, "Thi công kết cấu", 9.0),
        Task(8, "Lắp đặt điện nước", 5.0),
        Task(9, "Hoàn thiện nội thất", 6.0),
        Task(10, "Nghiệm thu bàn giao", 3.0),
    ]
    edges = [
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
    ]
    project = Project(name="Du_An_Mau_10_Cong_Viec", tasks=tasks, edges=edges)

    # Đáp án tính tay chuẩn (ES, EF, LS, LF, TF, FF, Critical)
    hand_expected = {
        1: (0.0, 4.0, 0.0, 4.0, 0.0, 0.0, True),
        2: (4.0, 10.0, 4.0, 10.0, 0.0, 0.0, True),
        3: (4.0, 9.0, 5.0, 10.0, 1.0, 1.0, False),
        4: (10.0, 14.0, 12.0, 16.0, 2.0, 0.0, False),  # TF=2 > FF=0
        5: (10.0, 18.0, 10.0, 18.0, 0.0, 0.0, True),
        6: (14.0, 16.0, 16.0, 18.0, 2.0, 2.0, False),
        7: (18.0, 27.0, 18.0, 27.0, 0.0, 0.0, True),
        8: (27.0, 32.0, 28.0, 33.0, 1.0, 1.0, False),
        9: (27.0, 33.0, 27.0, 33.0, 0.0, 0.0, True),
        10: (33.0, 36.0, 33.0, 36.0, 0.0, 0.0, True),
    }
    expected_T = 36.0
    expected_cp = [[1, 2, 5, 7, 9, 10]]

    res = solve_cpm(project, validate=True)
    nx_T, nx_ref = solve_cpm_networkx(project)

    ok = abs(res.project_duration - expected_T) <= TOL and abs(nx_T - expected_T) <= TOL
    ok = ok and (res.critical_paths == expected_cp)

    lines = [
        "| ID | Tên công việc | d | ES | EF | LS | LF | TF | FF | Găng | Khớp tính tay & NX |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|",
    ]
    for t in tasks:
        sc = res.schedules[t.id]
        es_h, ef_h, ls_h, lf_h, tf_h, ff_h, cr_h = hand_expected[t.id]
        nx_s = nx_ref[t.id]
        match_hand = (
            abs(sc.es - es_h) <= TOL
            and abs(sc.ef - ef_h) <= TOL
            and abs(sc.ls - ls_h) <= TOL
            and abs(sc.lf - lf_h) <= TOL
            and abs(sc.total_float - tf_h) <= TOL
            and abs(sc.free_float - ff_h) <= TOL
            and sc.is_critical == cr_h
        )
        match_nx = (
            abs(sc.es - float(nx_s["es"])) <= TOL
            and abs(sc.ls - float(nx_s["ls"])) <= TOL
            and abs(sc.total_float - float(nx_s["tf"])) <= TOL
            and abs(sc.free_float - float(nx_s["ff"])) <= TOL
        )
        row_ok = match_hand and match_nx
        ok = ok and row_ok
        lines.append(
            f"| {t.id} | {t.name} | {t.duration:.0f} | {sc.es:.0f} | {sc.ef:.0f} | "
            f"{sc.ls:.0f} | {sc.lf:.0f} | {sc.total_float:.0f} | {sc.free_float:.0f} | "
            f"{'Có' if sc.is_critical else 'Không'} | {'PASS' if row_ok else 'FAIL'} |"
        )

    return ok, lines


def generate_random_dag(rng: random.Random, idx: int) -> Project:
    """Sinh ngẫu nhiên một dự án DAG có số công việc từ 5 đến 50."""
    n = rng.randint(5, 50)
    edge_prob = rng.uniform(0.12, 0.35)
    use_lag = (idx % 5 == 0)  # 20% số DAG kiểm tra cả lag > 0

    tasks = [
        Task(id=i, name=f"T{i}", duration=float(rng.randint(1, 25)))
        for i in range(n)
    ]
    edges: list[PrecedenceEdge] = []
    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < edge_prob:
                lag = float(rng.randint(0, 5)) if use_lag else 0.0
                edges.append(PrecedenceEdge(u=u, v=v, lag=lag))
    return Project(name=f"Random_DAG_{idx}", tasks=tasks, edges=edges)


def run_part_b_1000_dags() -> dict[str, object]:
    """Đối chứng core.solve_cpm với NetworkX trên 1.000 DAG ngẫu nhiên."""
    rng = random.Random(SEED)
    passed = 0
    mismatches: list[str] = []
    max_abs_err = 0.0
    total_nodes = 0
    total_edges = 0

    t0 = time.perf_counter()
    core_time = 0.0
    nx_time = 0.0

    for i in range(N_RANDOM_DAGS):
        proj = generate_random_dag(rng, i)
        total_nodes += len(proj.tasks)
        total_edges += len(proj.edges)

        tc0 = time.perf_counter()
        core_res = solve_cpm(proj, max_critical_paths=0, validate=True)
        core_time += time.perf_counter() - tc0

        tn0 = time.perf_counter()
        nx_T, nx_ref = solve_cpm_networkx(proj)
        nx_time += time.perf_counter() - tn0

        err_T = abs(core_res.project_duration - nx_T)
        max_abs_err = max(max_abs_err, err_T)
        dag_ok = err_T <= TOL

        if dag_ok:
            for tid, sc in core_res.schedules.items():
                r = nx_ref[tid]
                diffs = [
                    abs(sc.es - float(r["es"])),
                    abs(sc.ef - float(r["ef"])),
                    abs(sc.ls - float(r["ls"])),
                    abs(sc.lf - float(r["lf"])),
                    abs(sc.total_float - float(r["tf"])),
                    abs(sc.free_float - float(r["ff"])),
                ]
                local_max = max(diffs)
                max_abs_err = max(max_abs_err, local_max)
                if local_max > TOL or sc.is_critical != bool(r["is_critical"]):
                    dag_ok = False
                    mismatches.append(f"DAG #{i} task {tid}: max_diff={local_max:.2e}")
                    break
        else:
            mismatches.append(
                f"DAG #{i}: core_T={core_res.project_duration}, nx_T={nx_T}"
            )

        if dag_ok:
            passed += 1

    elapsed = time.perf_counter() - t0
    return {
        "n_dags": N_RANDOM_DAGS,
        "passed": passed,
        "failed": N_RANDOM_DAGS - passed,
        "max_abs_err": max_abs_err,
        "total_nodes": total_nodes,
        "total_edges": total_edges,
        "core_time_s": core_time,
        "nx_time_s": nx_time,
        "wall_time_s": elapsed,
        "mismatches": mismatches[:10],
    }


def main() -> None:
    print("=== THỰC NGHIỆM N2: ĐỐI CHỨNG core.solve_cpm ===")
    sys_info = get_system_info()

    ok_10, table_10 = run_part_a_hand_10_tasks()
    print(f"[N2-A] Dự án mẫu 10 công việc (tính tay + NetworkX): {'PASS' if ok_10 else 'FAIL'}")

    stats = run_part_b_1000_dags()
    print(
        f"[N2-B] 1.000 DAG ngẫu nhiên vs NetworkX: "
        f"{stats['passed']}/{stats['n_dags']} PASS | "
        f"max_err={stats['max_abs_err']:.2e} | "
        f"core={stats['core_time_s']:.3f}s vs NX={stats['nx_time_s']:.3f}s"
    )
    if stats["mismatches"]:
        print("Mismatches:", stats["mismatches"])

    # Xuất báo cáo Markdown để đưa thẳng vào docs/báo cáo
    out_path = Path(__file__).resolve().parent / "results_n2_cpm.md"
    md_lines = [
        "# Kết quả Thực nghiệm N2: Đối chứng `core.solve_cpm`",
        "",
        "## 1. Thông tin tái lập (R4, R5)",
        "| Thông số | Giá trị |",
        "|---|---|",
    ]
    for k, v in sys_info.items():
        md_lines.append(f"| {k} | {v} |")

    md_lines += [
        "",
        "## 2. Đối chứng dự án mẫu 10 công việc (Tính tay vs `core.solve_cpm` vs NetworkX)",
        "- **Thời gian hoàn thành dự án ($T$):** `36.0` (khớp 100% tính tay và NetworkX).",
        "- **Đường găng:** `1 -> 2 -> 5 -> 7 -> 9 -> 10`.",
        "- **Ghi chú kiểm thử đặc biệt:** Công việc 4 có `TF = 2`, `FF = 0`, kiểm chứng chính xác phân biệt Total Float và Free Float.",
        f"- **Kết luận N2-A:** **{'PASS (10/10 công việc khớp tuyệt đối)' if ok_10 else 'FAIL'}**",
        "",
        *table_10,
        "",
        "## 3. Đối chứng 1.000 DAG ngẫu nhiên (`core.solve_cpm` vs NetworkX)",
        "| Chỉ số | Kết quả |",
        "|---|---|",
        f"| Số lượng DAG kiểm thử | {stats['n_dags']} (seed = {SEED}) |",
        f"| Tổng số công việc / cạnh đã kiểm tra | {stats['total_nodes']:,} công việc / {stats['total_edges']:,} cạnh |",
        f"| Số DAG khớp 100% (ES, EF, LS, LF, TF, FF, găng) | **{stats['passed']} / {stats['n_dags']}** |",
        f"| Sai số tuyệt đối lớn nhất | `{stats['max_abs_err']:.2e}` |",
        f"| Tổng thời gian chạy `core.solve_cpm` | `{stats['core_time_s']:.4f} s` |",
        f"| Tổng thời gian chạy `NetworkX` | `{stats['nx_time_s']:.4f} s` |",
        f"| Tốc độ nhanh hơn | `{stats['nx_time_s'] / max(stats['core_time_s'], 1e-9):.1f}x` |",
        "",
    ]

    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Đã lưu báo cáo tại: {out_path}")

    assert ok_10 and stats["failed"] == 0, "Có ca thử N2 không khớp!"


if __name__ == "__main__":
    main()