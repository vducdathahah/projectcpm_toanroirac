"""FastAPI REST service exposing ProjectCPM core algorithms (F1-F7, R2, R6)."""

from __future__ import annotations
from dataclasses import asdict
from pathlib import Path
from typing import Any, NoReturn

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from core import (
    ValidationError,
    pert_monte_carlo,
    solve_cpm,
    solve_crashing_fulkerson,
    solve_generalized_constraints,
    solve_rcpsp,
    solve_stochastic_rcpsp,
    update_progress,
    validate_project,
)
from core.io_psplib import parse_psplib_text, project_to_rcpsp

from .schemas import (
    CPMRequest,
    CrashingRequest,
    PERTRequest,
    ProgressUpdateRequest,
    ProjectIn,
    PSPLIBRequest,
    RCPSPRequest,
    SRCPSPRequest,
    to_core_project,
)

app = FastAPI(
    title="ProjectCPM API",
    version="1.0.0",
    description="REST API cho hệ thống quản lý tiến độ dự án CPM/PERT/Crashing/RCPSP.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _sample_project_payload() -> dict[str, Any]:
    return {
        "name": "Dự án mẫu ProjectCPM (10 công việc)",
        "tasks": [
            {"id": 1, "name": "Khảo sát & phân tích yêu cầu", "duration": 4, "optimistic": 2, "most_likely": 4, "pessimistic": 6, "crash_duration": 2, "crash_cost_per_unit": 10, "resources": [2, 1]},
            {"id": 2, "name": "Thiết kế kiến trúc hệ thống", "duration": 6, "optimistic": 3, "most_likely": 6, "pessimistic": 9, "crash_duration": 4, "crash_cost_per_unit": 15, "resources": [3, 1]},
            {"id": 3, "name": "Thiết kế cơ sở dữ liệu", "duration": 5, "optimistic": 2, "most_likely": 5, "pessimistic": 8, "crash_duration": 3, "crash_cost_per_unit": 12, "resources": [2, 1]},
            {"id": 4, "name": "Lập trình lõi thuật toán", "duration": 8, "optimistic": 4, "most_likely": 7, "pessimistic": 16, "crash_duration": 5, "crash_cost_per_unit": 25, "resources": [3, 2]},
            {"id": 5, "name": "Phát triển REST API", "duration": 6, "optimistic": 3, "most_likely": 5, "pessimistic": 13, "crash_duration": 4, "crash_cost_per_unit": 20, "resources": [2, 2]},
            {"id": 6, "name": "Thiết kế & lập trình giao diện", "duration": 7, "optimistic": 3, "most_likely": 6, "pessimistic": 15, "crash_duration": 4, "crash_cost_per_unit": 18, "resources": [2, 1]},
            {"id": 7, "name": "Kiểm thử đơn vị & đối chứng", "duration": 4, "optimistic": 2, "most_likely": 4, "pessimistic": 8, "crash_duration": 2, "crash_cost_per_unit": 14, "resources": [2, 2]},
            {"id": 8, "name": "Kiểm thử tích hợp & tải", "duration": 5, "optimistic": 2, "most_likely": 4, "pessimistic": 12, "crash_duration": 3, "crash_cost_per_unit": 16, "resources": [2, 2]},
            {"id": 9, "name": "Viết tài liệu & hướng dẫn", "duration": 4, "optimistic": 2, "most_likely": 3, "pessimistic": 10, "crash_duration": 2, "crash_cost_per_unit": 8, "resources": [1, 1]},
            {"id": 10, "name": "Triển khai & bàn giao", "duration": 3, "optimistic": 1, "most_likely": 3, "pessimistic": 5, "crash_duration": 2, "crash_cost_per_unit": 22, "resources": [2, 1]},
        ],
        "edges": [
            {"u": 1, "v": 2}, {"u": 1, "v": 3}, {"u": 2, "v": 4}, {"u": 3, "v": 4},
            {"u": 3, "v": 5}, {"u": 2, "v": 6}, {"u": 4, "v": 7}, {"u": 5, "v": 7},
            {"u": 6, "v": 8}, {"u": 7, "v": 8}, {"u": 5, "v": 9}, {"u": 8, "v": 10},
            {"u": 9, "v": 10},
        ],
        "constraints": [],
        "resource_capacities": [4, 3],
        "resource_names": ["Lập trình viên", "Kiểm thử viên"],
    }


def _raise_422(exc: Exception) -> NoReturn:
    if isinstance(exc, ValidationError):
        raise HTTPException(status_code=422, detail={"errors": exc.errors}) from exc
    raise HTTPException(status_code=422, detail={"errors": [str(exc)]}) from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "projectcpm-api"}


