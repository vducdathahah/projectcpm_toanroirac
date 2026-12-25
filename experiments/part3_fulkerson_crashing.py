import math   # type: ignore
from collections import deque   # type: ignore
import numpy as np   # type: ignore
import networkx as nx   # type: ignore
from scipy.optimize import linprog   # type: ignore


class FulkersonCrashing:
    def __init__(self, nodes, arcs, source, sink):
        """
        nodes: danh sách các nút của mạng AoA
        arcs: danh sách các cung {'name', 'u', 'v', 'l', 'u_dur', 'c'}
        """
        self.nodes = list(nodes)
        self.arcs = [dict(a) for a in arcs]
        self.source = source
        self.sink = sink

    def _initial_potentials(self, eps=1e-9):
        t = {node: -math.inf for node in self.nodes}
        t[self.source] = 0.0
        for _ in range(len(self.nodes) - 1):
            updated = False
            for a in self.arcs:
                u, v, dur = a["u"], a["v"], float(a["u_dur"])
                if t[u] > -math.inf and t[u] + dur > t[v] + eps:
                    t[v] = t[u] + dur
                    updated = True
            if not updated:
                break
        return t

    def _build_admissible_residual(self, t, f1, f2, eps=1e-9):
        adj = {node: [] for node in self.nodes}
        for idx, a in enumerate(self.arcs):
            u, v = a["u"], a["v"]
            l_dur, u_dur, c = float(a["l"]), float(a["u_dur"]), float(a["c"])
            dt = t[v] - t[u]

            if abs(u_dur - l_dur) <= eps:
                if abs(dt - l_dur) <= eps:
                    adj[u].append((v, math.inf, idx, "fwd_f2"))
                    if f2[idx] > eps:
                        adj[v].append((u, f2[idx], idx, "bwd_f2"))
            else:
                if abs(dt - u_dur) <= eps:
                    if c - f1[idx] > eps:
                        adj[u].append((v, c - f1[idx], idx, "fwd_f1"))
                    if f1[idx] > eps:
                        adj[v].append((u, f1[idx], idx, "bwd_f1"))
                elif abs(dt - l_dur) <= eps:
                    adj[u].append((v, math.inf, idx, "fwd_f2"))
                    if f2[idx] > eps:
                        adj[v].append((u, f2[idx], idx, "bwd_f2"))
        return adj

    def _bfs_augmenting_path(self, adj, eps=1e-9):
        parent = {self.source: None}
        q = deque([self.source])
        while q:
            x = q.popleft()
            for (y, cap, idx, kind) in adj[x]:
                if y not in parent and cap > eps:
                    parent[y] = (x, cap, idx, kind)
                    if y == self.sink:
                        path = []
                        bottleneck = math.inf
                        curr = self.sink
                        while curr != self.source:
                            px, pcap, pidx, pkind = parent[curr]
                            path.append((px, curr, pcap, pidx, pkind))
                            bottleneck = min(bottleneck, pcap)
                            curr = px
                        path.reverse()
                        return path, bottleneck, None
                    q.append(y)
        return None, 0.0, set(parent.keys())

    def solve(self, eps=1e-9):
        m = len(self.arcs)
        t = self._initial_potentials(eps)
        f1, f2 = [0.0] * m, [0.0] * m
        flow_val, total_cost = 0.0, 0.0

        def get_y(t_vec):
            return {
                a["name"]: min(float(a["u_dur"]), max(float(a["l"]), t_vec[a["v"]] - t_vec[a["u"]]))
                for a in self.arcs
            }

        breakpoints = [{"duration": t[self.sink] - t[self.source], "cost": 0.0, "durations": get_y(t)}]
        steps = []

        while True:
            # PHA 1: Max-Flow trên mạng thặng dư bảo toàn CS (Edmonds-Karp)
            while True:
                adj = self._build_admissible_residual(t, f1, f2, eps)
                path, bottleneck, S = self._bfs_augmenting_path(adj, eps)
                if path is None:
                    break
                if math.isinf(bottleneck):
                    return {
                        "breakpoints": breakpoints,
                        "steps": steps,
                        "lambda_max": breakpoints[0]["duration"],
                        "lambda_min": breakpoints[-1]["duration"],
                        "max_crash_cost": breakpoints[-1]["cost"],
                    }
                for (_, _, _, pidx, pkind) in path:
                    if pkind == "fwd_f1":   f1[pidx] += bottleneck
                    elif pkind == "fwd_f2": f2[pidx] += bottleneck
                    elif pkind == "bwd_f1": f1[pidx] -= bottleneck
                    elif pkind == "bwd_f2": f2[pidx] -= bottleneck
                flow_val += bottleneck

            # PHA 2: Cập nhật thế đỉnh theo Lát cắt cực tiểu (S, S_bar)
            S_bar = set(self.nodes) - S
            theta = math.inf
            crashed, uncrashed = [], []

            for a in self.arcs:
                u, v = a["u"], a["v"]
                l_dur, u_dur = float(a["l"]), float(a["u_dur"])
                dt = t[v] - t[u]
                if u in S and v in S_bar:
                    if dt > u_dur + eps:
                        theta = min(theta, dt - u_dur)
                    elif dt > l_dur + eps:
                        theta = min(theta, dt - l_dur)
                        crashed.append(a["name"])
                elif u in S_bar and v in S:
                    if dt < u_dur - eps:
                        theta = min(theta, u_dur - dt)
                        uncrashed.append(a["name"])

            if math.isinf(theta) or theta <= eps:
                break

            # Đối chứng NetworkX minimum_cut trên đồ thị thặng dư (phải == 0)
            nx_res_cut = self._verify_residual_cut_nx(t, f1, f2, eps)

            for node in S_bar:
                t[node] -= theta

            total_cost += flow_val * theta
            new_T = t[self.sink] - t[self.source]

            steps.append({
                "from_T": new_T + theta, "to_T": new_T, "theta": theta,
                "slope": flow_val, "total_cost": total_cost,
                "S": sorted(S), "S_bar": sorted(S_bar),
                "crashed": crashed, "uncrashed": uncrashed,
                "nx_res_cut": nx_res_cut,
            })
            breakpoints.append({"duration": new_T, "cost": total_cost, "durations": get_y(t)})

        return {
            "breakpoints": breakpoints,
            "steps": steps,
            "lambda_max": breakpoints[0]["duration"],
            "lambda_min": breakpoints[-1]["duration"],
            "max_crash_cost": breakpoints[-1]["cost"],
        }

    def _verify_residual_cut_nx(self, t, f1, f2, eps=1e-9):
        G_res = nx.DiGraph()
        G_res.add_nodes_from(self.nodes)
        adj = self._build_admissible_residual(t, f1, f2, eps)
        for u in adj:
            for (v, cap, _, _) in adj[u]:
                c_val = 1e9 if math.isinf(cap) else cap
                if G_res.has_edge(u, v):
                    G_res[u][v]["capacity"] += c_val
                else:
                    G_res.add_edge(u, v, capacity=c_val)
        cut_val, _ = nx.minimum_cut(G_res, self.source, self.sink, capacity="capacity")
        return cut_val

    def evaluate_curve(self, result, target_T):
        bps = result["breakpoints"]
        if target_T >= bps[0]["duration"] - 1e-9:
            return 0.0
        if target_T < bps[-1]["duration"] - 1e-9:
            return math.inf
        for i in range(len(bps) - 1):
            t_hi, c_hi = bps[i]["duration"], bps[i]["cost"]
            t_lo, c_lo = bps[i + 1]["duration"], bps[i + 1]["cost"]
            if t_lo - 1e-9 <= target_T <= t_hi + 1e-9:
                ratio = (t_hi - target_T) / (t_hi - t_lo)
                return c_hi + ratio * (c_lo - c_hi)
        return math.inf

    def verify_with_highs_lp(self, target_T):
        """Đối chứng Primal LP bằng HiGHS."""
        n_nodes, n_arcs = len(self.nodes), len(self.arcs)
        idx = {node: i for i, node in enumerate(self.nodes)}
        num_vars = n_nodes + n_arcs

        c_obj = np.zeros(num_vars)
        const_term = 0.0
        bounds = [(None, None)] * n_nodes
        for k, a in enumerate(self.arcs):
            l_dur, u_dur, c_val = float(a["l"]), float(a["u_dur"]), float(a["c"])
            bounds.append((l_dur, u_dur))
            if u_dur > l_dur + 1e-9 and not math.isinf(c_val):
                c_obj[n_nodes + k] = -c_val
                const_term += c_val * u_dur

        A_ub, b_ub = [], []
        for k, a in enumerate(self.arcs):
            row = np.zeros(num_vars)
            row[idx[a["u"]]] = 1.0
            row[idx[a["v"]]] = -1.0
            row[n_nodes + k] = 1.0
            A_ub.append(row)
            b_ub.append(0.0)

        row_T = np.zeros(num_vars)
        row_T[idx[self.sink]] = 1.0
        row_T[idx[self.source]] = -1.0
        A_ub.append(row_T)
        b_ub.append(float(target_T))

        A_eq = np.zeros((1, num_vars))
        A_eq[0, idx[self.source]] = 1.0

        res = linprog(
            c_obj, A_ub=np.array(A_ub), b_ub=np.array(b_ub),
            A_eq=A_eq, b_eq=np.array([0.0]), bounds=bounds, method="highs"
        )
        return None if not res.success else float(res.fun + const_term)

    def verify_dual_with_networkx_mcf(self, target_T):
        """Đối chứng Bài toán Đối ngẫu bằng NetworkX Minimum-Cost Circulation."""
        SCALE = 100
        BIG_CAP = 10**6
        G = nx.MultiDiGraph()
        for node in self.nodes:
            G.add_node(node, demand=0)
        for idx, a in enumerate(self.arcs):
            u, v = a["u"], a["v"]
            l_i = int(round(a["l"] * SCALE))
            u_i = int(round(a["u_dur"] * SCALE))
            if abs(a["u_dur"] - a["l"]) <= 1e-9 or math.isinf(a["c"]):
                G.add_edge(u, v, key=f"f2_{idx}", capacity=BIG_CAP, weight=-l_i)
            else:
                G.add_edge(u, v, key=f"f1_{idx}", capacity=int(round(a["c"])), weight=-u_i)
                G.add_edge(u, v, key=f"f2_{idx}", capacity=BIG_CAP, weight=-l_i)
        G.add_edge(self.sink, self.source, key="ret", capacity=BIG_CAP, weight=int(round(target_T * SCALE)))

        flow_cost, flow_dict = nx.network_simplex(G)
        if flow_dict[self.sink][self.source]["ret"] >= BIG_CAP:
            return None
        return -flow_cost / SCALE


