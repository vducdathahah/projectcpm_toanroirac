"""Input validation and clear Vietnamese/English diagnostics (R6)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Project


class ValidationError(ValueError):
    """Raised when project input fails mathematical or schema checks."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass
class ValidationReport:
    valid: bool
    errors: list[str]
    warnings: list[str]


def validate_project(
    project: Project,
    *,
    require_pert: bool = False,
    require_crashing: bool = False,
    require_resources: bool = False,
    check_dag: bool = True,
) -> ValidationReport:
    """Validate project data and return structured error/warning lists."""
    errors: list[str] = []
    warnings: list[str] = []

    if not project.tasks:
        errors.append("Danh sách công việc trống.")
        return ValidationReport(valid=False, errors=errors, warnings=warnings)

    ids = [t.id for t in project.tasks]
    if len(ids) != len(set(ids)):
        seen: set[int] = set()
        dups: set[int] = set()
        for tid in ids:
            if tid in seen:
                dups.add(tid)
            seen.add(tid)
        errors.append(f"Trùng lặp mã công việc: {sorted(dups)}.")

    id_set = set(ids)
    num_res = len(project.resource_capacities)

    for t in project.tasks:
        if not math.isfinite(t.duration) or t.duration < 0:
            errors.append(f"Công việc {t.id} ({t.name}) có thời lượng không hợp lệ/âm: {t.duration}.")
        if require_pert:
            a = t.optimistic if t.optimistic is not None else t.duration
            m = t.most_likely if t.most_likely is not None else t.duration
            b = t.pessimistic if t.pessimistic is not None else t.duration
            if not (math.isfinite(a) and math.isfinite(m) and math.isfinite(b)) or a < 0 or m < 0 or b < 0:
                errors.append(f"Công việc {t.id}: bộ ba PERT (a, m, b) phải hữu hạn và không âm.")
            elif not (a <= m <= b):
                errors.append(
                    f"Công việc {t.id}: bộ ba PERT sai thứ tự (a={a}, m={m}, b={b}); cần a <= m <= b."
                )
        if require_crashing:
            d_min = t.eff_min_duration
            if not math.isfinite(d_min) or d_min < 0:
                errors.append(f"Công việc {t.id}: thời lượng rút ngắn tối thiểu không hợp lệ/âm ({d_min}).")
            elif math.isfinite(t.duration) and d_min > t.duration + 1e-12:
                errors.append(
                    f"Công việc {t.id}: crash_duration ({d_min}) > duration ({t.duration})."
                )
            if not math.isfinite(t.crash_cost_per_unit) or t.crash_cost_per_unit < 0:
                errors.append(f"Công việc {t.id}: chi phí rút ngắn không hợp lệ/âm ({t.crash_cost_per_unit}).")
        if require_resources and num_res > 0:
            if len(t.resources) not in (0, num_res):
                errors.append(
                    f"Công việc {t.id}: số chiều tài nguyên ({len(t.resources)}) không khớp ({num_res})."
                )
            for k, req in enumerate(t.resources):
                if req < 0:
                    errors.append(f"Công việc {t.id}: nhu cầu tài nguyên R{k+1} âm ({req}).")
                if k < num_res and req > project.resource_capacities[k]:
                    errors.append(
                        f"Công việc {t.id}: nhu cầu R{k+1} ({req}) vượt quá sức chứa ({project.resource_capacities[k]})."
                    )

    edge_pairs: set[tuple[int, int]] = set()
    for e in project.edges:
        if e.u not in id_set or e.v not in id_set:
            errors.append(f"Cạnh ({e.u}, {e.v}) tham chiếu công việc không tồn tại.")
        elif e.u == e.v:
            errors.append(f"Phát hiện tự khuyên (self-loop) tại công việc {e.u}.")
        if not math.isfinite(e.lag):
            errors.append(f"Cạnh ({e.u}, {e.v}) có độ trễ không hữu hạn: {e.lag}.")
        if (e.u, e.v) in edge_pairs:
            warnings.append(f"Cạnh trùng lặp ({e.u}, {e.v}) sẽ được hợp nhất theo độ trễ lớn nhất.")
        edge_pairs.add((e.u, e.v))

    for c in project.constraints:
        if c.u not in id_set or c.v not in id_set:
            errors.append(f"Ràng buộc ({c.u}, {c.v}, {c.rel}) tham chiếu công việc không tồn tại.")
        if c.u == c.v:
            errors.append(f"Ràng buộc tự tham chiếu tại công việc {c.u}.")
        if c.rel not in ("FS", "SS", "FF", "SF"):
            errors.append(f"Loại ràng buộc không hợp lệ: {c.rel}.")
        if c.min_lag is not None and not math.isfinite(c.min_lag):
            errors.append(f"Ràng buộc ({c.u}, {c.v}, {c.rel}): min_lag không hữu hạn ({c.min_lag}).")
        if c.max_lag is not None and not math.isfinite(c.max_lag):
            errors.append(f"Ràng buộc ({c.u}, {c.v}, {c.rel}): max_lag không hữu hạn ({c.max_lag}).")
        if (
            c.min_lag is not None
            and c.max_lag is not None
            and math.isfinite(c.min_lag)
            and math.isfinite(c.max_lag)
            and c.min_lag > c.max_lag + 1e-12
        ):
            errors.append(
                f"Ràng buộc ({c.u}, {c.v}, {c.rel}): min_lag ({c.min_lag}) > max_lag ({c.max_lag})."
            )

    if require_resources:
        for k, cap in enumerate(project.resource_capacities):
            if cap < 0:
                errors.append(f"Sức chứa tài nguyên R{k+1} âm ({cap}).")

    if check_dag and not errors and project.edges:
        from .cpm import find_cycle

        cyc = find_cycle(ids, project.edges)
        if cyc is not None:
            errors.append("Đồ thị có chu trình (không phải DAG): " + " -> ".join(map(str, cyc)))

    return ValidationReport(valid=(len(errors) == 0), errors=errors, warnings=warnings)
