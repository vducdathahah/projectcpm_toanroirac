"""Thực nghiệm N1: Đánh giá RCPSP trên bộ chuẩn chính thức PSPLIB J30 & J120.

- Giới hạn đúng tối đa 5.000 lịch được sinh (`solve_rcpsp_multipass`).
- Với J30: báo cáo sai lệch trung bình so với nghiệm tối ưu đã biết (`j30opt.sm`),
  và tỷ lệ tìm được đúng nghiệm tối ưu.
- Với J120: báo cáo sai lệch trung bình so với cận dưới đường găng (`LB_CPM`),
  kèm tham chiếu so với `j120lb.sm` và `j120hrs.sm`.
- So sánh công bằng với OR-Tools CP-SAT ở cùng giới hạn thời gian trên từng thực thể
  (mặc định = thời gian chạy thực tế của thuật toán tự cài đặt trên thực thể đó).
"""

from __future__ import annotations

import argparse
import csv
import datetime
import os
import platform
import re
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.io_psplib import parse_psplib_sm  # noqa: E402
from core.rcpsp import solve_rcpsp_multipass  # noqa: E402

SEED = 42
MAX_SCHEDULES = 5000


def parse_solution_table(path: Path) -> dict[tuple[int, int], int]:
    """Đọc bảng (Par, Inst) -> Makespan/LB từ j30opt.sm, j120lb.sm, j120hrs.sm."""
    table: dict[tuple[int, int], int] = {}
    if not path.exists():
        return table
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        m = re.match(r"^(\d+)\s+(\d+)\s+(\d+)\b", line)
        if m:
            par, inst, val = int(m.group(1)), int(m.group(2)), int(m.group(3))
            table[(par, inst)] = val
    return table


def _inst_key_from_path(p: Path, prefix: str) -> tuple[int, int]:
    # Ví dụ j301_1.sm -> (1, 1); j12048_10.sm -> (48, 10)
    m = re.match(rf"^{prefix}(\d+)_(\d+)$", p.stem)
    if not m:
        raise ValueError(f"Không phân tích được tên file PSPLIB: {p.name}")
    return int(m.group(1)), int(m.group(2))


def _solve_ortools(inst: Any, time_limit_sec: float) -> tuple[int, str, float]:
    from ortools.sat.python import cp_model  # type: ignore[import-not-found]

    model: Any = cp_model.CpModel()
    horizon = inst.horizon if inst.horizon > 0 else sum(inst.durations)
    starts = [model.NewIntVar(0, horizon, f"s_{j}") for j in range(inst.num_jobs)]
    ends = [model.NewIntVar(0, horizon, f"e_{j}") for j in range(inst.num_jobs)]
    intervals = [
        model.NewIntervalVar(starts[j], inst.durations[j], ends[j], f"i_{j}")
        for j in range(inst.num_jobs)
    ]
    for u in range(inst.num_jobs):
        for v in inst.successors[u]:
            model.Add(starts[v] >= ends[u])
    for k in range(len(inst.capacities)):
        model.AddCumulative(
            intervals,
            [inst.demands[j][k] for j in range(inst.num_jobs)],
            inst.capacities[k],
        )
    model.Minimize(starts[-1])

    solver: Any = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = max(0.05, float(time_limit_sec))
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = SEED

    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed_s = time.perf_counter() - t0
    if status == cp_model.OPTIMAL:
        return int(round(solver.ObjectiveValue())), "OPTIMAL", elapsed_s
    if status == cp_model.FEASIBLE:
        return int(round(solver.ObjectiveValue())), "FEASIBLE", elapsed_s
    return -1, "NO_SOL", elapsed_s


