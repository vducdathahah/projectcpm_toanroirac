import {
  ConflictError,
  Dependency,
  PertBin,
  ResourceCapacity,
  ScheduledTask,
  TaskInput,
} from "../types/project";

// ====== Kiểu dữ liệu JSON từ FastAPI (snake_case) ======
interface ApiTask {
  id: number;
  name: string;
  duration: number;
  optimistic?: number | null;
  most_likely?: number | null;
  pessimistic?: number | null;
  crash_duration?: number | null;
  crash_cost_per_unit?: number;
  resources?: number[];
}

interface ApiEdge {
  u: number;
  v: number;
  lag?: number;
}

interface ApiConstraint {
  u: number;
  v: number;
  rel: "FS" | "SS" | "FF" | "SF";
  min_lag?: number | null;
  max_lag?: number | null;
  label?: string;
}

export interface ApiProjectPayload {
  name: string;
  tasks: ApiTask[];
  edges: ApiEdge[];
  constraints: ApiConstraint[];
  resource_capacities: number[];
  resource_names: string[];
}

export interface ApiValidationReport {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

interface ApiScheduleItem {
  id: number;
  name: string;
  duration: number;
  es: number;
  ef: number;
  ls: number;
  lf: number;
  total_float: number;
  free_float: number;
  is_critical: boolean;
}

export interface ApiCpmResponse {
  project_duration: number;
  topo_order: number[];
  schedules: Record<string, ApiScheduleItem>;
  critical_tasks: number[];
  critical_paths: number[][];
  critical_paths_truncated: boolean;
  status_date: number;
  baseline_duration: number | null;
  delta_duration: number | null;
}

export interface ApiConstraintsResponse {
  feasible: boolean;
  project_duration: number;
  schedules: Record<string, ApiScheduleItem>;
  critical_tasks: number[];
  positive_cycle: number[];
  cycle_weight: number;
  cycle_explanations: string[];
}

export interface ApiPertResponse {
  distribution: string;
  n_samples: number;
  seed: number;
  analytical_mean: number;
  analytical_std: number;
  analytical_cp: number[];
  analytical_prob_on_time: number | null;
  mc_mean: number;
  mc_std: number;
  mc_min: number;
  mc_max: number;
  percentiles: Record<string, number>;
  mc_prob_on_time: number | null;
  deadline: number | null;
  criticality_index: Record<string, number>;
  histogram_bins: number[];
  histogram_counts: number[];
}

export interface ApiCrashingPoint {
  duration: number;
  total_crash_cost: number;
  marginal_slope: number;
  task_durations: Record<string, number>;
  crashed_amounts: Record<string, number>;
  critical_cut_tasks: number[];
}

export interface ApiCrashingResponse {
  normal_duration: number;
  min_duration: number;
  points: ApiCrashingPoint[];
  target_point: ApiCrashingPoint | null;
  feasible_target: boolean;
  message: string;
}

export interface ApiRcpspResponse {
  method: string;
  priority_rule: string;
  fbi_applied: boolean;
  makespan: number;
  cpm_lower_bound: number;
  resource_lower_bound: number;
  best_lower_bound: number;
  gap_to_lb_pct: number;
  start_times: number[];
  finish_times: number[];
  resource_profile: number[][];
  feasible: boolean;
  violations: string[];
  runtime_ms: number;
}

export interface PertResultView {
  distribution: string;
  nSamples: number;
  seed: number;
  analyticalMean: number;
  analyticalStd: number;
  mcMean: number;
  mcStd: number;
  mcMin: number;
  mcMax: number;
  percentiles: Record<string, number>;
  bins: PertBin[];
}

export class ApiHttpError extends Error {
  status: number;
  errors: string[];

  constructor(status: number, errors: string[]) {
    super(errors.join(" | ") || `Lỗi HTTP ${status}`);
    this.status = status;
    this.errors = errors;
  }
}

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });

  if (!res.ok) {
    let errors: string[] = [`Lỗi máy chủ (${res.status})`];
    try {
      const body = await res.json();
      if (Array.isArray(body?.detail?.errors)) {
        errors = body.detail.errors.map(String);
      } else if (typeof body?.detail === "string") {
        errors = [body.detail];
      } else if (Array.isArray(body?.detail)) {
        errors = body.detail.map((item: { msg?: string; loc?: unknown[] }) =>
          item?.msg
            ? `${Array.isArray(item.loc) ? item.loc.join(".") + ": " : ""}${item.msg}`
            : JSON.stringify(item)
        );
      }
    } catch {
      // Giữ thông báo mặc định nếu response không phải JSON
    }
    throw new ApiHttpError(res.status, errors);
  }

  return (await res.json()) as T;
}

const cleanZero = (n: number): number => (Math.abs(n) < 1e-9 ? 0 : n);

export const formatTaskId = (id: number): string => `T${id}`;