if __name__ == "__main__":
    print("=" * 72)
    print("PHẦN 3 (T6): CRASHING FULKERSON vs HiGHS LP vs NetworkX MCF")
    print("=" * 72)
    nodes_w = [1, 2, 3, 4]
    arcs_w = [
        {"name": "A", "u": 1, "v": 2, "l": 2, "u_dur": 5, "c": 3},
        {"name": "B", "u": 1, "v": 3, "l": 4, "u_dur": 7, "c": 10},
        {"name": "C", "u": 2, "v": 3, "l": 1, "u_dur": 4, "c": 1},
        {"name": "D", "u": 2, "v": 4, "l": 4, "u_dur": 7, "c": 10},
        {"name": "E", "u": 3, "v": 4, "l": 2, "u_dur": 5, "c": 3},
    ]

    fc = FulkersonCrashing(nodes_w, arcs_w, source=1, sink=4)
    res_fc = fc.solve()
    for i, st in enumerate(res_fc["steps"], 1):
        print(
            f"  Bước {i}: T {st['from_T']:4.1f}->{st['to_T']:4.1f} | slope={st['slope']:4.1f} | "
            f"Cost={st['total_cost']:5.1f} | Crash={st['crashed']} | Uncrash={st['uncrashed']} | "
            f"NX_res_cut={st['nx_res_cut']:.1e}"
        )

    print("\nBảng đối chứng trên toàn bộ đường cong Pareto:")
    for T in [14.0, 13.0, 12.0, 11.0, 10.5, 10.0, 9.0, 8.0, 7.0, 6.0, 5.5]:
        c_f = fc.evaluate_curve(res_fc, T)
        c_lp = fc.verify_with_highs_lp(T)
        c_nx = fc.verify_dual_with_networkx_mcf(T)
        if c_lp is None:
            print(f"  T={T:4.1f} | Fulkerson=INFEASIBLE | HiGHS=INFEASIBLE | NX_MCF={c_nx}")
        else:
            print(
                f"  T={T:4.1f} | Fulkerson={c_f:6.2f} | HiGHS={c_lp:6.2f} | NX_MCF={c_nx:6.2f} | "
                f"|F-LP|={abs(c_f - c_lp):.1e} | |F-NX|={abs(c_f - c_nx):.1e}"
            )