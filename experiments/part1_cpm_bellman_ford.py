import math   # type: ignore
import numpy as np   # type: ignore
import networkx as nx   # type: ignore
from scipy.optimize import linprog   # type: ignore


class GeneralizedCPM:
    def __init__(self, durations, relations):
        """
        durations: dict {task: duration}
        relations: list of (u, v, rel_type, lag_type, lag)
            rel_type in {'FS', 'SS', 'FF', 'SF'}
            lag_type in {'min', 'max'}
        """
        self.durations = {k: float(v) for k, v in durations.items()}
        self.tasks = list(durations.keys())
        self.relations = list(relations)
        self.SRC = "__SRC__"
        self.SNK = "__SNK__"
        self.nodes = [self.SRC] + self.tasks + [self.SNK]
        self.edges = self._build_potential_graph()

    def _build_potential_graph(self):
        edges = []
        for t in self.tasks:
            edges.append((self.SRC, t, 0.0, f"SRC->{t}"))
            edges.append((t, self.SNK, self.durations[t], f"{t}->SNK"))

        for (u, v, rtype, ltype, L) in self.relations:
            du, dv, L = self.durations[u], self.durations[v], float(L)
            if ltype == "min":
                if rtype == "FS":   w = du + L
                elif rtype == "SS": w = L
                elif rtype == "FF": w = du - dv + L
                elif rtype == "SF": w = L - dv
                else: raise ValueError(f"Unknown rel_type: {rtype}")
                edges.append((u, v, w, f"{u}-{v}:{rtype}_min({L})"))
            elif ltype == "max":
                if rtype == "FS":   w = -(du + L)
                elif rtype == "SS": w = -L
                elif rtype == "FF": w = dv - du - L
                elif rtype == "SF": w = dv - L
                else: raise ValueError(f"Unknown rel_type: {rtype}")
                edges.append((v, u, w, f"{u}-{v}:{rtype}_max({L})"))
            else:
                raise ValueError(f"Unknown lag_type: {ltype}")
        return edges

    def solve_bellman_ford(self, eps=1e-9):
        n = len(self.nodes)
        # Forward pass (ES - Longest Path)
        ES = {u: -math.inf for u in self.nodes}
        parent = {u: None for u in self.nodes}
        ES[self.SRC] = 0.0

        for _ in range(n - 1):
            updated = False
            for u, v, w, _ in self.edges:
                if ES[u] > -math.inf and ES[u] + w > ES[v] + eps:
                    ES[v] = ES[u] + w
                    parent[v] = u
                    updated = True
            if not updated:
                break

        # Kiểm tra chu trình dương (vòng thứ n)
        for u, v, w, _ in self.edges:
            if ES[u] > -math.inf and ES[u] + w > ES[v] + eps:
                curr = v
                for _ in range(n):
                    curr = parent[curr]
                cycle = [curr]
                nxt = parent[curr]
                while nxt != curr and nxt is not None:
                    cycle.append(nxt)
                    nxt = parent[nxt]
                cycle.append(curr)
                cycle.reverse()
                return {"feasible": False, "positive_cycle": cycle}

        makespan = ES[self.SNK]

        # Backward pass (LS - Shortest Path trên đồ thị đảo ngược trọng số -w)
        LS = {u: math.inf for u in self.nodes}
        LS[self.SNK] = makespan
        for _ in range(n - 1):
            updated = False
            for u, v, w, _ in self.edges:
                if LS[v] < math.inf and LS[v] - w < LS[u] - eps:
                    LS[u] = LS[v] - w
                    updated = True
            if not updated:
                break

        EF = {t: ES[t] + self.durations[t] for t in self.tasks}
        LF = {t: LS[t] + self.durations[t] for t in self.tasks}
        TF = {t: LS[t] - ES[t] for t in self.tasks}
        critical = [t for t in self.tasks if abs(TF[t]) <= 1e-6]

        return {
            "feasible": True,
            "makespan": makespan,
            "ES": {t: ES[t] for t in self.tasks},
            "EF": EF,
            "LS": {t: LS[t] for t in self.tasks},
            "LF": LF,
            "TF": TF,
            "critical_tasks": critical,
        }

    def verify_with_networkx(self):
        G = nx.DiGraph()
        for u, v, w, _ in self.edges:
            neg_w = -w
            if G.has_edge(u, v):
                G[u][v]["weight"] = min(G[u][v]["weight"], neg_w)
            else:
                G.add_edge(u, v, weight=neg_w)
        try:
            dist = nx.single_source_bellman_ford_path_length(G, self.SRC, weight="weight")
            return {
                "feasible": True,
                "makespan": -dist[self.SNK],
                "ES": {t: -dist[t] for t in self.tasks},
            }
        except nx.NetworkXUnbounded:
            return {"feasible": False}

    def verify_with_highs(self):
        idx = {node: i for i, node in enumerate(self.nodes)}
        m = len(self.nodes)
        A_ub, b_ub = [], []
        for u, v, w, _ in self.edges:
            row = np.zeros(m)
            row[idx[u]] = 1.0
            row[idx[v]] = -1.0
            A_ub.append(row)
            b_ub.append(-w)
        A_ub, b_ub = np.array(A_ub), np.array(b_ub)

        # Tìm ES = min sum(S_i) s.t. S_SRC = 0, S_v - S_u >= w
        A_eq1 = np.zeros((1, m))
        A_eq1[0, idx[self.SRC]] = 1.0
        res_es = linprog(
            np.ones(m), A_ub=A_ub, b_ub=b_ub,
            A_eq=A_eq1, b_eq=np.array([0.0]),
            bounds=[(None, None)] * m, method="highs"
        )
        if not res_es.success:
            return {"feasible": False}

        makespan = float(res_es.x[idx[self.SNK]])
        # Tìm LS = max sum(S_i) s.t. S_SRC = 0, S_SNK = makespan
        A_eq2 = np.zeros((2, m))
        A_eq2[0, idx[self.SRC]] = 1.0
        A_eq2[1, idx[self.SNK]] = 1.0
        res_ls = linprog(
            -np.ones(m), A_ub=A_ub, b_ub=b_ub,
            A_eq=A_eq2, b_eq=np.array([0.0, makespan]),
            bounds=[(None, None)] * m, method="highs"
        )
        return {
            "feasible": True,
            "makespan": makespan,
            "ES": {t: float(res_es.x[idx[t]]) for t in self.tasks},
            "LS": {t: float(res_ls.x[idx[t]]) for t in self.tasks},
        }