export function fromApiProject(payload: ApiProjectPayload): {
  projectName: string;
  tasks: TaskInput[];
  dependencies: Dependency[];
  capacities: ResourceCapacity[];
} {
  const names =
    payload.resource_names.length > 0
      ? payload.resource_names
      : payload.resource_capacities.map((_, i) => `R${i + 1}`);

  const capacities: ResourceCapacity[] = names.map((name, idx) => ({
    name,
    capacity: payload.resource_capacities[idx] ?? 0,
    unit: "người",
  }));

  const tasks: TaskInput[] = payload.tasks.map((t) => {
    const resMap: Record<string, number> = {};
    names.forEach((name, idx) => {
      resMap[name] = t.resources?.[idx] ?? 0;
    });
    return {
      id: formatTaskId(t.id),
      name: t.name,
      duration: t.duration,
      a: t.optimistic ?? t.duration,
      m: t.most_likely ?? t.duration,
      b: t.pessimistic ?? t.duration,
      dMin: t.crash_duration ?? t.duration,
      dMax: t.duration,
      crashCost: t.crash_cost_per_unit ?? 0,
      progress: 0,
      resources: resMap,
    };
  });

  const depsFromEdges: Dependency[] = payload.edges.map((e) => ({
    from: formatTaskId(e.u),
    to: formatTaskId(e.v),
    type: "FS",
    lag: e.lag ?? 0,
  }));

  const depsFromConstraints: Dependency[] = payload.constraints.map((c) => ({
    from: formatTaskId(c.u),
    to: formatTaskId(c.v),
    type: c.rel,
    lag: c.min_lag ?? 0,
    ...(c.max_lag !== null && c.max_lag !== undefined ? { maxLag: c.max_lag } : {}),
  }));

  return {
    projectName: payload.name,
    tasks,
    dependencies: [...depsFromEdges, ...depsFromConstraints],
    capacities,
  };
}

export function toApiProject(
  name: string,
  tasks: TaskInput[],
  dependencies: Dependency[],
  capacities: ResourceCapacity[]
): ApiProjectPayload {
  const idMap = new Map<string, number>();
  const usedIds = new Set<number>();
  let nextFallbackId = 1;

  for (const t of tasks) {
    const match = t.id.trim().match(/^T?(\d+)$/i);
    if (match) {
      const num = Number(match[1]);
      if (!usedIds.has(num)) {
        idMap.set(t.id, num);
        usedIds.add(num);
      }
    }
  }
  for (const t of tasks) {
    if (!idMap.has(t.id)) {
      while (usedIds.has(nextFallbackId)) nextFallbackId++;
      idMap.set(t.id, nextFallbackId);
      usedIds.add(nextFallbackId);
    }
  }

  const resolveId = (rawId: string): number => {
    const mapped = idMap.get(rawId);
    if (mapped !== undefined) return mapped;
    const match = rawId.trim().match(/^T?(\d+)$/i);
    return match ? Number(match[1]) : 9999;
  };

  const apiTasks: ApiTask[] = tasks.map((t) => {
    const dur = Math.max(0, Number(t.duration) || 0);
    return {
      id: resolveId(t.id),
      name: t.name.trim() || t.id,
      duration: dur,
      optimistic: Math.max(0, Number(t.a) || 0),
      most_likely: Math.max(0, Number(t.m) || 0),
      pessimistic: Math.max(0, Number(t.b) || 0),
      crash_duration: Math.max(0, Math.min(Number(t.dMin) || 0, dur)),
      crash_cost_per_unit: Math.max(0, Number(t.crashCost) || 0),
      resources: capacities.map((cap) =>
        Math.max(0, Math.round(Number(t.resources[cap.name]) || 0))
      ),
    };
  });

  const edges: ApiEdge[] = [];
  const constraints: ApiConstraint[] = [];

  for (const d of dependencies) {
    const u = resolveId(d.from);
    const v = resolveId(d.to);
    const hasMaxLag = d.maxLag !== undefined && d.maxLag !== null && !Number.isNaN(d.maxLag);
    if (d.type === "FS" && !hasMaxLag) {
      edges.push({ u, v, lag: Number(d.lag) || 0 });
    } else {
      constraints.push({
        u,
        v,
        rel: d.type,
        min_lag: Number(d.lag) || 0,
        max_lag: hasMaxLag ? Number(d.maxLag) : null,
        label: `${d.from}→${d.to} (${d.type})`,
      });
    }
  }

  return {
    name,
    tasks: apiTasks,
    edges,
    constraints,
    resource_capacities: capacities.map((c) => Math.max(0, Math.round(c.capacity))),
    resource_names: capacities.map((c) => c.name),
  };
}

export function mergeScheduledTasks(
  tasks: TaskInput[],
  apiProject: ApiProjectPayload,
  cpm: ApiCpmResponse,
  rcpsp: ApiRcpspResponse | null
): ScheduledTask[] {
  return tasks.map((t, idx) => {
    const apiId = apiProject.tasks[idx]?.id;
    const sch = apiId !== undefined ? cpm.schedules[String(apiId)] : undefined;

    const es = cleanZero(sch?.es ?? 0);
    const ef = cleanZero(sch?.ef ?? t.duration);
    const ls = cleanZero(sch?.ls ?? es);
    const lf = cleanZero(sch?.lf ?? ef);
    const slack = cleanZero(sch?.total_float ?? 0);
    const isCritical = sch?.is_critical ?? Math.abs(slack) < 1e-6;

    const feasStart = rcpsp?.start_times?.[idx] ?? es;
    const feasEnd = rcpsp?.finish_times?.[idx] ?? ef;

    return {
      ...t,
      es,
      ef,
      ls,
      lf,
      slack,
      isCritical,
      feasStart,
      feasEnd,
    };
  });
}

