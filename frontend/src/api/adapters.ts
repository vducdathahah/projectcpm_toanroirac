import {
  ConflictError,
  CrashingPoint,
  DailyResourceUsage,
  Dependency,
  PertBin,
  ResourceCapacity,
  ScheduledTask,
  TaskInput,
} from "../types/project";
import {
  ApiConstraintIn,
  ApiConstraintResult,
  ApiCPMResult,
  ApiCrashingResult,
  ApiEdgeIn,
  ApiPERTResult,
  ApiProjectIn,
  ApiRCPSPResult,
} from "./client";

export interface IdMaps {
  idToNumeric: Record<string, number>;
  numericToId: Record<number, string>;
}

function buildIdMaps(tasks: TaskInput[]): IdMaps {
  const idToNumeric: Record<string, number> = {};
  const numericToId: Record<number, string> = {};
  const used = new Set<number>();

  // Ưu tiên tách số nguyên nếu duy nhất (ví dụ "1" -> 1 hoặc "T1" -> 1)
  let allParsed = true;
  const parsed: number[] = [];
  for (const t of tasks) {
    const m = t.id.match(/^(?:T)?(\d+)$/i);
    if (!m) {
      allParsed = false;
      break;
    }
    const num = Number(m[1]);
    if (!Number.isInteger(num) || used.has(num)) {
      allParsed = false;
      break;
    }
    used.add(num);
    parsed.push(num);
  }

  tasks.forEach((t, idx) => {
    const num = allParsed ? parsed[idx] : idx + 1;
    idToNumeric[t.id] = num;
    numericToId[num] = t.id;
  });

  return { idToNumeric, numericToId };
}

export function apiProjectToUi(project: ApiProjectIn): {
  name: string;
  tasks: TaskInput[];
  dependencies: Dependency[];
  capacities: ResourceCapacity[];
  maps: IdMaps;
} {
  const capacities: ResourceCapacity[] = project.resource_capacities.map((cap, idx) => ({
    name: project.resource_names[idx] ?? `R${idx + 1}`,
    capacity: cap,
    unit: "đv",
  }));

  const idToNumeric: Record<string, number> = {};
  const numericToId: Record<number, string> = {};

  const tasks: TaskInput[] = project.tasks.map((t) => {
    const sid = String(t.id);
    idToNumeric[sid] = t.id;
    numericToId[t.id] = sid;
    const resources: Record<string, number> = {};
    capacities.forEach((c, idx) => {
      resources[c.name] = t.resources?.[idx] ?? 0;
    });
    return {
      id: sid,
      name: t.name,
      duration: t.duration,
      a: t.optimistic ?? t.duration,
      m: t.most_likely ?? t.duration,
      b: t.pessimistic ?? t.duration,
      dMin: t.crash_duration ?? t.duration,
      dMax: t.duration,
      crashCost: t.crash_cost_per_unit ?? 0,
      progress: 0,
      resources,
    };
  });

  const dependencies: Dependency[] = [
    ...project.edges.map((e) => ({
      from: String(e.u),
      to: String(e.v),
      type: "FS" as const,
      lag: e.lag ?? 0,
    })),
    ...project.constraints.map((c) => ({
      from: String(c.u),
      to: String(c.v),
      type: c.rel ?? "FS",
      lag: c.min_lag ?? 0,
      maxLag: c.max_lag ?? undefined,
    })),
  ];

  return {
    name: project.name,
    tasks,
    dependencies,
    capacities,
    maps: { idToNumeric, numericToId },
  };
}

