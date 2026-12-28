"""I/O utilities: PSPLIB (.sm) parser, JSON serializer, and seeded generators."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Union

from .models import (
    GeneralizedConstraint,
    PrecedenceEdge,
    Project,
    RCPSPInstance,
    Task,
)


def parse_psplib_sm(source: Union[str, Path]) -> RCPSPInstance:
    """Parse a standard Single-Mode PSPLIB (.sm) file (J30/J60/J90/J120).

    `source` is a file path, or the file's text when it spans several lines.
    """
    if isinstance(source, str) and "\n" in source:
        return parse_psplib_text(source)
    path = Path(source)
    if path.exists():
        return parse_psplib_text(
            path.read_text(encoding="utf-8", errors="ignore"), name=path.stem
        )
    return parse_psplib_text(str(source))


def _section_index(lines: list[str], header: str) -> int:
    for i, ln in enumerate(lines):
        if ln.startswith(header):
            return i
    raise ValueError(f"thiếu mục '{header}'")


def parse_psplib_text(text: str, name: str = "inline_psplib") -> RCPSPInstance:
    """Parse PSPLIB (.sm) text. Never touches the filesystem (safe for API input)."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    num_jobs = 0
    horizon = 0
    num_res = 0
    for ln in lines:
        if ln.startswith("jobs (incl. supersource/sink"):
            num_jobs = int(ln.split(":")[-1].strip())
        elif ln.startswith("horizon"):
            horizon = int(ln.split(":")[-1].strip())
        elif ln.startswith("- renewable"):
            m = re.search(r":\s*(\d+)", ln)
            if m:
                num_res = int(m.group(1))

    # Kiểm tra header trước khi cấp phát mảng tránh IndexError / index âm
    if num_jobs < 1:
        raise ValueError("không đọc được số công việc (jobs)")
    if num_res < 0:
        raise ValueError(f"số lượng tài nguyên không hợp lệ: {num_res}")

    # Parse PRECEDENCE RELATIONS
    succ_idx = _section_index(lines, "PRECEDENCE RELATIONS")
    req_idx = _section_index(lines, "REQUESTS/DURATIONS")
    cap_idx = _section_index(lines, "RESOURCEAVAILABILITIES")
    if not (succ_idx < req_idx < cap_idx):
        raise ValueError("thứ tự các mục PSPLIB không hợp lệ")

    successors: list[list[int]] = [[] for _ in range(num_jobs)]
    for ln in lines[succ_idx + 2 : req_idx]:
        if ln.startswith("*"):
            break
        parts = [int(x) for x in ln.split()]
        if len(parts) < 3:
            continue
        job = parts[0] - 1  # convert 1-based PSPLIB IDs to 0-based
        if not (0 <= job < num_jobs):
            raise ValueError(f"mã công việc ngoài phạm vi: {parts[0]} (cần 1..{num_jobs})")
        n_succ = parts[2]
        if n_succ < 0 or len(parts) < 3 + n_succ:
            raise ValueError(f"dòng quan hệ của công việc {parts[0]} thiếu dữ liệu hậu nhiệm")
        succ_list: list[int] = []
        for raw_s in parts[3 : 3 + n_succ]:
            s = raw_s - 1
            if not (0 <= s < num_jobs):
                raise ValueError(f"mã hậu nhiệm ngoài phạm vi: {raw_s} (cần 1..{num_jobs})")
            succ_list.append(s)
        successors[job] = succ_list

    # Parse REQUESTS/DURATIONS
    durations = [0] * num_jobs
    demands: list[list[int]] = [[0] * num_res for _ in range(num_jobs)]
    for ln in lines[req_idx + 3 : cap_idx]:
        if ln.startswith("*") or ln.startswith("-"):
            continue
        parts = [int(x) for x in ln.split()]
        if len(parts) < 3 + num_res:
            continue
        job = parts[0] - 1
        if not (0 <= job < num_jobs):
            raise ValueError(f"mã công việc ngoài phạm vi ở REQUESTS/DURATIONS: {parts[0]}")
        dur = parts[2]
        req_vals = parts[3 : 3 + num_res]
        if dur < 0:
            raise ValueError(f"công việc {parts[0]} có thời lượng âm: {dur}")
        if any(r < 0 for r in req_vals):
            raise ValueError(f"công việc {parts[0]} có nhu cầu tài nguyên âm")
        durations[job] = dur
        demands[job] = req_vals

    # Parse RESOURCEAVAILABILITIES
    if cap_idx + 2 >= len(lines):
        raise ValueError("thiếu dòng giá trị sức chứa tài nguyên")
    capacities = [int(x) for x in lines[cap_idx + 2].split()[:num_res]]

    if len(capacities) != num_res:
        raise ValueError(f"cần {num_res} sức chứa tài nguyên, đọc được {len(capacities)}")
    if any(c < 0 for c in capacities):
        raise ValueError("sức chứa tài nguyên không được âm")
    for j, req in enumerate(demands):
        for k, r in enumerate(req):
            if r > capacities[k]:
                raise ValueError(
                    f"công việc {j + 1} cần R{k + 1} = {r}, vượt sức chứa {capacities[k]}"
                )

    return RCPSPInstance(
        name=name,
        num_jobs=num_jobs,
        durations=durations,
        successors=successors,
        demands=demands,
        capacities=capacities,
        horizon=horizon,
        names=[
            "Bắt đầu (ảo)" if j == 0 else ("Kết thúc (ảo)" if j == num_jobs - 1 else f"J{j}")
            for j in range(num_jobs)
        ],
    )