export function toPertView(res: ApiPertResponse): PertResultView {
  const total = res.histogram_counts.reduce((sum, c) => sum + c, 0) || res.n_samples || 1;
  let cum = 0;
  const bins: PertBin[] = res.histogram_counts.map((count, i) => {
    const start = res.histogram_bins[i] ?? 0;
    const end = res.histogram_bins[i + 1] ?? start;
    cum += count;
    return {
      label: `${Math.round(start)}–${Math.round(end)}`,
      start,
      end,
      count,
      cumProb: cum / total,
    };
  });

  return {
    distribution: res.distribution,
    nSamples: res.n_samples,
    seed: res.seed,
    analyticalMean: res.analytical_mean,
    analyticalStd: res.analytical_std,
    mcMean: res.mc_mean,
    mcStd: res.mc_std,
    mcMin: res.mc_min,
    mcMax: res.mc_max,
    percentiles: res.percentiles,
    bins,
  };
}

export function toCycleConflict(errors: string[], fallbackNodes: string[]): ConflictError {
  const text = errors.join(" | ");
  const nodeMatches = text.match(/T?\d+(?:\s*(?:->|→)\s*T?\d+)+/);
  const parsedNodes = nodeMatches
    ? nodeMatches[0].split(/\s*(?:->|→)\s*/).map((raw) => (raw.startsWith("T") ? raw : `T${raw}`))
    : fallbackNodes;

  const edges: ConflictError["cycleEdges"] = [];
  for (let i = 0; i < parsedNodes.length - 1; i++) {
    edges.push({
      from: parsedNodes[i],
      to: parsedNodes[i + 1],
      weightLabel: "FS",
    });
  }

  return {
    code: "CYCLE_DETECTED",
    title: "Phát hiện chu trình phụ thuộc (R6 / F1)",
    explanation: text || "Đồ thị công việc có chu trình nên không tồn tại thứ tự tôpô hợp lệ.",
    cycleNodes: parsedNodes,
    cycleEdges: edges,
  };
}

export function toMaxLagConflict(res: ApiConstraintsResponse): ConflictError {
  const cycleNodes = res.positive_cycle.map((id) => formatTaskId(id));
  const cycleEdges: ConflictError["cycleEdges"] = [];
  for (let i = 0; i < cycleNodes.length - 1; i++) {
    cycleEdges.push({
      from: cycleNodes[i],
      to: cycleNodes[i + 1],
      weightLabel: res.cycle_explanations[i] ?? "Ràng buộc",
    });
  }

  return {
    code: "MAX_LAG_CONFLICT",
    title: "Mâu thuẫn ràng buộc Max-lag (F7 — Chu trình dương)",
    explanation:
      res.cycle_explanations.join(" · ") ||
      `Hệ bất đẳng thức chênh lệch không khả thi (tổng trọng số chu trình = +${res.cycle_weight}).`,
    cycleNodes,
    cycleEdges,
    totalWeightLabel: `+${res.cycle_weight}`,
  };
}

// ====== Các hàm gọi FastAPI qua Vite proxy (/api -> 127.0.0.1:8000) ======
export const fetchSampleProject = () =>
  requestJson<ApiProjectPayload>("/api/sample-project");

export const postValidate = (project: ApiProjectPayload) =>
  requestJson<ApiValidationReport>("/api/validate", {
    method: "POST",
    body: JSON.stringify(project),
  });

export const postCpm = (project: ApiProjectPayload, maxCriticalPaths = 50) =>
  requestJson<ApiCpmResponse>("/api/cpm", {
    method: "POST",
    body: JSON.stringify({ project, max_critical_paths: maxCriticalPaths }),
  });

export const postConstraints = (project: ApiProjectPayload) =>
  requestJson<ApiConstraintsResponse>("/api/constraints", {
    method: "POST",
    body: JSON.stringify(project),
  });

export const postPert = (project: ApiProjectPayload, nSamples = 5000, nBins = 12) =>
  requestJson<ApiPertResponse>("/api/pert", {
    method: "POST",
    body: JSON.stringify({
      project,
      n_samples: nSamples,
      seed: 42,
      distribution: "beta_pert",
      n_bins: nBins,
    }),
  });

export const postCrashing = (project: ApiProjectPayload) =>
  requestJson<ApiCrashingResponse>("/api/crashing", {
    method: "POST",
    body: JSON.stringify({ project }),
  });

export const postRcpsp = (project: ApiProjectPayload) =>
  requestJson<ApiRcpspResponse>("/api/rcpsp", {
    method: "POST",
    body: JSON.stringify({
      project,
      method: "best",
      priority_rule: "LFT",
      use_fbi: true,
    }),
  });