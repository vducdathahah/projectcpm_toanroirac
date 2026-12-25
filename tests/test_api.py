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