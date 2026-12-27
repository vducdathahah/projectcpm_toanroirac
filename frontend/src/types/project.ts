export type DependencyType = "FS" | "SS" | "FF" | "SF";

export interface Dependency {
  from: string;
  to: string;
  type: DependencyType;
  lag: number;
  maxLag?: number; // F7: ràng buộc độ trễ tối đa (nếu có)
}

export interface ResourceDemand {
  [resourceName: string]: number;
}

export interface TaskInput {
  id: string;
  name: string;
  duration: number;
  a: number; // PERT optimistic
  m: number; // PERT most likely
  b: number; // PERT pessimistic
  dMin: number; // F4: min duration when crashing
  dMax: number; // F4: normal max duration
  crashCost: number; // F4: cost per unit time reduced (triệu VNĐ/ngày)
  progress: number; // F5: 0..100%
  actualStart?: number; // F5: ngày bắt đầu thực tế (mặc định = ES kế hoạch)
  actualDuration?: number; // F5: thời lượng thực tế khi đã xong 100%
  remaining?: number; // F5: thời gian còn lại khi đang làm dở
  resources: ResourceDemand;
}

export interface ScheduledTask extends TaskInput {
  es: number;
  ef: number;
  ls: number;
  lf: number;
  slack: number; // Total Float
  freeFloat: number;
  isCritical: boolean;
  // Lịch khả thi tài nguyên từ RCPSP (F6)
  feasStart: number;
  feasEnd: number;
}

export interface ResourceCapacity {
  name: string;
  capacity: number;
  unit: string;
}

export interface DailyResourceUsage {
  day: number;
  usage: { [resourceName: string]: number };
  activeTaskIds: string[];
}

export interface PertBin {
  label: string;
  start: number;
  end: number;
  count: number;
  cumProb: number;
}

export interface CrashingPoint {
  deadline: number;
  totalCost: number;
  crashedTasks: Array<{
    id: string;
    name: string;
    reduced: number;
    cost: number;
  }>;
}

export interface ConflictError {
  code: "CYCLE_DETECTED" | "MAX_LAG_CONFLICT";
  title: string;
  explanation: string;
  cycleNodes: string[];
  cycleEdges: Array<{ from: string; to: string; weightLabel: string }>;
  totalWeightLabel?: string;
}

export interface ValidationIssue {
  field: string;
  taskId?: string;
  message: string;
  severity: "error" | "warning";
}

export type ScenarioKey = "normal" | "cycle_error" | "maxlag_error";

export type ScheduleMode = "early" | "feasible" | "actual";
