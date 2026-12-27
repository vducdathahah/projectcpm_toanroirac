"""Sinh bộ biểu đồ chất lượng cao (PNG 200 DPI) từ dữ liệu thực nghiệm tái lập để chèn vào báo cáo."""

from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from core.io_psplib import generate_synthetic_rcpsp  # noqa: E402
from core.models import PrecedenceEdge, Project, Task  # noqa: E402
from core.pert import pert_monte_carlo  # noqa: E402
from core.rcpsp import solve_stochastic_rcpsp  # noqa: E402
from core.crashing import solve_crashing_fulkerson  # noqa: E402

OUT_DIR = ROOT_DIR / "docs" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {
        "font.size": 10,
        "axes.titlesize": 11.5,
        "axes.titleweight": "bold",
        "axes.grid": True,
        "grid.alpha": 0.3,
        "figure.dpi": 200,
    }
)


def make_pert_chart() -> None:
    """Biểu đồ minh họa Định lý T4 (Merge-Event Bias) trên mạng 3 nhánh song song."""
    tasks = [
        Task(1, "A", 4.3333, 2, 4, 8),
        Task(2, "B", 5.6667, 3, 5, 11),
        Task(3, "C", 6.3333, 4, 6, 10),
        Task(4, "D", 8.0, 5, 7, 15),
        Task(5, "E", 4.0, 2, 4, 6),
        Task(6, "F", 2.0, 1, 2, 3),
        Task(7, "G", 3.3333, 2, 3, 6),
    ]
    edges = [
        PrecedenceEdge(1, 2),
        PrecedenceEdge(1, 3),
        PrecedenceEdge(1, 4),
        PrecedenceEdge(2, 5),
        PrecedenceEdge(3, 5),
        PrecedenceEdge(4, 6),
        PrecedenceEdge(5, 7),
        PrecedenceEdge(6, 7),
    ]
    proj = Project("PERT_3_Branches", tasks=tasks, edges=edges)
    res = pert_monte_carlo(proj, n_samples=25000, seed=42, distribution="beta_pert", deadline=19.0, n_bins=30)

    bins = np.asarray(res.histogram_bins)
    centers = 0.5 * (bins[:-1] + bins[1:])
    widths = np.diff(bins)
    density = np.asarray(res.histogram_counts) / (res.n_samples * widths)

    fig, ax = plt.subplots(figsize=(7.6, 4.1))
    ax.bar(centers, density, width=widths * 0.92, color="#6366f1", alpha=0.68, label="Mô phỏng Monte Carlo (N=25.000, Beta-PERT)")

    # Đường mật độ chuẩn xấp xỉ giải tích PERT
    xs = np.linspace(bins[0], bins[-1], 300)
    mu, sig = res.analytical_mean, res.analytical_std
    pdf = np.exp(-0.5 * ((xs - mu) / sig) ** 2) / (sig * math.sqrt(2 * math.pi))
    ax.plot(xs, pdf, color="#e11d48", linewidth=2.2, label=f"PERT giải tích N({mu:.2f}, {sig:.2f}²)")

    ax.axvline(mu, color="#e11d48", linestyle="--", linewidth=1.4)
    ax.axvline(res.mc_mean, color="#1e1b4b", linestyle="-.", linewidth=1.6, label=f"E[T] Monte Carlo = {res.mc_mean:.2f} ngày")
    ax.axvline(19.0, color="#059669", linestyle=":", linewidth=1.6, label="Hạn mục tiêu D = 19 ngày")

    ax.set_title("Định lý T4: So sánh phân phối PERT giải tích và Monte Carlo (Merge-Event Bias)")
    ax.set_xlabel("Thời gian hoàn thành dự án T (ngày)")
    ax.set_ylabel("Mật độ xác suất")
    ax.legend(fontsize=8.5, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_pert_jensen.png")
    plt.close(fig)


def make_crashing_chart() -> None:
    """Biểu đồ đường cong lồi Thời gian – Chi phí (T6) trên dự án mẫu 10 công việc."""
    tasks = [
        Task(1, "Khảo sát", 4, crash_duration=2, crash_cost_per_unit=10),
        Task(2, "Kiến trúc", 6, crash_duration=4, crash_cost_per_unit=15),
        Task(3, "CSDL", 5, crash_duration=3, crash_cost_per_unit=12),
        Task(4, "Lõi thuật toán", 8, crash_duration=5, crash_cost_per_unit=25),
        Task(5, "REST API", 6, crash_duration=4, crash_cost_per_unit=20),
        Task(6, "Giao diện", 7, crash_duration=4, crash_cost_per_unit=18),
        Task(7, "Unit test", 4, crash_duration=2, crash_cost_per_unit=14),
        Task(8, "Tích hợp", 5, crash_duration=3, crash_cost_per_unit=16),
        Task(9, "Tài liệu", 4, crash_duration=2, crash_cost_per_unit=8),
        Task(10, "Bàn giao", 3, crash_duration=2, crash_cost_per_unit=22),
    ]
    edge_pairs = [
        (1, 2), (1, 3), (2, 4), (3, 4), (3, 5), (2, 6),
        (4, 7), (5, 7), (6, 8), (7, 8), (5, 9), (8, 10), (9, 10),
    ]
    proj = Project("Sample_10", tasks=tasks, edges=[PrecedenceEdge(u, v) for u, v in edge_pairs])
    res = solve_crashing_fulkerson(proj)
    ds = [p.duration for p in res.points]
    cs = [p.total_crash_cost for p in res.points]

    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    ax.plot(ds, cs, "-o", color="#e11d48", linewidth=2.2, markersize=6, markerfacecolor="white", markeredgewidth=2)
    for d, c in zip(ds, cs):
        ax.annotate(f"({d:g}, {c:g})", (d, c), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8)
    ax.set_title("Định lý T6: Đường cong Pareto Thời gian – Chi phí (Fulkerson, 1961)")
    ax.set_xlabel("Thời gian hoàn thành mục tiêu T (ngày)")
    ax.set_ylabel("Tổng chi phí rút ngắn tối thiểu (triệu VNĐ)")
    ax.invert_xaxis()
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_crashing_pareto.png")
    plt.close(fig)


def make_n1_chart() -> None:
    """Biểu đồ so sánh N1 (PSPLIB J30 & J120) nếu CSV kết quả đã có."""
    j30_csv = ROOT_DIR / "experiments" / "results_n1_j30.csv"
    j120_csv = ROOT_DIR / "experiments" / "results_n1_j120.csv"
    if not j30_csv.exists() and not j120_csv.exists():
        return

    labels, ours, cps = [], [], []
    if j30_csv.exists():
        with j30_csv.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        o30 = [(int(r["our_ms"]) - int(r["ref_val"])) / int(r["ref_val"]) * 100.0 for r in rows if int(r["ref_val"]) > 0]
        c30 = [(int(r["cp_ms"]) - int(r["ref_val"])) / int(r["ref_val"]) * 100.0 for r in rows if int(r["cp_ms"]) > 0 and int(r["ref_val"]) > 0]
        labels.append(f"J30 (n={len(rows)})\nso với OPT")
        ours.append(statistics.mean(o30))
        cps.append(statistics.mean(c30) if c30 else 0.0)
    if j120_csv.exists():
        with j120_csv.open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        o120 = [(int(r["our_ms"]) - int(r["cpm_lb"])) / int(r["cpm_lb"]) * 100.0 for r in rows]
        c120 = [(int(r["cp_ms"]) - int(r["cpm_lb"])) / int(r["cpm_lb"]) * 100.0 for r in rows if int(r["cp_ms"]) > 0]
        labels.append(f"J120 (n={len(rows)})\nso với LB_CPM")
        ours.append(statistics.mean(o120))
        cps.append(statistics.mean(c120) if c120 else 0.0)

    x = np.arange(len(labels))
    w = 0.34
    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    b1 = ax.bar(x - w / 2, ours, w, label="Tự cài đặt (RBRS+SGS+FBI, ≤5.000 lịch)", color="#4f46e5")
    b2 = ax.bar(x + w / 2, cps, w, label="OR-Tools CP-SAT (cùng giới hạn thời gian)", color="#10b981")
    ax.bar_label(b1, fmt="%.2f%%", padding=3, fontsize=8.5)
    ax.bar_label(b2, fmt="%.2f%%", padding=3, fontsize=8.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Sai lệch trung bình (%) — càng thấp càng tốt")
    ax.set_title("Thực nghiệm N1: So sánh trên bộ chuẩn chính thức PSPLIB")
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_n1_psplib.png")
    plt.close(fig)


def make_srcpsp_chart() -> None:
    """Biểu đồ minh họa Hướng mở rộng SRCPSP theo mức độ bất định CV."""
    inst = generate_synthetic_rcpsp(n_real_jobs=30, seed=43, tightness=0.7)
    cvs = [0.15, 0.30, 0.50]
    series: dict[str, list[float]] = {"RB_det_FBI": [], "List_LFT": [], "List_FBI": []}
    for cv in cvs:
        r = solve_stochastic_rcpsp(inst, n_scenarios=250, cv=cv, distribution="lognormal", seed=42)
        for k in series:
            series[k].append(r.policies[k]["mean"])

    fig, ax = plt.subplots(figsize=(6.8, 3.7))
    styles = [("RB_det_FBI", "#e11d48", "o"), ("List_LFT", "#f59e0b", "s"), ("List_FBI", "#4f46e5", "^")]
    for key, color, marker in styles:
        ax.plot(cvs, series[key], marker=marker, color=color, linewidth=2.1, markersize=7, label=key)
    ax.set_xticks(cvs)
    ax.set_title("Hướng mở rộng SRCPSP: Kỳ vọng makespan theo hệ số biến thiên CV (Log-normal)")
    ax.set_xlabel("Hệ số biến thiên thời lượng (CV)")
    ax.set_ylabel("Makespan trung bình (250 kịch bản)")
    ax.legend(fontsize=8.5)
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_srcpsp_cv.png")
    plt.close(fig)


def make_r8_chart() -> None:
    """Biểu đồ cột từ số liệu R8 nếu file kết quả đã có."""
    md_path = ROOT_DIR / "experiments" / "results_r8_profile.md"
    if not md_path.exists():
        return
    text = md_path.read_text(encoding="utf-8")
    import re

    m_noc = re.search(r"update_progress` \(chưa cache\) \| \*\*([\d.]+)\*\*", text)
    m_cac = re.search(r"update_progress` \(có `topo_order_cache`\) \| \*\*([\d.]+)\*\*", text)
    m_bef = re.search(r"Trước tối ưu \(`_baseline_serial_sgs`\) \| ([\d.]+)", text)
    m_aft = re.search(r"Sau tối ưu \(`core\.rcpsp\.serial_sgs`\) \| \*\*([\d.]+)\*\*", text)
    if not (m_noc and m_cac and m_bef and m_aft):
        return

    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.4))
    b1 = axes[0].bar(["Chưa cache", "Có topo cache"], [float(m_noc.group(1)), float(m_cac.group(1))], color=["#94a3b8", "#4f46e5"])
    axes[0].bar_label(b1, fmt="%.1f ms", padding=3, fontsize=8.5)
    axes[0].set_title("update_progress (20.000 việc)")
    axes[0].set_ylabel("Trung vị thời gian (ms)")

    b2 = axes[1].bar(["Trước (O(n²))", "Sau (min-heap)"], [float(m_bef.group(1)), float(m_aft.group(1))], color=["#94a3b8", "#10b981"])
    axes[1].bar_label(b2, fmt="%.1f ms", padding=3, fontsize=8.5)
    axes[1].set_title("serial_sgs (20×120 việc)")

    fig.suptitle("Thực nghiệm R8: Hiệu quả trước và sau tối ưu hóa (trung vị 15 lần đo)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(OUT_DIR / "fig_r8_speedup.png")
    plt.close(fig)


def main() -> None:
    make_pert_chart()
    make_crashing_chart()
    make_n1_chart()
    make_srcpsp_chart()
    make_r8_chart()
    print(f"Đã sinh biểu đồ tại: {OUT_DIR}")


if __name__ == "__main__":
    main()
