from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def _sample() -> dict:
    r = client.get("/api/sample-project")
    assert r.status_code == 200
    return r.json()


def test_health() -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_validate_ok() -> None:
    r = client.post("/api/validate", json=_sample())
    assert r.status_code == 200
    assert r.json()["valid"] is True


def test_cpm_sample_and_cycle_422() -> None:
    proj = _sample()
    r = client.post("/api/cpm", json={"project": proj})
    assert r.status_code == 200
    body = r.json()
    assert body["project_duration"] == 30.0
    assert body["critical_tasks"] == [1, 2, 4, 7, 8, 10]

    proj["edges"].append({"u": 10, "v": 1})
    r_err = client.post("/api/cpm", json={"project": proj})
    assert r_err.status_code == 422


def test_cpm_progress() -> None:
    r = client.post(
        "/api/cpm/progress",
        json={
            "project": _sample(),
            "status_date": 5.0,
            "completed_tasks": {"1": [0.0, 5.0]},
            "in_progress_remaining": {"2": 4.0},
        },
    )
    assert r.status_code == 200
    assert r.json()["baseline_duration"] == 30.0


def test_constraints_pert_crashing_rcpsp() -> None:
    proj = _sample()
    assert client.post("/api/constraints", json=proj).status_code == 200

    r_pert = client.post(
        "/api/pert",
        json={"project": proj, "n_samples": 500, "deadline": 30.0},
    )
    assert r_pert.status_code == 200
    assert r_pert.json()["mc_mean"] > 0

    r_crash = client.post(
        "/api/crashing",
        json={"project": proj, "target_duration": 24.0},
    )
    assert r_crash.status_code == 200
    assert r_crash.json()["min_duration"] == 18.0

    r_rcpsp = client.post("/api/rcpsp", json={"project": proj})
    assert r_rcpsp.status_code == 200
    assert r_rcpsp.json()["feasible"] is True


def test_psplib_invalid_returns_422() -> None:
    r = client.post("/api/rcpsp/psplib", json={"content": "hello invalid"})
    assert r.status_code == 422


SMALL_SM = """\
jobs (incl. supersource/sink ):  5
horizon                       :  9
  - renewable                 :  1   R
PRECEDENCE RELATIONS:
jobnr.    #modes  #successors   successors
   1        1          3           2   3   4
   2        1          1           5
   3        1          1           5
   4        1          1           5
   5        1          0
************************************************************************
REQUESTS/DURATIONS:
jobnr. mode duration  R 1
------------------------------------------------------------------------
  1      1     0       0
  2      1     3       2
  3      1     4       2
  4      1     2       2
  5      1     0       0
************************************************************************
RESOURCEAVAILABILITIES:
  R 1
    4
************************************************************************
"""


def test_psplib_valid_content() -> None:
    r = client.post("/api/rcpsp/psplib", json={"content": SMALL_SM})
    assert r.status_code == 200
    body = r.json()
    assert body["feasible"] is True
    assert body["makespan"] == 5
    assert body["capacities"] == [4]


def test_psplib_long_content_is_not_treated_as_path() -> None:
    # Noi dung dai hon gioi han ten file tung gay loi 500
    long_sm = "* " + "x" * 5000 + "\n" + SMALL_SM
    assert client.post("/api/rcpsp/psplib", json={"content": long_sm}).status_code == 200
    r = client.post("/api/rcpsp/psplib", json={"content": "x" * 5000})
    assert r.status_code == 422


def test_psplib_demand_over_capacity_returns_422() -> None:
    bad = SMALL_SM.replace("  3      1     4       2", "  3      1     4       9")
    assert client.post("/api/rcpsp/psplib", json={"content": bad}).status_code == 422


def test_maxlag_conflict_returns_positive_cycle() -> None:
    # Kiểm chứng kịch bản maxlag_error trên frontend (T2->T7, min=0 <= max=5) đi vào Bellman-Ford
    proj = _sample()
    proj["constraints"].append(
        {"u": 2, "v": 7, "rel": "FS", "min_lag": 0.0, "max_lag": 5.0, "label": "T2→T7 (FS)"}
    )
    r = client.post("/api/constraints", json=proj)
    assert r.status_code == 200
    body = r.json()
    assert body["feasible"] is False
    assert body["cycle_weight"] == 3.0
    assert body["positive_cycle"][0] == body["positive_cycle"][-1]
    assert len(body["positive_cycle"]) >= 4


def test_stochastic_rcpsp_endpoint() -> None:
    r = client.post(
        "/api/rcpsp/stochastic",
        json={
            "project": _sample(),
            "n_scenarios": 40,
            "cv": 0.2,
            "distribution": "triangular",
            "seed": 42,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["best_policy"] in body["policies"]
    assert set(body["policies"].keys()) == {"RB_det_FBI", "List_LFT", "List_FBI"}
    assert body["policies"][body["best_policy"]]["mean"] > 0


def test_cpm_progress_invalid_returns_422() -> None:
    r = client.post(
        "/api/cpm/progress",
        json={
            "project": _sample(),
            "status_date": 5.0,
            "completed_tasks": {"999": [0.0, 2.0]},
            "in_progress_remaining": {},
        },
    )
    assert r.status_code == 422

    # Thời gian còn lại âm cũng phải trả 422
    r_neg = client.post(
        "/api/cpm/progress",
        json={
            "project": _sample(),
            "status_date": 5.0,
            "completed_tasks": {},
            "in_progress_remaining": {"2": -1.0},
        },
    )
    assert r_neg.status_code == 422


def test_psplib_out_of_range_and_negative_return_422() -> None:
    bad_zero_id = SMALL_SM.replace("   1        1          3           2   3   4", "   0        1          3           2   3   4")
    assert client.post("/api/rcpsp/psplib", json={"content": bad_zero_id}).status_code == 422

    bad_succ = SMALL_SM.replace("   2        1          1           5", "   2        1          1           99")
    assert client.post("/api/rcpsp/psplib", json={"content": bad_succ}).status_code == 422

    bad_dur = SMALL_SM.replace("  2      1     3       2", "  2      1    -3       2")
    assert client.post("/api/rcpsp/psplib", json={"content": bad_dur}).status_code == 422

    bad_cap = SMALL_SM.replace("    4", "   -4")
    assert client.post("/api/rcpsp/psplib", json={"content": bad_cap}).status_code == 422

    # Đảo thứ tự các mục phải trả 422 thay vì cắt sai dòng
    swapped = (
        "jobs (incl. supersource/sink ): 2\n"
        "  - renewable : 1 R\n"
        "REQUESTS/DURATIONS:\n"
        "PRECEDENCE RELATIONS:\n"
        "RESOURCEAVAILABILITIES:\n"
        "R 1\n1\n"
    )
    assert client.post("/api/rcpsp/psplib", json={"content": swapped}).status_code == 422