def project_to_dict(project: Project) -> dict:
    return {
        "name": project.name,
        "resource_capacities": list(project.resource_capacities),
        "resource_names": list(project.resource_names),
        "tasks": [
            {
                "id": t.id,
                "name": t.name,
                "duration": t.duration,
                "optimistic": t.optimistic,
                "most_likely": t.most_likely,
                "pessimistic": t.pessimistic,
                "crash_duration": t.crash_duration,
                "crash_cost_per_unit": t.crash_cost_per_unit,
                "resources": list(t.resources),
            }
            for t in project.tasks
        ],
        "edges": [{"u": e.u, "v": e.v, "lag": e.lag} for e in project.edges],
        "constraints": [
            {
                "u": c.u,
                "v": c.v,
                "rel": c.rel,
                "min_lag": c.min_lag,
                "max_lag": c.max_lag,
                "label": c.label,
            }
            for c in project.constraints
        ],
    }


def dict_to_project(data: dict) -> Project:
    tasks = [
        Task(
            id=int(t["id"]),
            name=str(t["name"]),
            duration=float(t["duration"]),
            optimistic=t.get("optimistic"),
            most_likely=t.get("most_likely"),
            pessimistic=t.get("pessimistic"),
            crash_duration=t.get("crash_duration"),
            crash_cost_per_unit=float(t.get("crash_cost_per_unit", 0.0)),
            resources=tuple(int(x) for x in t.get("resources", [])),
        )
        for t in data["tasks"]
    ]
    # Support legacy preds list if edges not provided
    if "edges" in data:
        edges = [
            PrecedenceEdge(u=int(e["u"]), v=int(e["v"]), lag=float(e.get("lag", 0.0)))
            for e in data["edges"]
        ]
    else:
        edges = []
        for t in data["tasks"]:
            for p in t.get("preds", []):
                edges.append(PrecedenceEdge(u=int(p), v=int(t["id"]), lag=0.0))

    constraints = [
        GeneralizedConstraint(
            u=int(c["u"]),
            v=int(c["v"]),
            rel=c.get("rel", "FS"),
            min_lag=c.get("min_lag"),
            max_lag=c.get("max_lag"),
            label=str(c.get("label", "")),
        )
        for c in data.get("constraints", [])
    ]
    return Project(
        name=str(data.get("name", "Unnamed Project")),
        tasks=tasks,
        edges=edges,
        constraints=constraints,
        resource_capacities=tuple(int(x) for x in data.get("resource_capacities", [])),
        resource_names=tuple(str(x) for x in data.get("resource_names", [])),
    )


