"""Unit tests & Hypothesis property-based tests for ProjectCPM core invariants (M2, R3, R6)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from core import (
    GeneralizedConstraint,
    PrecedenceEdge,
    Project,
    RCPSPInstance,
    Task,
    ValidationError,
    find_cycle,
    pert_monte_carlo,
    solve_cpm,
    solve_crashing_fulkerson,
    solve_generalized_constraints,
    solve_rcpsp,
    solve_rcpsp_multipass,
    solve_stochastic_rcpsp,
    topological_sort,
    update_progress,
    validate_project,
    verify_rcpsp_feasibility,
)
from core.io_psplib import (
    dict_to_project,
    generate_random_dag_project,
    generate_synthetic_rcpsp,
    load_project_json,
    parse_psplib_sm,
    project_to_dict,
    project_to_rcpsp,
    save_project_json,
)
from core.pert import pert_mean_var
from core.rcpsp import parallel_sgs, serial_sgs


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
    # Kiểm chứng chính xác cả 8 loại ràng buộc (FS/SS/FF/SF x min/max) + edges chuẩn
    # theo kết quả đối chứng Phần 1 (docs/Phan_1_CPM_Bellman_Ford_T5.docx):
    # A(4), B(6), C(5), D(3), E(4), F(2)
    tasks_t5 = [
        Task(1, "A", 4.0),
        Task(2, "B", 6.0),
        Task(3, "C", 5.0),
        Task(4, "D", 3.0),
        Task(5, "E", 4.0),
        Task(6, "F", 2.0),
    ]
    proj_t5 = Project(
        "GenExactT5",
        tasks_t5,
        edges=[PrecedenceEdge(4, 6, lag=0.0)],
        constraints=[
            GeneralizedConstraint(1, 2, rel="SS", min_lag=2.0),
            GeneralizedConstraint(1, 3, rel="FS", min_lag=1.0),
            GeneralizedConstraint(2, 4, rel="FF", min_lag=3.0),
            GeneralizedConstraint(3, 4, rel="FS", min_lag=None, max_lag=1.0),
            GeneralizedConstraint(2, 3, rel="SS", min_lag=None, max_lag=2.0),
            GeneralizedConstraint(3, 5, rel="SF", min_lag=5.0),
            GeneralizedConstraint(5, 6, rel="FF", min_lag=1.0),
        ],
    )
    res_t5 = solve_generalized_constraints(proj_t5)
    assert res_t5.feasible
    assert res_t5.project_duration == pytest.approx(14.0, abs=1e-9)
    # Bảng đáp án đối chứng chính xác từ Bellman-Ford / NetworkX / HiGHS
    expected_es_ls = {
        1: (0.0, 0.0),
        2: (3.0, 3.0),
        3: (5.0, 5.0),
        4: (9.0, 9.0),
        5: (6.0, 9.0),
        6: (12.0, 12.0),
    }
    for tid, (e_es, e_ls) in expected_es_ls.items():
        assert res_t5.schedules[tid].es == pytest.approx(e_es, abs=1e-9)
        assert res_t5.schedules[tid].ls == pytest.approx(e_ls, abs=1e-9)
    assert res_t5.critical_tasks == [1, 2, 3, 4, 6]

    # Kiểm chứng thêm ràng buộc SF_max và FF_max với giá trị ES/LS chính xác
    proj_max = Project(
        "GenMaxExact",
        [Task(1, "A", 4.0), Task(2, "B", 6.0)],
        constraints=[
            GeneralizedConstraint(1, 2, rel="FS", min_lag=0.0),
            GeneralizedConstraint(1, 2, rel="SF", min_lag=None, max_lag=12.0),
            GeneralizedConstraint(1, 2, rel="FF", min_lag=None, max_lag=8.0),
        ],
    )
    res_max = solve_generalized_constraints(proj_max)
    assert res_max.feasible
    assert res_max.schedules[1].es == pytest.approx(0.0, abs=1e-9)
    assert res_max.schedules[2].es == pytest.approx(4.0, abs=1e-9)

    # Kiểm chứng ép SF_max chặt: 3 đẩy S_2 >= 4, còn SF_max(1->2, U=8) với d_2=6 cho S_1 - S_2 >= -2 => S_1 >= 2
    proj_sf_tight = Project(
        "GenSFTight",
        [Task(1, "A", 2.0), Task(2, "B", 6.0), Task(3, "C", 4.0)],
        constraints=[
            GeneralizedConstraint(3, 2, rel="FS", min_lag=0.0),
            GeneralizedConstraint(1, 2, rel="SF", min_lag=None, max_lag=8.0),
        ],
    )
    res_sf = solve_generalized_constraints(proj_sf_tight)
    assert res_sf.feasible
    assert res_sf.schedules[1].es == pytest.approx(2.0, abs=1e-9)
    assert res_sf.schedules[2].es == pytest.approx(4.0, abs=1e-9)
    assert res_sf.project_duration == pytest.approx(10.0, abs=1e-9)

    # Kiểm chứng ép FF_max chặt: 3 đẩy S_2 >= 4, còn FF_max(1->2, U=6) với d_1=2, d_2=6 cho S_1 - S_2 >= -2 => S_1 >= 2
    proj_ff_tight = Project(
        "GenFFTight",
        [Task(1, "A", 2.0), Task(2, "B", 6.0), Task(3, "C", 4.0)],
        constraints=[
            GeneralizedConstraint(3, 2, rel="FS", min_lag=0.0),
            GeneralizedConstraint(1, 2, rel="FF", min_lag=None, max_lag=6.0),
        ],
    )
    res_ff = solve_generalized_constraints(proj_ff_tight)
    assert res_ff.feasible
    assert res_ff.schedules[1].es == pytest.approx(2.0, abs=1e-9)
    assert res_ff.schedules[2].es == pytest.approx(4.0, abs=1e-9)

    # Kiểm chứng phát hiện chu trình dương với trọng số chính xác (edges + max_lag)
    proj_bad = Project(
        "GenBad",
        [Task(1, "A", 4.0), Task(2, "B", 5.0), Task(3, "C", 3.0)],
        edges=[PrecedenceEdge(1, 2, lag=2.0), PrecedenceEdge(2, 3, lag=2.0)],
        constraints=[
            GeneralizedConstraint(1, 3, rel="FS", min_lag=0.0, max_lag=1.0),
        ],
    )
    bad_res = solve_generalized_constraints(proj_bad)
    assert not bad_res.feasible
    assert len(bad_res.positive_cycle) >= 4
    assert bad_res.positive_cycle[0] == bad_res.positive_cycle[-1]
    assert bad_res.cycle_weight == pytest.approx(8.0, abs=1e-9)

    # Trường hợp biên đồ thị rỗng ràng buộc và 1 nút
    res_single = solve_generalized_constraints(Project("Single", [Task(1, "A", 3.0)]))
    assert res_single.feasible and res_single.project_duration == 3.0
    assert res_single.schedules[1].free_float == 0.0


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
    # Các ca hợp lệ tại giá trị biên (0, bằng nhau, cờ require_*=False)
    boundary_ok = Project(
        "BoundaryOK",
        [
            Task(0, "Start", 0.0, optimistic=0.0, most_likely=0.0, pessimistic=0.0, crash_duration=0.0, crash_cost_per_unit=0.0, resources=(0, 3)),
            Task(1, "End", 0.0, optimistic=0.0, most_likely=0.0, pessimistic=0.0, crash_duration=0.0, crash_cost_per_unit=0.0, resources=(0, 0)),
        ],
        edges=[PrecedenceEdge(0, 1, lag=0.0)],
        constraints=[GeneralizedConstraint(0, 1, rel="FS", min_lag=0.0, max_lag=0.0)],
        resource_capacities=(0, 3),
    )
    assert validate_project(boundary_ok, require_pert=True, require_crashing=True, require_resources=True).valid

    # Mặc định require_* = False không bắt lỗi PERT/crashing/resource
    defaults_ok = Project(
        "DefaultsOff",
        [Task(1, "A", 3.0, optimistic=9.0, most_likely=1.0, pessimistic=2.0, crash_duration=9.0, crash_cost_per_unit=-5.0, resources=(99,))],
        resource_capacities=(1,),
    )
    assert validate_project(defaults_ok).valid

    # Các ca lỗi cấu trúc & miền giá trị
    assert not validate_project(Project("Empty", [])).valid
    assert not validate_project(Project("Dup", [Task(1, "A", 1), Task(1, "B", 2)])).valid
    assert not validate_project(Project("Neg", [Task(1, "A", -2)])).valid
    assert not validate_project(
        Project("BadPertOrder", [Task(1, "A", 3, optimistic=5, most_likely=3, pessimistic=2)]),
        require_pert=True,
    ).valid
    assert not validate_project(
        Project("BadPertNeg", [Task(1, "A", 3, optimistic=-1, most_likely=2, pessimistic=4)]),
        require_pert=True,
    ).valid
    assert not validate_project(
        Project("BadPertNaN", [Task(1, "A", 3, optimistic=1, most_likely=float("nan"), pessimistic=4)]),
        require_pert=True,
    ).valid
    assert not validate_project(
        Project("BadCrash", [Task(1, "A", 3, crash_duration=5, crash_cost_per_unit=-1)]),
        require_crashing=True,
    ).valid
    assert not validate_project(
        Project("BadCrashNegMin", [Task(1, "A", 3, crash_duration=-1, crash_cost_per_unit=1)]),
        require_crashing=True,
    ).valid
    assert not validate_project(
        Project("BadResOver", [Task(1, "A", 3, resources=(5,))], resource_capacities=(3,)),
        require_resources=True,
    ).valid
    assert not validate_project(
        Project("BadResNeg", [Task(1, "A", 3, resources=(-1,))], resource_capacities=(3,)),
        require_resources=True,
    ).valid
    assert not validate_project(
        Project("BadResDim", [Task(1, "A", 3, resources=(1, 1))], resource_capacities=(3,)),
        require_resources=True,
    ).valid
    assert not validate_project(
        Project("BadCapNeg", [Task(1, "A", 3, resources=(0,))], resource_capacities=(-1,)),
        require_resources=True,
    ).valid
    assert not validate_project(
        Project("MissingEdgeNode", [Task(1, "A", 2)], edges=[PrecedenceEdge(1, 99)])
    ).valid
    assert not validate_project(
        Project("SelfLoop", [Task(1, "A", 2)], edges=[PrecedenceEdge(1, 1)])
    ).valid
    assert not validate_project(
        Project("MissingConNode", [Task(1, "A", 2)], constraints=[GeneralizedConstraint(1, 99)])
    ).valid
    assert not validate_project(
        Project("SelfCon", [Task(1, "A", 2)], constraints=[GeneralizedConstraint(1, 1)])
    ).valid
    assert not validate_project(
        Project("BadRelType", [Task(1, "A", 2), Task(2, "B", 2)], constraints=[GeneralizedConstraint(1, 2, rel="XX")])  # type: ignore[arg-type]
    ).valid
    assert not validate_project(
        Project("BadConstraint", [Task(1, "A", 2), Task(2, "B", 2)], constraints=[
            GeneralizedConstraint(1, 2, rel="FS", min_lag=5.0, max_lag=2.0)
        ])
    ).valid
    assert not validate_project(
        Project("InfMinLag", [Task(1, "A", 2), Task(2, "B", 2)], constraints=[
            GeneralizedConstraint(1, 2, rel="FS", min_lag=float("inf"))
        ])
    ).valid
    assert not validate_project(
        Project("InfMaxLag", [Task(1, "A", 2), Task(2, "B", 2)], constraints=[
            GeneralizedConstraint(1, 2, rel="FS", max_lag=float("nan"))
        ])
    ).valid
    rep_dup_edge = validate_project(
        Project("DupEdge", [Task(1, "A", 2), Task(2, "B", 3)], edges=[PrecedenceEdge(1, 2), PrecedenceEdge(1, 2)])
    )
    assert rep_dup_edge.valid and len(rep_dup_edge.warnings) == 1
    assert not validate_project(
        Project("NaNDur", [Task(1, "A", float("nan"))])
    ).valid
    assert not validate_project(
        Project("NaNLag", [Task(1, "A", 1), Task(2, "B", 2)], edges=[PrecedenceEdge(1, 2, float("inf"))])
    ).valid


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


# ===== Kiểm thử thuộc tính bổ sung cho M2 / R3 (T4, T5, T6, T7) =====

@st.composite
def random_pert_dag_projects(draw: st.DrawFn) -> Project:
    n = draw(st.integers(min_value=2, max_value=8))
    tasks: list[Task] = []
    for i in range(1, n + 1):
        a = float(draw(st.integers(min_value=1, max_value=10)))
        m = a + float(draw(st.integers(min_value=0, max_value=6)))
        b = m + float(draw(st.integers(min_value=0, max_value=8)))
        tasks.append(Task(id=i, name=f"P{i}", duration=m, optimistic=a, most_likely=m, pessimistic=b))
    edges: list[PrecedenceEdge] = []
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if draw(st.booleans()):
                edges.append(PrecedenceEdge(u=u, v=v))
    return Project(name=f"pert_{n}", tasks=tasks, edges=edges)


@st.composite
def random_crash_dag_projects(draw: st.DrawFn) -> Project:
    n = draw(st.integers(min_value=2, max_value=8))
    tasks: list[Task] = []
    for i in range(1, n + 1):
        d_max = float(draw(st.integers(min_value=2, max_value=12)))
        d_min = float(draw(st.integers(min_value=1, max_value=int(d_max))))
        cost = float(draw(st.integers(min_value=1, max_value=40)))
        tasks.append(
            Task(id=i, name=f"C{i}", duration=d_max, crash_duration=d_min, crash_cost_per_unit=cost)
        )
    edges: list[PrecedenceEdge] = []
    for u in range(1, n + 1):
        for v in range(u + 1, n + 1):
            if draw(st.booleans()):
                edges.append(PrecedenceEdge(u=u, v=v))
    return Project(name=f"crash_{n}", tasks=tasks, edges=edges)


@st.composite
def random_generalized_projects(draw: st.DrawFn) -> Project:
    n = draw(st.integers(min_value=2, max_value=7))
    tasks = [
        Task(id=i, name=f"G{i}", duration=float(draw(st.integers(min_value=1, max_value=10))))
        for i in range(1, n + 1)
    ]
    constraints: list[GeneralizedConstraint] = []
    for u in range(1, n + 1):
        for v in range(1, n + 1):
            if u == v:
                continue
            if draw(st.integers(min_value=0, max_value=5)) == 0:
                rel = draw(st.sampled_from(["FS", "SS", "FF", "SF"]))
                min_lag = float(draw(st.integers(min_value=0, max_value=5)))
                has_max = draw(st.integers(min_value=0, max_value=3)) == 0
                max_lag = min_lag + float(draw(st.integers(min_value=0, max_value=10))) if has_max else None
                constraints.append(
                    GeneralizedConstraint(u=u, v=v, rel=rel, min_lag=min_lag, max_lag=max_lag)
                )
    return Project(name=f"gen_{n}", tasks=tasks, constraints=constraints)


@given(project=random_pert_dag_projects())
@settings(max_examples=40, deadline=None)
def test_pert_analytical_bounds_property_t4(project: Project) -> None:
    res = pert_monte_carlo(project, n_samples=200, seed=42, distribution="beta_pert", n_bins=10)
    assert res.mc_min <= res.mc_mean <= res.mc_max
    assert sum(res.histogram_counts) == 200
    assert res.analytical_std >= 0.0
    assert res.mc_std >= 0.0
    assert all(0.0 <= v <= 1.0 for v in res.criticality_index.values())


@given(project=random_generalized_projects())
@settings(max_examples=60, deadline=None)
def test_generalized_constraints_property_t5(project: Project) -> None:
    res = solve_generalized_constraints(project)
    if res.feasible:
        assert res.project_duration is not None
        tmap = project.task_map()
        for s in res.schedules.values():
            assert s.es >= -1e-9
            assert s.ls >= s.es - 1e-9
            assert -1e-9 <= s.free_float <= s.total_float + 1e-9
            assert s.ef == pytest.approx(s.es + s.duration, abs=1e-9)
            assert s.lf <= res.project_duration + 1e-9
        # Kiểm tra thỏa toàn bộ ràng buộc min/max trên ES
        for c in project.constraints:
            su = res.schedules[c.u].es
            sv = res.schedules[c.v].es
            fu = su + tmap[c.u].duration
            fv = sv + tmap[c.v].duration
            diff = (
                sv - fu if c.rel == "FS" else
                sv - su if c.rel == "SS" else
                fv - fu if c.rel == "FF" else
                fv - su
            )
            if c.min_lag is not None:
                assert diff >= c.min_lag - 1e-7
            if c.max_lag is not None:
                assert diff <= c.max_lag + 1e-7
    else:
        assert len(res.positive_cycle) >= 3
        assert res.positive_cycle[0] == res.positive_cycle[-1]
        assert res.cycle_weight > 0.0


@given(project=random_crash_dag_projects())
@settings(max_examples=40, deadline=None)
def test_crashing_convexity_property_t6(project: Project) -> None:
    res = solve_crashing_fulkerson(project)
    assert res.normal_duration >= res.min_duration - 1e-9
    pts = res.points
    assert len(pts) >= 1
    assert pts[0].duration == pytest.approx(res.normal_duration, abs=1e-7)
    assert pts[0].total_crash_cost == pytest.approx(0.0, abs=1e-7)
    assert pts[-1].duration == pytest.approx(res.min_duration, abs=1e-7)
    for i in range(len(pts) - 1):
        assert pts[i].duration > pts[i + 1].duration - 1e-9
        assert pts[i + 1].total_crash_cost >= pts[i].total_crash_cost - 1e-7
    slopes = [
        (pts[i + 1].total_crash_cost - pts[i].total_crash_cost)
        / (pts[i].duration - pts[i + 1].duration)
        for i in range(len(pts) - 1)
        if pts[i].duration - pts[i + 1].duration > 1e-9
    ]
    for i in range(len(slopes) - 1):
        assert slopes[i + 1] >= slopes[i] - 1e-5


def test_crashing_duplicate_edges_use_max_lag() -> None:
    proj = Project(
        name="DupLagCrash",
        tasks=[
            Task(1, "A", 4.0, crash_duration=2.0, crash_cost_per_unit=10.0),
            Task(2, "B", 3.0, crash_duration=2.0, crash_cost_per_unit=20.0),
        ],
        edges=[PrecedenceEdge(1, 2, lag=1.0), PrecedenceEdge(1, 2, lag=5.0)],
    )
    cpm_T = solve_cpm(proj).project_duration
    crash = solve_crashing_fulkerson(proj)
    assert cpm_T == pytest.approx(12.0, abs=1e-9)
    assert crash.normal_duration == pytest.approx(12.0, abs=1e-9)
    assert crash.min_duration == pytest.approx(9.0, abs=1e-9)


def test_generalized_constraints_free_float_bounded_by_total_float() -> None:
    # Ví dụ SS_min từng gây lỗi FF > TF trước khi chặn bởi T - EF_u
    proj = Project(
        name="SSFreeFloat",
        tasks=[Task(1, "U", 5.0), Task(2, "V", 1.0), Task(3, "W", 6.0)],
        constraints=[
            GeneralizedConstraint(1, 2, rel="SS", min_lag=5.0),
        ],
    )
    res = solve_generalized_constraints(proj)
    assert res.feasible
    u = res.schedules[1]
    assert 0.0 <= u.free_float <= u.total_float + 1e-9


@given(seed=st.integers(min_value=1, max_value=200), n_jobs=st.integers(min_value=5, max_value=14))
@settings(max_examples=30, deadline=None)
def test_rcpsp_active_and_fbi_property_t7(seed: int, n_jobs: int) -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=n_jobs, seed=seed)
    r_s = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=False)
    r_p = solve_rcpsp(inst, method="parallel", priority_rule="LFT", use_fbi=False)
    r_f = solve_rcpsp(inst, method="serial", priority_rule="LFT", use_fbi=True)

    assert verify_rcpsp_feasibility(inst, r_s.start_times)[0]
    assert verify_rcpsp_feasibility(inst, r_p.start_times)[0]
    assert verify_rcpsp_feasibility(inst, r_f.start_times)[0]
    assert r_f.makespan <= r_s.makespan

    # Kiểm tra tính tích cực (active) của SSGS: không công việc nào dịch trái được mà vẫn khả thi
    preds = [[] for _ in range(inst.num_jobs)]
    for u in range(inst.num_jobs):
        for v in inst.successors[u]:
            preds[v].append(u)
    profile = r_s.resource_profile
    for j in range(inst.num_jobs):
        if inst.durations[j] == 0:
            continue
        est = max((r_s.finish_times[p] for p in preds[j]), default=0)
        for cand_t in range(est, r_s.start_times[j]):
            can_shift = True
            for k, cap in enumerate(inst.capacities):
                rk = inst.demands[j][k]
                if rk == 0:
                    continue
                for tau in range(cand_t, cand_t + inst.durations[j]):
                    already_self = r_s.start_times[j] <= tau < r_s.finish_times[j]
                    load = profile[k][tau] - (rk if already_self else 0)
                    if load + rk > cap:
                        can_shift = False
                        break
                if not can_shift:
                    break
            assert not can_shift, f"Job {j} có thể dịch trái từ {r_s.start_times[j]} về {cand_t}!"


def test_kolisch_1996_psgs_misses_optimum() -> None:
    """Phản ví dụ tối giản (minh họa Kolisch, 1996): PSGS (non-delay) bỏ lỡ mọi lịch tối ưu.

    4 công việc thật (1..4) + nguồn ảo 0 + đích ảo 5, 1 tài nguyên R=5:
      - J1: d=2, r=1 (0 -> 1 -> 5)
      - J2: d=1, r=3 (0 -> 2 -> 3 -> 5)
      - J3: d=3, r=4 (2 -> 3 -> 5)
      - J4: d=2, r=1 (0 -> 4 -> 5)
    Tại t=0, tổng nhu cầu {J1, J2, J4} = 1+3+1 = 5 <= R => MỌI lịch non-delay (PSGS)
    đều buộc chạy cả 3 tại t=0, khiến t=1 còn 3 < 4 nên J3 bị đẩy sang t=2 => MS=5.
    Trong khi SSGS (lịch tích cực) với [0, 2, 3, 1, 4, 5] đạt J1[0,2], J2[0,1], J3[1,4],
    J4[2,4] => MS=4 (bằng chính CPM LB!).
    """
    import itertools

    inst = RCPSPInstance(
        name="kolisch_1996_minimal_counterexample",
        num_jobs=6,
        durations=[0, 2, 1, 3, 2, 0],
        successors=[[1, 2, 4], [5], [3], [5], [5], []],
        demands=[[0], [1], [3], [4], [1], [0]],
        capacities=[5],
        horizon=8,
    )
    ssgs_makespans = []
    psgs_makespans = []
    for perm in itertools.permutations([1, 2, 3, 4]):
        act_list = [0] + list(perm) + [5]
        s_st = serial_sgs(inst, act_list)
        assert verify_rcpsp_feasibility(inst, s_st)[0]
        ssgs_makespans.append(max(s_st[j] + inst.durations[j] for j in range(6)))

        keys = [(pos, j) for pos, j in sorted(enumerate(act_list), key=lambda x: x[1])]
        p_st = parallel_sgs(inst, keys)
        assert verify_rcpsp_feasibility(inst, p_st)[0]
        psgs_makespans.append(max(p_st[j] + inst.durations[j] for j in range(6)))

    assert min(ssgs_makespans) == 4
    assert min(psgs_makespans) == 5
    assert min(ssgs_makespans) < min(psgs_makespans)


def test_solve_rcpsp_multipass_budget_and_feasibility() -> None:
    inst = generate_synthetic_rcpsp(n_real_jobs=15, seed=42)
    res, generated = solve_rcpsp_multipass(inst, max_schedules=120, seed=42, use_fbi=True)
    assert generated <= 120
    assert generated == 120
    assert res.feasible
    assert verify_rcpsp_feasibility(inst, res.start_times)[0]
    assert res.makespan >= res.best_lower_bound


def test_core_guards_nan_inf_and_empty_rcpsp() -> None:
    sample = _sample_project_10()
    with pytest.raises(ValidationError):
        update_progress(sample, status_date=float("nan"))
    with pytest.raises(ValidationError):
        update_progress(sample, status_date=1.0, in_progress_remaining={1: -2.0})
    with pytest.raises(ValidationError):
        update_progress(sample, status_date=1.0, completed_tasks={1: (float("inf"), 1.0)})
    with pytest.raises(ValidationError):
        solve_crashing_fulkerson(sample, target_duration=float("nan"))
    with pytest.raises(ValueError):
        pert_monte_carlo(sample, n_samples=100, deadline=float("inf"))
    empty_rcpsp = RCPSPInstance("empty", 0, [], [], [], [])
    with pytest.raises(ValueError):
        solve_rcpsp(empty_rcpsp)
    with pytest.raises(ValueError):
        solve_rcpsp_multipass(empty_rcpsp, max_schedules=10)