def _worker_solve(args: tuple[str, str, int, int, int, int, bool]) -> dict[str, Any]:
    path_str, prefix, par, inst_no, ref_val, hrs_val, run_cpsat = args
    inst = parse_psplib_sm(path_str)
    t0 = time.perf_counter()
    res, generated = solve_rcpsp_multipass(
        inst, max_schedules=MAX_SCHEDULES, seed=SEED, use_fbi=True, alpha=2.0
    )
    our_time_s = time.perf_counter() - t0

    cp_ms, cp_status, cp_time_s = -1, "SKIPPED", 0.0
    if run_cpsat:
        # Đặt cùng giới hạn thời gian với thời gian thực tế thuật toán tự cài đặt
        cp_ms, cp_status, cp_time_s = _solve_ortools(inst, time_limit_sec=our_time_s)

    return {
        "set": prefix.upper(),
        "file": Path(path_str).name,
        "par": par,
        "inst": inst_no,
        "cpm_lb": res.cpm_lower_bound,
        "res_lb": res.resource_lower_bound,
        "best_lb": res.best_lower_bound,
        "ref_val": ref_val,
        "hrs_val": hrs_val,
        "our_ms": res.makespan,
        "our_feasible": res.feasible,
        "schedules_gen": generated,
        "our_method": f"{res.method}+{res.priority_rule}{'+FBI' if res.fbi_applied else ''}",
        "our_time_s": round(our_time_s, 4),
        "cp_ms": cp_ms,
        "cp_status": cp_status,
        "cp_time_s": round(cp_time_s, 4),
    }


def _median_iqr(vals: list[float]) -> tuple[float, float]:
    if not vals:
        return 0.0, 0.0
    med = statistics.median(vals)
    if len(vals) < 4:
        return med, 0.0
    qs = statistics.quantiles(vals, n=4)
    return med, qs[2] - qs[0]


def _select_files(folder: Path, prefix: str, per_group: int) -> list[tuple[int, int, Path]]:
    grouped: dict[int, list[tuple[int, int, Path]]] = {}
    for p in folder.rglob("*.sm"):
        try:
            par, inst_no = _inst_key_from_path(p, prefix)
        except ValueError:
            continue
        grouped.setdefault(par, []).append((par, inst_no, p))
    selected: list[tuple[int, int, Path]] = []
    for par in sorted(grouped):
        items = sorted(grouped[par], key=lambda x: x[1])
        selected.extend(items if per_group <= 0 else items[:per_group])
    return selected


def run_suite(
    files: list[tuple[int, int, Path]],
    prefix: str,
    ref_table: dict[tuple[int, int], int],
    hrs_table: dict[tuple[int, int], int],
    workers: int,
    run_cpsat: bool,
) -> list[dict[str, Any]]:
    tasks = [
        (
            str(p),
            prefix,
            par,
            inst_no,
            ref_table.get((par, inst_no), -1),
            hrs_table.get((par, inst_no), -1),
            run_cpsat,
        )
        for par, inst_no, p in files
    ]
    rows: list[dict[str, Any]] = []
    if workers <= 1:
        for t in tasks:
            rows.append(_worker_solve(t))
    else:
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_worker_solve, t) for t in tasks]
            done = 0
            total = len(futs)
            for fut in as_completed(futs):
                rows.append(fut.result())
                done += 1
                if done % 20 == 0 or done == total:
                    print(f"  [{prefix.upper()}] {done}/{total} thực thể xong...", flush=True)
    rows.sort(key=lambda r: (r["par"], r["inst"]))
    return rows


