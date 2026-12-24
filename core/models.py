"""Data models for ProjectCPM (M1 mathematical mapping)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

RelationType = Literal["FS", "SS", "FF", "SF"]


@dataclass(frozen=True)
class Task:
    """Represents a project activity j in J = {0, 1, ..., n, n+1}."""

    id: int
    name: str
    duration: float
    # PERT three-point estimates (optional)
    optimistic: Optional[float] = None   # a_j
    most_likely: Optional[float] = None  # m_j
    pessimistic: Optional[float] = None  # b_j
    # Crashing parameters (optional)
    crash_duration: Optional[float] = None  # d_min_j (d̲_j)
    crash_cost_per_unit: float = 0.0        # c_j
    # RCPSP renewable resource demands r_jk (optional)
    resources: tuple[int, ...] = ()

    @property
    def eff_min_duration(self) -> float:
        return self.duration if self.crash_duration is None else self.crash_duration


@dataclass(frozen=True)
class PrecedenceEdge:
    """Standard Finish-to-Start (FS) edge (u, v) with optional lag."""

    u: int
    v: int
    lag: float = 0.0


@dataclass(frozen=True)
class GeneralizedConstraint:
    """Generalized precedence constraint between tasks u and v.

    min_lag is not None enforces: Anchor(v) - Anchor(u) >= min_lag
    max_lag is not None enforces: Anchor(v) - Anchor(u) <= max_lag
    where Anchor depends on rel in {FS, SS, FF, SF}:
      FS: S_v - F_u
      SS: S_v - S_u
      FF: F_v - F_u
      SF: F_v - S_u
    """

    u: int
    v: int
    rel: RelationType = "FS"
    min_lag: Optional[float] = 0.0
    max_lag: Optional[float] = None
    label: str = ""


@dataclass
class Project:
    """Complete project representation."""

    name: str
    tasks: list[Task]
    edges: list[PrecedenceEdge] = field(default_factory=list)
    constraints: list[GeneralizedConstraint] = field(default_factory=list)
    resource_capacities: tuple[int, ...] = ()
    resource_names: tuple[str, ...] = ()

    def task_map(self) -> dict[int, Task]:
        return {t.id: t for t in self.tasks}


@dataclass
class TaskSchedule:
    """Computed CPM timing attributes for a single task."""

    id: int
    name: str
    duration: float
    es: float
    ef: float
    ls: float
    lf: float
    total_float: float   # slack = LF - d - ES = LS - ES
    free_float: float    # min_{(j,k)} ES_k - EF_j
    is_critical: bool


@dataclass
class CPMResult:
    """Output of CPM DAG analysis (T1-T3 / F2 / F5)."""

    project_duration: float
    topo_order: list[int]
    schedules: dict[int, TaskSchedule]
    critical_tasks: list[int]
    critical_paths: list[list[int]]
    critical_paths_truncated: bool = False
    status_date: float = 0.0
    baseline_duration: Optional[float] = None
    delta_duration: Optional[float] = None


@dataclass
class ConstraintResult:
    """Output of Generalized Precedence / Bellman-Ford analysis (T5)."""

    feasible: bool
    project_duration: Optional[float] = None
    schedules: dict[int, TaskSchedule] = field(default_factory=dict)
    critical_tasks: list[int] = field(default_factory=list)
    positive_cycle: list[int] = field(default_factory=list)
    cycle_weight: float = 0.0
    cycle_explanations: list[str] = field(default_factory=list)


@dataclass
class PERTResult:
    """Output of PERT analytical + Monte Carlo analysis (T4 / F3)."""

    distribution: str
    n_samples: int
    seed: int
    analytical_mean: float
    analytical_std: float
    analytical_cp: list[int]
    analytical_prob_on_time: Optional[float]
    mc_mean: float
    mc_std: float
    mc_min: float
    mc_max: float
    percentiles: dict[str, float]
    mc_prob_on_time: Optional[float]
    deadline: Optional[float]
    criticality_index: dict[int, float]
    histogram_bins: list[float]
    histogram_counts: list[int]


@dataclass
class CrashingPoint:
    """One breakpoint on the optimal Time-Cost Pareto frontier (T6 / F4)."""

    duration: float
    total_crash_cost: float
    marginal_slope: float
    task_durations: dict[int, float]
    crashed_amounts: dict[int, float]
    critical_cut_tasks: list[int]


@dataclass
class CrashingResult:
    """Complete Time-Cost Trade-off curve computed via Fulkerson's algorithm."""

    normal_duration: float
    min_duration: float
    points: list[CrashingPoint]
    target_point: Optional[CrashingPoint] = None
    feasible_target: bool = True
    message: str = ""


@dataclass
class RCPSPInstance:
    """Single-Mode RCPSP instance (compatible with PSPLIB .sm format)."""

    name: str
    num_jobs: int                  # includes dummy source 0 and dummy sink n+1
    durations: list[int]           # length num_jobs
    successors: list[list[int]]    # successors[j] = list of successor job indices
    demands: list[list[int]]       # demands[j][k] = r_{jk}
    capacities: list[int]          # capacities[k] = R_k
    horizon: int = 0
    names: list[str] = field(default_factory=list)


@dataclass
class RCPSPResult:
    """Solution of a single-mode RCPSP instance (T7 / F6)."""

    method: str
    priority_rule: str
    fbi_applied: bool
    makespan: int
    cpm_lower_bound: int
    resource_lower_bound: int
    best_lower_bound: int
    gap_to_lb_pct: float
    start_times: list[int]
    finish_times: list[int]
    resource_profile: list[list[int]]  # resource_profile[k][t]
    feasible: bool
    violations: list[str] = field(default_factory=list)
    runtime_ms: float = 0.0


@dataclass
class SRCPSPResult:
    """Evaluation result for Stochastic RCPSP extension."""

    n_scenarios: int
    seed: int
    distribution: str
    cv: float
    policies: dict[str, dict[str, float]]
    sample_makespans: dict[str, list[float]]
    best_policy: str
