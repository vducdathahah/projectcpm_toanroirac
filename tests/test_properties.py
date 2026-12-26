"""Unit tests & Hypothesis property-based tests for ProjectCPM core invariants (M2, R3, R6)."""

from __future__ import annotations

import math

import pytest
from hypothesis import given, settings, strategies as st

from core import (
    GeneralizedConstraint,
    PrecedenceEdge,
    Project,
    Task,
    ValidationError,
    find_cycle,
    pert_monte_carlo,
    solve_cpm,
    solve_crashing_fulkerson,
    solve_generalized_constraints,
    solve_rcpsp,
    topological_sort,
    update_progress,
    validate_project,
    verify_rcpsp_feasibility,
)
from core.io_psplib import generate_synthetic_rcpsp, project_to_rcpsp
from core.pert import pert_mean_var


def _sample_project_10() -> Project:
    """Dự án mẫu 10 công việc khớp api/main.py (T = 30.0)."""
    tasks = [
        Task(1, "Khảo sát", 4, 2, 4, 6, 2, 10, (2, 1)),
        Task(2, "Kiến trúc", 6, 3, 6, 9, 4, 15, (3, 1)),
        Task(3, "CSDL", 5, 2, 5, 8, 3, 12, (2, 1)),
        Task(4, "Lõi thuật toán", 8, 4, 7, 16, 5, 25, (3, 2)),
        Task(5, "REST API", 6, 3, 5, 13, 4, 20, (2, 2)),
        Task(6, "Frontend", 7, 3, 6, 15, 4, 18, (2, 1)),
        Task(7, "Unit test", 4, 2, 4, 8, 2, 14, (2, 2)),
        Task(8, "Tích hợp", 5, 2, 4, 12, 3, 16, (2, 2)),
        Task(9, "Tài liệu", 4, 2, 3, 10, 2, 8, (1, 1)),
        Task(10, "Bàn giao", 3, 1, 3, 5, 2, 22, (2, 1)),
    ]
    edge_pairs = [
        (1, 2), (1, 3), (2, 4), (3, 4), (3, 5), (2, 6),
        (4, 7), (5, 7), (6, 8), (7, 8), (5, 9), (8, 10), (9, 10),
    ]
    return Project(
        name="Sample 10",
        tasks=tasks,
        edges=[PrecedenceEdge(u, v) for u, v in edge_pairs],
        resource_capacities=(4, 3),
        resource_names=("Dev", "QA"),
    )


@st.composite
def random_dag_projects(draw: st.DrawFn) -> Project:
    n = draw(st.integers(min_value=2, max_value=12))
    durations = draw(
        st.lists(
            st.integers(min_value=0, max_value=20),
            min_size=n,
            max_size=n,
        )
    )
    tasks = [Task(id=i + 1, name=f"T{i+1}", duration=float(d)) for i, d in enumerate(durations)]
    edges: list[PrecedenceEdge] = []
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if draw(st.booleans()):
                lag = float(draw(st.integers(min_value=0, max_value=5)))
                edges.append(PrecedenceEdge(u=u, v=v, lag=lag))
    return Project(name=f"dag_{n}", tasks=tasks, edges=edges)


@given(project=random_dag_projects())
@settings(max_examples=80, deadline=None)
def test_cpm_invariants_t1_t2_t3(project: Project) -> None:
    res = solve_cpm(project)
    order = topological_sort([t.id for t in project.tasks], project.edges)

    assert len(res.topo_order) == len(project.tasks)
    assert len(order) == len(project.tasks)
    assert res.project_duration == pytest.approx(
        max(s.ef for s in res.schedules.values()), abs=1e-9
    )

    for s in res.schedules.values():
        assert s.ef == pytest.approx(s.es + s.duration, abs=1e-9)
        assert s.lf == pytest.approx(s.ls + s.duration, abs=1e-9)
        assert s.total_float == pytest.approx(s.ls - s.es, abs=1e-9)
        assert s.total_float >= -1e-9
        assert -1e-9 <= s.free_float <= s.total_float + 1e-9
        assert s.is_critical == (s.id in res.critical_tasks)

    for e in project.edges:
        assert res.schedules[e.v].es >= res.schedules[e.u].ef + e.lag - 1e-9

    assert len(res.critical_tasks) >= 1

    # Đối chứng CPM chuẩn với Bellman-Ford (T5) khi đổi sang FS min_lag
    proj_fs = Project(
        name=project.name,
        tasks=project.tasks,
        constraints=[
            GeneralizedConstraint(u=e.u, v=e.v, rel="FS", min_lag=e.lag)
            for e in project.edges
        ],
    )
    res_bf = solve_generalized_constraints(proj_fs)
    assert res_bf.feasible
    assert res_bf.project_duration == pytest.approx(res.project_duration, abs=1e-9)