def save_project_json(project: Project, path: Union[str, Path]) -> None:
    Path(path).write_text(
        json.dumps(project_to_dict(project), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_project_json(path: Union[str, Path]) -> Project:
    return dict_to_project(json.loads(Path(path).read_text(encoding="utf-8")))


def project_to_rcpsp(project: Project) -> RCPSPInstance:
    """Convert a Project with integer durations/resources to RCPSPInstance."""
    id_list = sorted(t.id for t in project.tasks)
    idx_of = {tid: i for i, tid in enumerate(id_list)}
    n = len(id_list)
    tmap = project.task_map()
    K = len(project.resource_capacities)
    durations = [int(round(tmap[tid].duration)) for tid in id_list]
    demands = [
        (list(tmap[tid].resources) + [0] * K)[:K] if tmap[tid].resources else [0] * K
        for tid in id_list
    ]
    succ_sets: list[set[int]] = [set() for _ in range(n)]
    for e in project.edges:
        succ_sets[idx_of[e.u]].add(idx_of[e.v])
    succs = [sorted(s) for s in succ_sets]
    return RCPSPInstance(
        name=project.name,
        num_jobs=n,
        durations=durations,
        successors=succs,
        demands=demands,
        capacities=list(project.resource_capacities),
        horizon=sum(durations),
        names=[tmap[tid].name for tid in id_list],
    )


def generate_random_dag_project(
    n_real_tasks: int,
    *,
    edge_prob: float = 0.25,
    seed: int = 42,
    max_duration: int = 10,
    with_pert: bool = True,
    with_crashing: bool = True,
    num_resources: int = 2,
    max_indegree_sample: int | None = None,
) -> Project:
    """Generate a connected DAG with dummy source 0 and dummy sink n+1 (seeded).

    When `max_indegree_sample` is set (for huge graphs like n = 20,000), samples
    at most k predecessors per node so runtime and edges stay O(n * k).
    """
    rng = random.Random(seed)
    tasks: list[Task] = [
        Task(id=0, name="Bắt đầu (ảo)", duration=0.0, optimistic=0.0, most_likely=0.0, pessimistic=0.0, crash_duration=0.0, crash_cost_per_unit=0.0, resources=tuple([0] * num_resources))
    ]
    for j in range(1, n_real_tasks + 1):
        d = float(rng.randint(1, max_duration))
        a = max(0.0, d - rng.randint(0, max(1, int(d // 2)))) if with_pert else None
        b = d + rng.randint(0, max(1, int(d))) if with_pert else None
        crash_d = max(1.0, d - rng.randint(0, max(1, int(d // 2)))) if with_crashing else None
        cost = float(rng.randint(2, 20) * 10) if with_crashing else 0.0
        res = tuple(rng.randint(0, 4) for _ in range(num_resources))
        tasks.append(
            Task(
                id=j,
                name=f"CV {j}",
                duration=d,
                optimistic=a,
                most_likely=d if with_pert else None,
                pessimistic=b,
                crash_duration=crash_d,
                crash_cost_per_unit=cost,
                resources=res,
            )
        )
    tasks.append(
        Task(id=n_real_tasks + 1, name="Kết thúc (ảo)", duration=0.0, optimistic=0.0, most_likely=0.0, pessimistic=0.0, crash_duration=0.0, crash_cost_per_unit=0.0, resources=tuple([0] * num_resources))
    )

    edges: list[PrecedenceEdge] = []
    has_pred = [False] * (n_real_tasks + 2)
    has_succ = [False] * (n_real_tasks + 2)

    if max_indegree_sample is not None:
        for v in range(1, n_real_tasks + 1):
            lo = max(1, v - max_indegree_sample * 4)
            pool = list(range(lo, v))
            if pool:
                k = rng.randint(1, min(max_indegree_sample, len(pool)))
                for u in rng.sample(pool, k):
                    edges.append(PrecedenceEdge(u=u, v=v))
                    has_pred[v] = True
                    has_succ[u] = True
    else:
        for u in range(1, n_real_tasks + 1):
            for v in range(u + 1, n_real_tasks + 1):
                if rng.random() < edge_prob:
                    edges.append(PrecedenceEdge(u=u, v=v))
                    has_pred[v] = True
                    has_succ[u] = True

    for j in range(1, n_real_tasks + 1):
        if not has_pred[j]:
            edges.append(PrecedenceEdge(u=0, v=j))
        if not has_succ[j]:
            edges.append(PrecedenceEdge(u=j, v=n_real_tasks + 1))

    caps = tuple(max(4, rng.randint(6, 10)) for _ in range(num_resources))
    return Project(
        name=f"Random DAG n={n_real_tasks} seed={seed}",
        tasks=tasks,
        edges=edges,
        resource_capacities=caps,
        resource_names=tuple(f"R{k+1}" for k in range(num_resources)),
    )


def generate_synthetic_rcpsp(
    n_real_jobs: int = 30,
    *,
    num_resources: int = 4,
    edge_prob: float = 0.22,
    seed: int = 42,
    tightness: float = 0.5,
) -> RCPSPInstance:
    """Generate a PSPLIB-like synthetic single-mode RCPSP instance (seeded).

    Note: labeled explicitly as SYNTHETIC (not official PSPLIB J30/J120).
    `tightness` in [0, 1] controls resource scarcity (higher = tighter R_k).
    """
    rng = random.Random(seed)
    n = n_real_jobs + 2
    durations = [0] + [rng.randint(1, 10) for _ in range(n_real_jobs)] + [0]
    demands = [[0] * num_resources]
    for _ in range(n_real_jobs):
        demands.append([rng.randint(0, 10) if rng.random() < 0.7 else 0 for _ in range(num_resources)])
    demands.append([0] * num_resources)

    succs: list[list[int]] = [[] for _ in range(n)]
    has_pred = [False] * n
    has_succ = [False] * n
    for u in range(1, n_real_jobs + 1):
        for v in range(u + 1, n_real_jobs + 1):
            if rng.random() < edge_prob:
                succs[u].append(v)
                has_pred[v] = True
                has_succ[u] = True
    for j in range(1, n_real_jobs + 1):
        if not has_pred[j]:
            succs[0].append(j)
        if not has_succ[j]:
            succs[j].append(n - 1)

    caps: list[int] = []
    for k in range(num_resources):
        max_req = max(demands[j][k] for j in range(n))
        # Interpolate between tight capacity (max_req) and generous (2.5 * max_req)
        cap = max(max_req, int(round(max_req * (2.5 - 1.5 * tightness))))
        caps.append(max(1, cap))

    return RCPSPInstance(
        name=f"synth_j{n_real_jobs}_s{seed}",
        num_jobs=n,
        durations=durations,
        successors=succs,
        demands=demands,
        capacities=caps,
        horizon=sum(durations),
        names=["Bắt đầu (ảo)"] + [f"J{j}" for j in range(1, n_real_jobs + 1)] + ["Kết thúc (ảo)"],
    )