export function uiToApiProject(
  name: string,
  tasks: TaskInput[],
  dependencies: Dependency[],
  capacities: ResourceCapacity[]
): { project: ApiProjectIn; maps: IdMaps } {
  const maps = buildIdMaps(tasks);
  const resNames = capacities.map((c) => c.name);
  const resCaps = capacities.map((c) => c.capacity);

  const apiTasks = tasks.map((t) => ({
    id: maps.idToNumeric[t.id],
    name: t.name,
    duration: t.duration,
    optimistic: t.a,
    most_likely: t.m,
    pessimistic: t.b,
    crash_duration: t.dMin,
    crash_cost_per_unit: t.crashCost,
    resources: resNames.map((rn) => Math.max(0, Math.round(t.resources[rn] ?? 0))),
  }));

  const edges: ApiEdgeIn[] = [];
  const constraints: ApiConstraintIn[] = [];

  for (const d of dependencies) {
    const u = maps.idToNumeric[d.from];
    const v = maps.idToNumeric[d.to];
    if (u === undefined || v === undefined) continue;
    if (d.type === "FS") {
      edges.push({ u, v, lag: d.lag });
    }
    constraints.push({
      u,
      v,
      rel: d.type,
      min_lag: d.lag,
      max_lag: d.maxLag ?? null,
    });
  }

  return {
    project: {
      name,
      tasks: apiTasks,
      edges,
      constraints,
      resource_capacities: resCaps,
      resource_names: resNames,
    },
    maps,
  };
}