def test_cpm_cycle_detection_and_progress_f5() -> None:
    tasks = [Task(1, "A", 3), Task(2, "B", 4), Task(3, "C", 2)]
    cyclic_edges = [PrecedenceEdge(1, 2), PrecedenceEdge(2, 3), PrecedenceEdge(3, 1)]
    assert find_cycle([1, 2, 3], cyclic_edges) is not None

    cyclic_proj = Project("Cyclic", tasks, edges=cyclic_edges)
    assert not validate_project(cyclic_proj).valid
    with pytest.raises(ValidationError):
        solve_cpm(cyclic_proj)

    sample = _sample_project_10()
    base = solve_cpm(sample)
    assert base.project_duration == 30.0
    assert base.critical_tasks == [1, 2, 4, 7, 8, 10]

    upd = update_progress(
        sample,
        status_date=10.0,
        completed_tasks={1: (0.0, 4.0)},
        in_progress_remaining={2: 3.0},
    )
    assert upd.baseline_duration == 30.0
    assert upd.delta_duration == pytest.approx(upd.project_duration - 30.0, abs=1e-9)


def test_generalized_constraints_t5_feasible_and_conflict() -> None:
    tasks = [Task(1, "A", 4), Task(2, "B", 5), Task(3, "C", 3)]
    proj_ok = Project(
        "GenOK",
        tasks,
        constraints=[
            GeneralizedConstraint(1, 2, rel="SS", min_lag=1.0),
            GeneralizedConstraint(2, 3, rel="FF", min_lag=2.0),
            GeneralizedConstraint(1, 3, rel="FS", min_lag=0.0, max_lag=12.0),
        ],
    )
    ok_res = solve_generalized_constraints(proj_ok)
    assert ok_res.feasible
    assert ok_res.project_duration is not None

    proj_bad = Project(
        "GenBad",
        tasks,
        constraints=[
            GeneralizedConstraint(1, 2, rel="FS", min_lag=2.0),
            GeneralizedConstraint(2, 3, rel="FS", min_lag=2.0),
            GeneralizedConstraint(1, 3, rel="FS", min_lag=0.0, max_lag=1.0),
        ],
    )
    bad_res = solve_generalized_constraints(proj_bad)
    assert not bad_res.feasible
    assert len(bad_res.positive_cycle) >= 2
    assert bad_res.cycle_weight > 0


@pytest.mark.parametrize("dist", ["beta_pert", "triangular"])
def test_pert_properties_t4(dist: str) -> None:
    mu, var = pert_mean_var(2.0, 4.0, 10.0)
    assert 2.0 <= mu <= 10.0
    assert var >= 0.0

    sample = _sample_project_10()
    res = pert_monte_carlo(
        sample,
        n_samples=3000,
        seed=42,
        distribution=dist,
        deadline=35.0,
        n_bins=20,
    )
    assert res.mc_min <= res.mc_mean <= res.mc_max
    assert sum(res.histogram_counts) == 3000
    assert res.mc_prob_on_time is not None and 0.0 <= res.mc_prob_on_time <= 1.0
    assert all(0.0 <= v <= 1.0 for v in res.criticality_index.values())
    # Minh họa bất đẳng thức Jensen (T4): cho phép dung sai nhỏ do lấy mẫu hữu hạn
    assert res.mc_mean >= res.analytical_mean - 0.5


