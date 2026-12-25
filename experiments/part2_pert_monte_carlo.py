import math   # type: ignore
import numpy as np   # type: ignore
import networkx as nx   # type: ignore
from scipy.stats import norm   # type: ignore


def run_pert_and_monte_carlo(tasks_pert, edges_dag, deadline, n_sim=50000, seed=42):
    """
    tasks_pert: dict {task: (a, m, b)} - thời gian lạc quan, khả dĩ nhất, bi quan
    edges_dag: list of (u, v) - quan hệ thứ tự FS trên đồ thị không chu trình
    """
    tasks = list(tasks_pert.keys())
    mu = {t: (a + 4 * m + b) / 6.0 for t, (a, m, b) in tasks_pert.items()}
    var = {t: ((b - a) / 6.0) ** 2 for t, (a, m, b) in tasks_pert.items()}

    G = nx.DiGraph()
    G.add_nodes_from(tasks)
    G.add_edges_from(edges_dag)
    topo = list(nx.topological_sort(G))
    preds = {t: list(G.predecessors(t)) for t in tasks}
    succs = {t: list(G.successors(t)) for t in tasks}

    # 1. PERT giải tích
    ES = {}
    for t in topo:
        ES[t] = max((ES[p] + mu[p] for p in preds[t]), default=0.0)
    makespan_pert = max(ES[t] + mu[t] for t in tasks)

    LF = {}
    for t in reversed(topo):
        LF[t] = min((LF[s] - mu[s] for s in succs[t]), default=makespan_pert)
    TF = {t: (LF[t] - mu[t]) - ES[t] for t in tasks}
    crit_set = {t for t in tasks if abs(TF[t]) <= 1e-9}

    # Liệt kê các đường găng và chọn đường có phương sai lớn nhất
    crit_paths = []
    starts = [t for t in crit_set if not preds[t] and abs(ES[t]) <= 1e-9]
    ends = {t for t in crit_set if abs(ES[t] + mu[t] - makespan_pert) <= 1e-9}

    def dfs(u, path):
        if u in ends:
            crit_paths.append(list(path))
            return
        for v in succs[u]:
            if v in crit_set and abs(ES[u] + mu[u] - ES[v]) <= 1e-9:
                path.append(v)
                dfs(v, path)
                path.pop()

    for s in starts:
        dfs(s, [s])

    best_cp = max(crit_paths, key=lambda p: sum(var[t] for t in p))
    std_pert = math.sqrt(sum(var[t] for t in best_cp))
    prob_pert = float(norm.cdf((deadline - makespan_pert) / std_pert))

    # 2. Mô phỏng Monte Carlo với phân phối Beta-PERT (vectorized)
    rng = np.random.default_rng(seed)
    D = {}
    for t, (a, m, b) in tasks_pert.items():
        if b > a:
            alpha = 1.0 + 4.0 * (m - a) / (b - a)
            beta = 1.0 + 4.0 * (b - m) / (b - a)
            D[t] = a + (b - a) * rng.beta(alpha, beta, size=n_sim)
        else:
            D[t] = np.full(n_sim, float(a))

    ES_mc = {}
    for t in topo:
        ES_mc[t] = (
            np.zeros(n_sim)
            if not preds[t]
            else np.maximum.reduce([ES_mc[p] + D[p] for p in preds[t]])
        )
    EF_mc = {t: ES_mc[t] + D[t] for t in tasks}
    T_mc = np.maximum.reduce([EF_mc[t] for t in tasks])

    LF_mc = {}
    for t in reversed(topo):
        LF_mc[t] = (
            T_mc.copy()
            if not succs[t]
            else np.minimum.reduce([LF_mc[s] - D[s] for s in succs[t]])
        )
    TF_mc = {t: (LF_mc[t] - D[t]) - ES_mc[t] for t in tasks}
    CI = {t: float(np.mean(TF_mc[t] <= 1e-9)) for t in tasks}

    return {
        "pert_mean": makespan_pert,
        "pert_std": std_pert,
        "pert_prob_deadline": prob_pert,
        "pert_cp": best_cp,
        "mc_mean": float(np.mean(T_mc)),
        "mc_std": float(np.std(T_mc, ddof=1)),
        "mc_prob_deadline": float(np.mean(T_mc <= deadline)),
        "merge_bias": float(np.mean(T_mc) - makespan_pert),
        "percentiles": {p: float(np.percentile(T_mc, p)) for p in (50, 80, 90, 95)},
        "criticality_index": CI,
    }


if __name__ == "__main__":
    print("=" * 72)
    print("PHẦN 2: PERT GIẢI TÍCH vs MONTE CARLO (50,000 ITERATIONS)")
    print("=" * 72)
    tasks_pert = {
        "A": (2, 4, 8),
        "B": (3, 5, 11),
        "C": (4, 6, 10),
        "D": (5, 7, 15),
        "E": (2, 4, 6),
        "F": (1, 2, 3),
        "G": (2, 3, 6),
    }
    edges_pert = [
        ("A", "B"), ("A", "C"), ("A", "D"),
        ("B", "E"), ("C", "E"),
        ("D", "F"),
        ("E", "G"), ("F", "G"),
    ]

    pm = run_pert_and_monte_carlo(tasks_pert, edges_pert, deadline=19.0, n_sim=50000, seed=42)
    print(f"PERT: E[T]={pm['pert_mean']:.3f}, Std={pm['pert_std']:.3f}, "
          f"P(T<=19)={pm['pert_prob_deadline']*100:.2f}%, CP={pm['pert_cp']}")
    print(f"MC:   E[T]={pm['mc_mean']:.3f}, Std={pm['mc_std']:.3f}, "
          f"P(T<=19)={pm['mc_prob_deadline']*100:.2f}%")
    print(f"Merge-Event Bias = +{pm['merge_bias']:.3f} ngày")
    print("Percentiles:", {f"P{k}": round(v, 3) for k, v in pm["percentiles"].items()})
    print("Criticality Index (CI):", {k: f"{v*100:.1f}%" for k, v in pm["criticality_index"].items()})