if __name__ == "__main__":
    print("=" * 72)
    print("PHẦN 1 (T5): GENERALIZED CPM - BELLMAN-FORD vs NetworkX vs HiGHS")
    print("=" * 72)
    durations_t5 = {"A": 4, "B": 6, "C": 5, "D": 3, "E": 4, "F": 2}
    relations_t5 = [
        ("A", "B", "SS", "min", 2),
        ("A", "C", "FS", "min", 1),
        ("B", "D", "FF", "min", 3),
        ("C", "D", "FS", "max", 1),
        ("B", "C", "SS", "max", 2),  # Max-lag đẩy ES_B từ 2 -> 3
        ("C", "E", "SF", "min", 5),
        ("D", "F", "FS", "min", 0),
        ("E", "F", "FF", "min", 1),
    ]

    cpm = GeneralizedCPM(durations_t5, relations_t5)
    r_bf = cpm.solve_bellman_ford()
    r_nx = cpm.verify_with_networkx()
    r_lp = cpm.verify_with_highs()

    print(f"Makespan: BF={r_bf['makespan']}, NX={r_nx['makespan']}, HiGHS={r_lp['makespan']}")
    print(f"Max |ES_BF - ES_NX| = {max(abs(r_bf['ES'][t] - r_nx['ES'][t]) for t in durations_t5):.2e}")
    print(f"Max |ES_BF - ES_LP| = {max(abs(r_bf['ES'][t] - r_lp['ES'][t]) for t in durations_t5):.2e}")
    print(f"Max |LS_BF - LS_LP| = {max(abs(r_bf['LS'][t] - r_lp['LS'][t]) for t in durations_t5):.2e}")
    print("\nBảng lịch trình:")
    for t in durations_t5:
        print(
            f"  {t}: d={durations_t5[t]}, ES={r_bf['ES'][t]:.1f}, EF={r_bf['EF'][t]:.1f}, "
            f"LS={r_bf['LS'][t]:.1f}, LF={r_bf['LF'][t]:.1f}, TF={r_bf['TF'][t]:.1f}"
        )
    print("Critical tasks:", r_bf["critical_tasks"])

    # Kiểm thử chu trình dương (vô nghiệm)
    cpm_inf = GeneralizedCPM(durations_t5, relations_t5 + [("A", "C", "FS", "max", 0)])
    print("\nInfeasible test (positive cycle):", cpm_inf.solve_bellman_ford())