def test_crashing_pareto_convexity_t6() -> None:
    sample = _sample_project_10()
    res = solve_crashing_fulkerson(sample)
    assert res.normal_duration >= res.min_duration
    assert len(res.points) >= 2

    pts = res.points
    for i in range(len(pts) - 1):
        d1, d2 = pts[i].duration, pts[i + 1].duration
        c1, c2 = pts[i].total_crash_cost, pts[i + 1].total_crash_cost
        assert d1 > d2
        assert c2 >= c1 - 1e-9

    # Kiểm tra tính lồi: độ dốc tăng dần khi rút ngắn thêm
    slopes = [
        (pts[i + 1].total_crash_cost - pts[i].total_crash_cost)
        / (pts[i].duration - pts[i + 1].duration)
        for i in range(len(pts) - 1)
    ]
    for i in range(len(slopes) - 1):
        assert slopes[i + 1] >= slopes[i] - 1e-6

    # Mục tiêu khả thi và vô nghiệm
    mid = (res.normal_duration + res.min_duration) / 2.0
    res_mid = solve_crashing_fulkerson(sample, target_duration=mid)
    assert res_mid.feasible_target
    assert res_mid.target_point is not None

    res_infeas = solve_crashing_fulkerson(sample, target_duration=res.min_duration - 1.0)
    assert not res_infeas.feasible_target


@pytest.mark.parametrize("method", ["serial", "parallel", "best"])
@pytest.mark.parametrize("rule", ["LFT", "LST", "EFT", "EST", "MTS", "GRPW"])
def test_rcpsp_feasibility_and_fbi_t7(method: str, rule: str) -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=12, seed=42)
    r_no = solve_rcpsp(inst, method=method, priority_rule=rule, use_fbi=False)
    r_yes = solve_rcpsp(inst, method=method, priority_rule=rule, use_fbi=True)

    ok_no, viol_no = verify_rcpsp_feasibility(inst, r_no.start_times)
    ok_yes, viol_yes = verify_rcpsp_feasibility(inst, r_yes.start_times)
    assert ok_no, viol_no
    assert ok_yes, viol_yes
    assert r_no.makespan >= r_no.best_lower_bound
    assert r_yes.makespan <= r_no.makespan

    # Kiểm thử chuyển đổi Project -> RCPSPInstance
    sample_inst = project_to_rcpsp(_sample_project_10())
    sample_res = solve_rcpsp(sample_inst, method="best", priority_rule="LFT", use_fbi=True)
    assert sample_res.feasible
    assert math.isfinite(sample_res.gap_to_lb_pct)


def test_validators_error_cases_r6() -> None:
    assert not validate_project(Project("Empty", [])).valid
    assert not validate_project(Project("Dup", [Task(1, "A", 1), Task(1, "B", 2)])).valid
    assert not validate_project(Project("Neg", [Task(1, "A", -2)])).valid
    assert not validate_project(
        Project("BadPert", [Task(1, "A", 3, optimistic=5, most_likely=3, pessimistic=2)]),
        require_pert=True,
    ).valid
    assert not validate_project(
        Project("BadCrash", [Task(1, "A", 3, crash_duration=5, crash_cost_per_unit=-1)]),
        require_crashing=True,
    ).valid
    assert not validate_project(
        Project("BadRes", [Task(1, "A", 3, resources=(5,))], resource_capacities=(3,)),
        require_resources=True,
    ).valid
    assert not validate_project(
        Project("SelfLoop", [Task(1, "A", 2)], edges=[PrecedenceEdge(1, 1)])
    ).valid
    assert not validate_project(
        Project("BadConstraint", [Task(1, "A", 2), Task(2, "B", 2)], constraints=[
            GeneralizedConstraint(1, 2, rel="FS", min_lag=5.0, max_lag=2.0)
        ])
    ).valid
    rep_dup_edge = validate_project(
        Project("DupEdge", [Task(1, "A", 2), Task(2, "B", 3)], edges=[PrecedenceEdge(1, 2), PrecedenceEdge(1, 2)])
    )
    assert rep_dup_edge.valid and len(rep_dup_edge.warnings) == 1