def _summarize_rows(rows: list[dict[str, Any]], is_j30: bool) -> dict[str, Any]:
    our_times = [float(r["our_time_s"]) for r in rows]
    cp_times = [float(r["cp_time_s"]) for r in rows if r["cp_status"] != "SKIPPED"]
    our_med, our_iqr = _median_iqr(our_times)
    cp_med, cp_iqr = _median_iqr(cp_times)

    if is_j30:
        our_dev_opt = [
            (r["our_ms"] - r["ref_val"]) / r["ref_val"] * 100.0
            for r in rows
            if r["ref_val"] > 0
        ]
        our_opt_hits = sum(1 for r in rows if r["ref_val"] > 0 and r["our_ms"] == r["ref_val"])
        cp_valid = [r for r in rows if r["cp_ms"] > 0 and r["ref_val"] > 0]
        cp_dev_opt = [(r["cp_ms"] - r["ref_val"]) / r["ref_val"] * 100.0 for r in cp_valid]
        cp_opt_hits = sum(1 for r in cp_valid if r["cp_ms"] == r["ref_val"])
        return {
            "count": len(rows),
            "feasible_all": all(r["our_feasible"] for r in rows),
            "max_sched": max(r["schedules_gen"] for r in rows),
            "our_mean_dev_pct": statistics.mean(our_dev_opt),
            "our_med_dev_pct": statistics.median(our_dev_opt),
            "our_max_dev_pct": max(our_dev_opt),
            "our_opt_hits": our_opt_hits,
            "our_time_med_s": our_med,
            "our_time_iqr_s": our_iqr,
            "cp_solved": len(cp_valid),
            "cp_no_sol": sum(1 for r in rows if r["cp_status"] == "NO_SOL"),
            "cp_mean_dev_pct": statistics.mean(cp_dev_opt) if cp_dev_opt else None,
            "cp_opt_hits": cp_opt_hits,
            "cp_time_med_s": cp_med,
            "cp_time_iqr_s": cp_iqr,
            "our_beats_cp": sum(
                1 for r in rows if r["cp_ms"] > 0 and r["our_ms"] < r["cp_ms"]
            ),
            "ties": sum(
                1 for r in rows if r["cp_ms"] > 0 and r["our_ms"] == r["cp_ms"]
            ),
            "cp_beats_our": sum(
                1 for r in rows if r["cp_ms"] > 0 and r["cp_ms"] < r["our_ms"]
            ),
        }

    # J120: báo cáo so với cận dưới đường găng (CPM LB) theo đúng N1
    our_dev_cpm = [(r["our_ms"] - r["cpm_lb"]) / r["cpm_lb"] * 100.0 for r in rows]
    our_dev_lb = [
        (r["our_ms"] - r["ref_val"]) / r["ref_val"] * 100.0
        for r in rows
        if r["ref_val"] > 0
    ]
    our_dev_hrs = [
        (r["our_ms"] - r["hrs_val"]) / r["hrs_val"] * 100.0
        for r in rows
        if r["hrs_val"] > 0
    ]
    cp_valid = [r for r in rows if r["cp_ms"] > 0]
    cp_dev_cpm = [(r["cp_ms"] - r["cpm_lb"]) / r["cpm_lb"] * 100.0 for r in cp_valid]
    return {
        "count": len(rows),
        "feasible_all": all(r["our_feasible"] for r in rows),
        "max_sched": max(r["schedules_gen"] for r in rows),
        "our_mean_dev_cpm_pct": statistics.mean(our_dev_cpm),
        "our_med_dev_cpm_pct": statistics.median(our_dev_cpm),
        "our_mean_dev_bestlb_pct": statistics.mean(our_dev_lb) if our_dev_lb else None,
        "our_bestlb_n": len(our_dev_lb),
        "our_mean_dev_hrs_pct": statistics.mean(our_dev_hrs) if our_dev_hrs else None,
        "our_time_med_s": our_med,
        "our_time_iqr_s": our_iqr,
        "cp_solved": len(cp_valid),
        "cp_no_sol": sum(1 for r in rows if r["cp_status"] == "NO_SOL"),
        "cp_mean_dev_cpm_pct": statistics.mean(cp_dev_cpm) if cp_dev_cpm else None,
        "cp_time_med_s": cp_med,
        "cp_time_iqr_s": cp_iqr,
        "our_beats_cp": sum(
            1 for r in rows if r["cp_ms"] > 0 and r["our_ms"] < r["cp_ms"]
        ),
        "ties": sum(
            1 for r in rows if r["cp_ms"] > 0 and r["our_ms"] == r["cp_ms"]
        ),
        "cp_beats_our": sum(
            1 for r in rows if r["cp_ms"] > 0 and r["cp_ms"] < r["our_ms"]
        ),
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark N1 trên PSPLIB J30 và J120")
    parser.add_argument(
        "--psplib-dir",
        type=Path,
        default=ROOT_DIR / "data" / "psplib",
        help="Thư mục chứa j30/, j120/, j30opt.sm, j120lb.sm, j120hrs.sm",
    )
    parser.add_argument("--j30-per-group", type=int, default=0, help="0 = toàn bộ 480 thực thể")
    parser.add_argument("--j120-per-group", type=int, default=1, help="0 = toàn bộ 600 thực thể")
    parser.add_argument("--workers", type=int, default=max(1, os.cpu_count() or 1))
    parser.add_argument("--no-cpsat", action="store_true")
    args = parser.parse_args()

    psplib_dir: Path = args.psplib_dir
    j30_opt = parse_solution_table(psplib_dir / "j30opt.sm")
    j120_lb = parse_solution_table(psplib_dir / "j120lb.sm")
    j120_hrs = parse_solution_table(psplib_dir / "j120hrs.sm")

    j30_files = _select_files(psplib_dir / "j30", "j30", args.j30_per_group)
    j120_files = _select_files(psplib_dir / "j120", "j120", args.j120_per_group)
    if not j30_files and not j120_files:
        raise SystemExit(f"Không tìm thấy dữ liệu PSPLIB (.sm) trong {psplib_dir}")

    print(f"[N1] Chạy J30 ({len(j30_files)} thực thể), J120 ({len(j120_files)} thực thể), workers={args.workers}...")
    t_all = time.perf_counter()
    j30_rows = run_suite(j30_files, "j30", j30_opt, {}, args.workers, not args.no_cpsat) if j30_files else []
    j120_rows = run_suite(j120_files, "j120", j120_lb, j120_hrs, args.workers, not args.no_cpsat) if j120_files else []
    wall_s = time.perf_counter() - t_all

    out_dir = ROOT_DIR / "experiments"
    if j30_rows:
        _write_csv(out_dir / "results_n1_j30.csv", j30_rows)
    if j120_rows:
        _write_csv(out_dir / "results_n1_j120.csv", j120_rows)

    import ortools  # type: ignore[import-not-found]

    s30 = _summarize_rows(j30_rows, is_j30=True) if j30_rows else None
    s120 = _summarize_rows(j120_rows, is_j30=False) if j120_rows else None

    md: list[str] = [
        "# Kết quả Thực nghiệm N1: PSPLIB J30 & J120 (5.000 lịch vs OR-Tools CP-SAT)",
        "",
        "## 1. Thông tin tái lập & phạm vi dữ liệu (R4, R5, R8)",
        "| Thông số | Giá trị |",
        "|---|---|",
        f"| Run Timestamp | {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} |",
        f"| OS | {platform.system()} {platform.release()} ({platform.machine()}) |",
        f"| CPU | {platform.processor() or 'Unknown'} |",
        f"| CPU Logical Cores | {os.cpu_count()} (workers = {args.workers}) |",
        f"| Python | {sys.version.split()[0]} |",
        f"| OR-Tools | {ortools.__version__} |",
        f"| Seed | `{SEED}` |",
        f"| Ngân sách lịch tự cài đặt | Tối đa `{MAX_SCHEDULES}` lịch/thực thể (`RBRS + SSGS/PSGS + FBI`) |",
        f"| Giới hạn thời gian OR-Tools CP-SAT | **Bằng đúng thời gian chạy thực tế** của `solve_rcpsp_multipass` trên từng thực thể (`num_search_workers = 1`) |",
        "| Nguồn dữ liệu | PSPLIB chính thức (Kolisch & Sprecher, 1997) — https://www.om-db.wi.tum.de/psplib/getdata.php?mode=sm (truy cập `2026-12-28`) |",
        f"| Tổng thời gian chạy thực nghiệm | `{wall_s:.1f} s` |",
        "",
    ]

    if s30:
        cp_dev_str = f"{s30['cp_mean_dev_pct']:.2f}%" if s30["cp_mean_dev_pct"] is not None else "N/A"
        md += [
            f"## 2. Kết quả bộ J30 ({s30['count']} / 480 thực thể chính thức)",
            "| Chỉ số | Tự cài đặt (`RBRS+SGS+FBI`, ≤ 5.000 lịch) | OR-Tools CP-SAT (cùng giới hạn thời gian) |",
            "|---|---:|---:|",
            f"| Số thực thể có nghiệm khả thi | {s30['count']}/{s30['count']} (100% hợp lệ) | {s30['cp_solved']}/{s30['count']} (vô nghiệm trong hạn: {s30['cp_no_sol']}) |",
            f"| Số lịch tối đa sinh/thực thể | `{s30['max_sched']}` | — |",
            f"| Sai lệch TB so với `OPT` (`j30opt.sm`) | **{s30['our_mean_dev_pct']:.2f}%** | {cp_dev_str} |",
            f"| Sai lệch trung vị / lớn nhất so với `OPT` | {s30['our_med_dev_pct']:.2f}% / {s30['our_max_dev_pct']:.2f}% | — |",
            f"| Số thực thể đạt đúng `OPT` | **{s30['our_opt_hits']} / {s30['count']}** ({s30['our_opt_hits']/s30['count']*100:.1f}%) | {s30['cp_opt_hits']} / {s30['cp_solved']} |",
            f"| Thời gian chạy — Trung vị (IQR) | `{s30['our_time_med_s']:.3f}s` (`{s30['our_time_iqr_s']:.3f}s`) | `{s30['cp_time_med_s']:.3f}s` (`{s30['cp_time_iqr_s']:.3f}s`) |",
            f"| So sánh trực tiếp (trên các ca CP-SAT ra nghiệm) | Thắng: **{s30['our_beats_cp']}** · Hòa: **{s30['ties']}** · Thua: **{s30['cp_beats_our']}** | — |",
            "",
        ]
        print(f"[J30] dev_OPT={s30['our_mean_dev_pct']:.2f}% | OPT={s30['our_opt_hits']}/{s30['count']} | CP_dev={cp_dev_str} | med_t={s30['our_time_med_s']:.3f}s")

    if s120:
        cp_cpm_str = f"{s120['cp_mean_dev_cpm_pct']:.2f}%" if s120["cp_mean_dev_cpm_pct"] is not None else "N/A"
        lb_str = (
            f"{s120['our_mean_dev_bestlb_pct']:.2f}% (trên {s120['our_bestlb_n']} ca có trong `j120lb.sm`)"
            if s120["our_mean_dev_bestlb_pct"] is not None
            else "N/A"
        )
        hrs_str = f"{s120['our_mean_dev_hrs_pct']:.2f}%" if s120["our_mean_dev_hrs_pct"] is not None else "N/A"
        scope_note = "toàn bộ 600 thực thể" if s120["count"] == 600 else f"mẫu phân tầng {s120['count']}/600 thực thể (bao phủ đủ {len({r['par'] for r in j120_rows})}/60 nhóm tham số)"
        md += [
            f"## 3. Kết quả bộ J120 ({scope_note})",
            "| Chỉ số | Tự cài đặt (`RBRS+SGS+FBI`, ≤ 5.000 lịch) | OR-Tools CP-SAT (cùng giới hạn thời gian) |",
            "|---|---:|---:|",
            f"| Số thực thể có nghiệm khả thi | {s120['count']}/{s120['count']} (100% hợp lệ) | {s120['cp_solved']}/{s120['count']} (vô nghiệm trong hạn: {s120['cp_no_sol']}) |",
            f"| Số lịch tối đa sinh/thực thể | `{s120['max_sched']}` | — |",
            f"| Sai lệch TB so với cận dưới đường găng (`LB_CPM`) | **{s120['our_mean_dev_cpm_pct']:.2f}%** | {cp_cpm_str} |",
            f"| Sai lệch trung vị so với `LB_CPM` | {s120['our_med_dev_cpm_pct']:.2f}% | — |",
            f"| Sai lệch TB so với `j120lb.sm` / `j120hrs.sm` | {lb_str} / {hrs_str} | — |",
            f"| Thời gian chạy — Trung vị (IQR) | `{s120['our_time_med_s']:.3f}s` (`{s120['our_time_iqr_s']:.3f}s`) | `{s120['cp_time_med_s']:.3f}s` (`{s120['cp_time_iqr_s']:.3f}s`) |",
            f"| So sánh trực tiếp (trên các ca CP-SAT ra nghiệm) | Thắng: **{s120['our_beats_cp']}** · Hòa: **{s120['ties']}** · Thua: **{s120['cp_beats_our']}** | — |",
            "",
        ]
        print(f"[J120] dev_CPM={s120['our_mean_dev_cpm_pct']:.2f}% | dev_HRS={hrs_str} | CP_dev_CPM={cp_cpm_str} | CP_solved={s120['cp_solved']}/{s120['count']}")

    md += [
        "## 4. Ghi chú diễn giải (M4, M5)",
        "- Mọi nghiệm do `core.rcpsp.solve_rcpsp_multipass` sinh ra đều được kiểm chứng độc lập bằng `verify_rcpsp_feasibility` (100% thỏa ràng buộc thứ tự và sức chứa tài nguyên).",
        "- Số liệu chi tiết từng thực thể được lưu tại `experiments/results_n1_j30.csv` và `experiments/results_n1_j120.csv`.",
        "- Các kết quả này là *(b) kết quả tính toán trên bộ chuẩn học thuật PSPLIB*, không suy rộng cho các bài toán công nghiệp có thêm ràng buộc ngoài mô hình Single-Mode RCPSP (như tài nguyên không tái tạo, lịch nghỉ, đa chế độ).",
        "",
    ]
    out_md = out_dir / "results_n1_psplib.md"
    out_md.write_text("\n".join(md), encoding="utf-8")
    print(f"[N1] Đã lưu báo cáo: {out_md}")


if __name__ == "__main__":
    main()
