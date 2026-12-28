"""Pydantic v2 request schemas mapping REST JSON payloads to core dataclasses."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from core.models import GeneralizedConstraint, PrecedenceEdge, Project, Task


class _StrictModel(BaseModel):
    # Chặn NaN/Infinity trên toàn bộ trường số thực để tránh lỗi 500 hoặc sai lệch JSON
    model_config = ConfigDict(allow_inf_nan=False)


class TaskIn(_StrictModel):
    id: int
    name: str = Field(min_length=1)
    duration: float = Field(ge=0)
    optimistic: Optional[float] = Field(default=None, ge=0)
    most_likely: Optional[float] = Field(default=None, ge=0)
    pessimistic: Optional[float] = Field(default=None, ge=0)
    crash_duration: Optional[float] = Field(default=None, ge=0)
    crash_cost_per_unit: float = Field(default=0.0, ge=0)
    resources: list[int] = Field(default_factory=list)


class EdgeIn(_StrictModel):
    u: int
    v: int
    lag: float = 0.0


class ConstraintIn(_StrictModel):
    u: int
    v: int
    rel: Literal["FS", "SS", "FF", "SF"] = "FS"
    min_lag: Optional[float] = 0.0
    max_lag: Optional[float] = None
    label: str = ""


class ProjectIn(_StrictModel):
    name: str = "Untitled Project"
    tasks: list[TaskIn] = Field(min_length=1)
    edges: list[EdgeIn] = Field(default_factory=list)
    constraints: list[ConstraintIn] = Field(default_factory=list)
    resource_capacities: list[int] = Field(default_factory=list)
    resource_names: list[str] = Field(default_factory=list)


class CPMRequest(_StrictModel):
    project: ProjectIn
    max_critical_paths: int = Field(default=50, ge=0, le=500)


class ProgressUpdateRequest(_StrictModel):
    project: ProjectIn
    status_date: float = Field(ge=0)
    completed_tasks: dict[int, tuple[float, float]] = Field(default_factory=dict)
    in_progress_remaining: dict[int, float] = Field(default_factory=dict)
    max_critical_paths: int = Field(default=50, ge=0, le=500)


class PERTRequest(_StrictModel):
    project: ProjectIn
    n_samples: int = Field(default=5000, ge=100, le=200000)
    seed: int = 42
    distribution: Literal["beta_pert", "triangular"] = "beta_pert"
    deadline: Optional[float] = Field(default=None, ge=0)
    n_bins: int = Field(default=25, ge=5, le=100)


class CrashingRequest(_StrictModel):
    project: ProjectIn
    target_duration: Optional[float] = Field(default=None, ge=0)


class RCPSPRequest(_StrictModel):
    project: ProjectIn
    method: Literal["serial", "parallel", "best"] = "best"
    priority_rule: Literal["LFT", "LST", "EFT", "EST", "MTS", "GRPW"] = "LFT"
    use_fbi: bool = True


class PSPLIBRequest(_StrictModel):
    content: str = Field(min_length=1)
    method: Literal["serial", "parallel", "best"] = "best"
    priority_rule: Literal["LFT", "LST", "EFT", "EST", "MTS", "GRPW"] = "LFT"
    use_fbi: bool = True


class SRCPSPRequest(_StrictModel):
    project: ProjectIn
    n_scenarios: int = Field(default=300, ge=20, le=5000)
    cv: float = Field(default=0.25, gt=0.0, le=1.0)
    distribution: Literal["triangular", "lognormal"] = "triangular"
    seed: int = 42


def to_core_project(payload: ProjectIn) -> Project:
    tasks = [
        Task(
            id=t.id,
            name=t.name,
            duration=t.duration,
            optimistic=t.optimistic,
            most_likely=t.most_likely,
            pessimistic=t.pessimistic,
            crash_duration=t.crash_duration,
            crash_cost_per_unit=t.crash_cost_per_unit,
            resources=tuple(t.resources),
        )
        for t in payload.tasks
    ]
    edges = [PrecedenceEdge(u=e.u, v=e.v, lag=e.lag) for e in payload.edges]
    constraints = [
        GeneralizedConstraint(
            u=c.u,
            v=c.v,
            rel=c.rel,
            min_lag=c.min_lag,
            max_lag=c.max_lag,
            label=c.label,
        )
        for c in payload.constraints
    ]
    return Project(
        name=payload.name,
        tasks=tasks,
        edges=edges,
        constraints=constraints,
        resource_capacities=tuple(payload.resource_capacities),
        resource_names=tuple(payload.resource_names),
    )