from pathlib import Path

from core import solve_stochastic_rcpsp
from core.io_psplib import (
    dict_to_project,
    generate_random_dag_project,
    load_project_json,
    parse_psplib_sm,
    project_to_dict,
    save_project_json,
)

_MINI_PSPLIB_SM = """\
jobs (incl. supersource/sink ):  4
horizon                       :  10
RESOURCES
  - renewable                 :  2   R
PRECEDENCE RELATIONS:
jobnr.    #modes  #successors   successors
   1        1          2           2  3
   2        1          1           4
   3        1          1           4
   4        1          0
************************************************************************
REQUESTS/DURATIONS:
jobnr. mode duration  R 1  R 2
------------------------------------------------------------------------
   1    1      0       0    0
   2    1      3       2    1
   3    1      2       1    2
   4    1      0       0    0
************************************************************************
RESOURCEAVAILABILITIES:
  R 1  R 2
    4    3
"""


def test_io_psplib_and_json_roundtrip(tmp_path: Path) -> None:
    inst_inline = parse_psplib_sm(_MINI_PSPLIB_SM)
    assert inst_inline.num_jobs == 4
    assert inst_inline.durations == [0, 3, 2, 0]
    assert inst_inline.capacities == [4, 3]
    assert inst_inline.successors == [[1, 2], [3], [3], []]

    sm_file = tmp_path / "mini.sm"
    sm_file.write_text(_MINI_PSPLIB_SM, encoding="utf-8")
    inst_file = parse_psplib_sm(sm_file)
    assert inst_file.name == "mini"
    assert solve_rcpsp(inst_file, method="best", use_fbi=True).feasible

    sample = _sample_project_10()
    data = project_to_dict(sample)
    rebuilt = dict_to_project(data)
    assert len(rebuilt.tasks) == len(sample.tasks)
    assert len(rebuilt.edges) == len(sample.edges)

    json_file = tmp_path / "proj.json"
    save_project_json(sample, json_file)
    loaded = load_project_json(json_file)
    assert loaded.name == sample.name

    # Nhánh dữ liệu cũ dùng preds thay vì edges
    legacy = dict_to_project({
        "name": "Legacy",
        "tasks": [
            {"id": 1, "name": "A", "duration": 2},
            {"id": 2, "name": "B", "duration": 3, "preds": [1]},
        ],
    })
    assert len(legacy.edges) == 1 and legacy.edges[0].u == 1 and legacy.edges[0].v == 2

    # Generator DAG thường & generator cho đồ thị lớn (max_indegree_sample)
    dag_small = generate_random_dag_project(8, seed=42)
    assert len(dag_small.tasks) == 10
    assert solve_cpm(dag_small).project_duration > 0

    dag_sampled = generate_random_dag_project(10, seed=42, max_indegree_sample=3)
    assert len(dag_sampled.tasks) == 12
    assert solve_cpm(dag_sampled).project_duration > 0


@pytest.mark.parametrize("dist", ["triangular", "lognormal"])
def test_srcpsp_and_feasibility_violations(dist: str) -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=10, seed=42)
    src = solve_stochastic_rcpsp(inst, n_scenarios=15, cv=0.25, distribution=dist, seed=42)
    assert src.best_policy in src.policies
    assert set(src.policies.keys()) == {"RB_det_FBI", "List_LFT", "List_FBI"}
    assert len(src.sample_makespans[src.best_policy]) == 15
    assert src.policies[src.best_policy]["mean"] > 0

    # Ca vi phạm ràng buộc thứ tự & vượt sức chứa tài nguyên (mọi việc bắt đầu tại t=0)
    ok, viols = verify_rcpsp_feasibility(inst, [0] * inst.num_jobs)
    assert not ok and len(viols) >= 1
