export type RelationType = "FS" | "SS" | "FF" | "SF";
export type RcpspMethod = "serial" | "parallel" | "best";
export type PriorityRule = "LFT" | "LST" | "EFT" | "EST" | "MTS" | "GRPW";

export interface ApiTaskIn {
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

export interface ApiEdgeIn {
  u: number;
  v: number;
  lag?: number;
}

export interface ApiConstraintIn {
  u: number;
  v: number;
  rel?: RelationType;
  min_lag?: number | null;
  max_lag?: number | null;
  label?: string;
}

export interface ApiProjectIn {
  name: string;
  tasks: ApiTaskIn[];
  edges: ApiEdgeIn[];
  constraints: ApiConstraintIn[];
  resource_capacities: number[];
  resource_names: string[];
}

export interface ApiTaskSchedule {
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

export interface ApiValidationReport {
  valid: boolean;
  errors: string[];
  warnings: string[];
}

export interface ApiCPMResult {
  project_duration: number;
  topo_order: number[];
  schedules: Record<string, ApiTaskSchedule>;
  critical_tasks: number[];
  critical_paths: number[][];
  critical_paths_truncated: boolean;
  status_date: number;
  baseline_duration: number | null;
  delta_duration: number | null;
}

export interface ApiConstraintResult {
  feasible: boolean;
  project_duration: number | null;
  schedules: Record<string, ApiTaskSchedule>;
  critical_tasks: number[];
  positive_cycle: number[];
  cycle_weight: number;
  cycle_explanations: string[];
}

export interface ApiPERTResult {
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

export interface ApiCrashingResult {
  normal_duration: number;
  min_duration: number;
  points: ApiCrashingPoint[];
  target_point: ApiCrashingPoint | null;
  feasible_target: boolean;
  message: string;
}

export interface ApiRCPSPResult {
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

export class ApiError extends Error {
  public readonly status: number;
  public readonly errors: string[];

  constructor(status: number, errors: string[]) {
    super(errors.join("; ") || `HTTP ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });

  if (!res.ok) {
    let errors: string[] = [`Lỗi máy chủ (HTTP ${res.status})`];
    try {
      const body = (await res.json()) as {
        detail?: { errors?: string[] } | Array<{ loc?: unknown[]; msg?: string }> | string;
      };
      if (typeof body.detail === "string") {
        errors = [body.detail];
      } else if (Array.isArray(body.detail)) {
        errors = body.detail.map((d) => `${(d.loc ?? []).join(".")}: ${d.msg ?? "invalid"}`);
      } else if (body.detail && Array.isArray(body.detail.errors)) {
        errors = body.detail.errors;
      }
    } catch {
      // Giữ thông báo HTTP mặc định nếu body không phải JSON
    }
    throw new ApiError(res.status, errors);
  }

  return (await res.json()) as T;
}

export const checkHealth = () =>
  requestJson<{ status: string; service: string }>("/health");

export const fetchSampleProject = () =>
  requestJson<ApiProjectIn>("/api/sample-project");

export const validateProjectApi = (project: ApiProjectIn) =>
  requestJson<ApiValidationReport>("/api/validate", {
    method: "POST",
    body: JSON.stringify(project),
  });

export const solveCpmApi = (project: ApiProjectIn, maxCriticalPaths = 50) =>
  requestJson<ApiCPMResult>("/api/cpm", {
    method: "POST",
    body: JSON.stringify({ project, max_critical_paths: maxCriticalPaths }),
  });

export const updateProgressApi = (params: {
  project: ApiProjectIn;
  statusDate: number;
  completedTasks: Record<number, [number, number]>;
  inProgressRemaining: Record<number, number>;
  maxCriticalPaths?: number;
}) =>
  requestJson<ApiCPMResult>("/api/cpm/progress", {
    method: "POST",
    body: JSON.stringify({
      project: params.project,
      status_date: params.statusDate,
      completed_tasks: params.completedTasks,
      in_progress_remaining: params.inProgressRemaining,
      max_critical_paths: params.maxCriticalPaths ?? 50,
    }),
  });

export const solveConstraintsApi = (project: ApiProjectIn) =>
  requestJson<ApiConstraintResult>("/api/constraints", {
    method: "POST",
    body: JSON.stringify(project),
  });

export const solvePertApi = (params: {
  project: ApiProjectIn;
  nSamples?: number;
  seed?: number;
  distribution?: "beta_pert" | "triangular";
  deadline?: number | null;
  nBins?: number;
}) =>
  requestJson<ApiPERTResult>("/api/pert", {
    method: "POST",
    body: JSON.stringify({
      project: params.project,
      n_samples: params.nSamples ?? 2000,
      seed: params.seed ?? 42,
      distribution: params.distribution ?? "beta_pert",
      deadline: params.deadline ?? null,
      n_bins: params.nBins ?? 10,
    }),
  });

export const solveCrashingApi = (project: ApiProjectIn, targetDuration?: number | null) =>
  requestJson<ApiCrashingResult>("/api/crashing", {
    method: "POST",
    body: JSON.stringify({
      project,
      target_duration: targetDuration ?? null,
    }),
  });

export const solveRcpspApi = (params: {
  project: ApiProjectIn;
  method?: RcpspMethod;
  priorityRule?: PriorityRule;
  useFbi?: boolean;
}) =>
  requestJson<ApiRCPSPResult>("/api/rcpsp", {
    method: "POST",
    body: JSON.stringify({
      project: params.project,
      method: params.method ?? "best",
      priority_rule: params.priorityRule ?? "LFT",
      use_fbi: params.useFbi ?? true,
    }),
  });

export const solvePsplibApi = (params: {
  content: string;
  method?: RcpspMethod;
  priorityRule?: PriorityRule;
  useFbi?: boolean;
}) =>
  requestJson<ApiRCPSPResult>("/api/rcpsp/psplib", {
    method: "POST",
    body: JSON.stringify({
      content: params.content,
      method: params.method ?? "best",
      priority_rule: params.priorityRule ?? "LFT",
      use_fbi: params.useFbi ?? true,
    }),
  });