@app.get("/api/sample-project")
def get_sample_project() -> dict[str, Any]:
    return _sample_project_payload()


@app.post("/api/validate")
def api_validate(payload: ProjectIn) -> dict[str, Any]:
    project = to_core_project(payload)
    report = validate_project(project)
    return asdict(report)


@app.post("/api/cpm")
def api_cpm(req: CPMRequest) -> dict[str, Any]:
    try:
        res = solve_cpm(
            to_core_project(req.project),
            max_critical_paths=req.max_critical_paths,
        )
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/cpm/progress")
def api_cpm_progress(req: ProgressUpdateRequest) -> dict[str, Any]:
    try:
        res = update_progress(
            to_core_project(req.project),
            status_date=req.status_date,
            completed_tasks=req.completed_tasks,
            in_progress_remaining=req.in_progress_remaining,
            max_critical_paths=req.max_critical_paths,
        )
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/constraints")
def api_constraints(payload: ProjectIn) -> dict[str, Any]:
    try:
        res = solve_generalized_constraints(to_core_project(payload))
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/pert")
def api_pert(req: PERTRequest) -> dict[str, Any]:
    try:
        res = pert_monte_carlo(
            to_core_project(req.project),
            n_samples=req.n_samples,
            seed=req.seed,
            distribution=req.distribution,
            deadline=req.deadline,
            n_bins=req.n_bins,
        )
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/crashing")
def api_crashing(req: CrashingRequest) -> dict[str, Any]:
    try:
        res = solve_crashing_fulkerson(
            to_core_project(req.project),
            target_duration=req.target_duration,
        )
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/rcpsp")
def api_rcpsp(req: RCPSPRequest) -> dict[str, Any]:
    try:
        project = to_core_project(req.project)
        report = validate_project(project, require_resources=True, check_dag=True)
        if not report.valid:
            raise ValidationError(report.errors)
        inst = project_to_rcpsp(project)
        res = solve_rcpsp(
            inst,
            method=req.method,
            priority_rule=req.priority_rule,
            use_fbi=req.use_fbi,
        )
        return asdict(res)
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


@app.post("/api/rcpsp/psplib")
def api_rcpsp_psplib(req: PSPLIBRequest) -> dict[str, Any]:
    try:
        inst = parse_psplib_text(req.content)
        res = solve_rcpsp(
            inst,
            method=req.method,
            priority_rule=req.priority_rule,
            use_fbi=req.use_fbi,
        )
        return {**asdict(res), "job_names": inst.names, "capacities": inst.capacities}
    except (ValidationError, ValueError, StopIteration, IndexError, KeyError) as exc:
        raise HTTPException(
            status_code=422,
            detail={"errors": [f"Nội dung PSPLIB (.sm) không hợp lệ: {exc}"]},
        ) from exc


@app.post("/api/rcpsp/stochastic")
def api_rcpsp_stochastic(req: SRCPSPRequest) -> dict[str, Any]:
    """Hướng mở rộng: RCPSP ngẫu nhiên (SRCPSP) đánh giá 3 chính sách bằng Monte Carlo."""
    try:
        project = to_core_project(req.project)
        report = validate_project(project, require_resources=True, check_dag=True)
        if not report.valid:
            raise ValidationError(report.errors)
        inst = project_to_rcpsp(project)
        res = solve_stochastic_rcpsp(
            inst,
            n_scenarios=req.n_scenarios,
            cv=req.cv,
            distribution=req.distribution,
            seed=req.seed,
        )
        # Không trả mảng sample quá lớn khi không cần thiết để API phản hồi gọn nhanh
        data = asdict(res)
        return data
    except (ValidationError, ValueError) as exc:
        _raise_422(exc)


_FRONTEND_DIST = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()

if _FRONTEND_DIST.is_dir():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = (_FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(_FRONTEND_DIST):
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST / "index.html")