export function buildScheduledTasks(
  tasks: TaskInput[],
  cpm: ApiCPMResult,
  rcpsp: ApiRCPSPResult | null,
  maps: IdMaps
): ScheduledTask[] {
  // Khớp thứ tự core.io_psplib.project_to_rcpsp: sắp xếp tăng dần theo task.id
  const sortedNumericIds = Object.keys(maps.numericToId)
    .map(Number)
    .sort((a, b) => a - b);

  const rcpspIdxBySid: Record<string, number> = {};
  sortedNumericIds.forEach((numId, idx) => {
    rcpspIdxBySid[maps.numericToId[numId]] = idx;
  });

  return tasks.map((t) => {
    const numId = maps.idToNumeric[t.id];
    const sch = cpm.schedules[String(numId)];
    const rIdx = rcpspIdxBySid[t.id];

    const es = sch ? sch.es : 0;
    const ef = sch ? sch.ef : t.duration;
    const ls = sch ? sch.ls : es;
    const lf = sch ? sch.lf : ef;
    const slack = sch ? sch.total_float : 0;
    const isCritical = sch ? sch.is_critical : false;

    const feasStart =
      rcpsp && rIdx !== undefined && rIdx < rcpsp.start_times.length
        ? rcpsp.start_times[rIdx]
        : es;
    const feasEnd =
      rcpsp && rIdx !== undefined && rIdx < rcpsp.finish_times.length
        ? rcpsp.finish_times[rIdx]
        : ef;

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

export function constraintResultToConflict(
  res: ApiConstraintResult,
  numericToId: Record<number, string>,
  fallbackCode: "CYCLE_DETECTED" | "MAX_LAG_CONFLICT" = "MAX_LAG_CONFLICT"
): ConflictError | null {
  if (res.feasible) return null;

  const nodes = res.positive_cycle.map((n) => numericToId[n] ?? String(n));
  const uniqueNodes = Array.from(new Set(nodes));
  const cycleEdges: ConflictError["cycleEdges"] = [];

  for (let i = 0; i < nodes.length - 1; i++) {
    cycleEdges.push({
      from: nodes[i],
      to: nodes[i + 1],
      weightLabel: res.cycle_explanations[i] ?? "xung đột",
    });
  }

  return {
    code: fallbackCode,
    title:
      fallbackCode === "CYCLE_DETECTED"
        ? "Phát hiện chu trình phụ thuộc (Bellman-Ford / API)"
        : "Mâu thuẫn ràng buộc độ trễ tối đa (Bellman-Ford / F7)",
    explanation:
      res.cycle_explanations.length > 0
        ? `Hệ vô nghiệm với chu trình ${nodes.join(" → ")} (tổng trọng số = +${res.cycle_weight.toFixed(2)} > 0). Chi tiết: ${res.cycle_explanations.join(" | ")}`
        : `Hệ vô nghiệm với chu trình dương tổng trọng số +${res.cycle_weight.toFixed(2)} > 0.`,
    cycleNodes: uniqueNodes,
    cycleEdges,
    totalWeightLabel: `+${res.cycle_weight.toFixed(2)} > 0`,
  };
}

export function pertResultToBins(pert: ApiPERTResult): PertBin[] {
  const bins: PertBin[] = [];
  const total = Math.max(pert.n_samples, 1);
  let cumulative = 0;

  for (let i = 0; i < pert.histogram_counts.length; i++) {
    const start = pert.histogram_bins[i] ?? 0;
    const end = pert.histogram_bins[i + 1] ?? start;
    const count = pert.histogram_counts[i] ?? 0;
    cumulative += count;
    bins.push({
      label: `${start.toFixed(1)}–${end.toFixed(1)}`,
      start,
      end,
      count,
      cumProb: Math.min(1, cumulative / total),
    });
  }
  return bins;
}

export function crashingResultToCurve(
  crashing: ApiCrashingResult,
  nameById: Record<string, string>,
  costPerUnitById: Record<string, number>,
  numericToId: Record<number, string>
): CrashingPoint[] {
  return crashing.points.map((pt) => {
    const crashedTasks = Object.entries(pt.crashed_amounts)
      .filter(([, amt]) => amt > 1e-9)
      .map(([rawId, reduced]) => {
        const sid = numericToId[Number(rawId)] ?? rawId;
        const unitCost = costPerUnitById[sid] ?? 0;
        return {
          id: sid,
          name: nameById[sid] ?? sid,
          reduced: Number(reduced.toFixed(2)),
          cost: Number((reduced * unitCost).toFixed(2)),
        };
      });

    return {
      deadline: Number(pt.duration.toFixed(2)),
      totalCost: Number(pt.total_crash_cost.toFixed(2)),
      crashedTasks,
    };
  });
}

export function computeDailyUsage(
  tasks: ScheduledTask[],
  capacities: ResourceCapacity[],
  mode: "early" | "feasible"
): DailyResourceUsage[] {
  const maxDay = Math.ceil(
    tasks.reduce(
      (acc, t) => Math.max(acc, mode === "early" ? t.ef : t.feasEnd),
      0
    )
  );
  const resourceNames = capacities.map((c) => c.name);
  const rows: DailyResourceUsage[] = [];

  for (let d = 0; d < maxDay; d++) {
    const usage: Record<string, number> = {};
    for (const rn of resourceNames) usage[rn] = 0;
    const activeTaskIds: string[] = [];

    for (const t of tasks) {
      const start = mode === "early" ? t.es : t.feasStart;
      const end = mode === "early" ? t.ef : t.feasEnd;
      if (d >= start && d < end) {
        activeTaskIds.push(t.id);
        for (const rn of resourceNames) {
          usage[rn] += t.resources[rn] ?? 0;
        }
      }
    }
    rows.push({ day: d + 1, usage, activeTaskIds });
  }
  return rows;
}

export function computeLayeredPositions(
  tasks: TaskInput[],
  dependencies: Dependency[]
): Record<string, { x: number; y: number }> {
  const indeg: Record<string, number> = {};
  const adj: Record<string, string[]> = {};
  const layer: Record<string, number> = {};

  for (const t of tasks) {
    indeg[t.id] = 0;
    adj[t.id] = [];
    layer[t.id] = 0;
  }
  for (const d of dependencies) {
    if (d.from in adj && d.to in indeg) {
      adj[d.from].push(d.to);
      indeg[d.to] += 1;
    }
  }

  const queue = tasks.filter((t) => indeg[t.id] === 0).map((t) => t.id);
  const visited = new Set<string>();
  while (queue.length > 0) {
    const u = queue.shift()!;
    visited.add(u);
    for (const v of adj[u] ?? []) {
      layer[v] = Math.max(layer[v], layer[u] + 1);
      indeg[v] -= 1;
      if (indeg[v] === 0) queue.push(v);
    }
  }

  // Fallback nếu đồ thị có chu trình
  tasks.forEach((t, idx) => {
    if (!visited.has(t.id)) layer[t.id] = idx % 4;
  });

  const groups: Record<number, string[]> = {};
  for (const t of tasks) {
    const lv = layer[t.id] ?? 0;
    if (!groups[lv]) groups[lv] = [];
    groups[lv].push(t.id);
  }

  const pos: Record<string, { x: number; y: number }> = {};
  Object.entries(groups).forEach(([lvStr, ids]) => {
    const lv = Number(lvStr);
    const totalH = ids.length * 130;
    const startY = Math.max(40, 220 - totalH / 2);
    ids.forEach((id, rowIdx) => {
      pos[id] = { x: 60 + lv * 210, y: startY + rowIdx * 130 };
    });
  });

  return pos;
}
