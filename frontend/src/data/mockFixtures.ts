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

/**
 * DỮ LIỆU MẪU TĨNH (MOCK FIXTURES) — Dự án mẫu 10 công việc (theo yêu cầu N2, Đề tài 26)
 * Tên dự án: Thi công hạng mục nền móng & kết cấu bê tông.
 * Tất cả giá trị ES, EF, LS, LF, Slack, lịch khả thi, phân phối PERT và điểm Crashing
 * đều được tiền tính toán sẵn để phục vụ trực quan hóa giao diện độc lập.
 * Không chứa mã nguồn giải thuật CPM / Bellman-Ford / Fulkerson / RCPSP của thành viên khác.
 */

export const MOCK_PROJECT_NAME = "Thi công hạng mục nền móng & kết cấu (Mẫu 10 việc)";

export const MOCK_CAPACITIES: ResourceCapacity[] = [
  { name: "Nhân công", capacity: 11, unit: "người" },
  { name: "Thiết bị", capacity: 3, unit: "máy" },
];

export const MOCK_SCHEDULED_TASKS: ScheduledTask[] = [
  {
    id: "T1",
    name: "Khảo sát & dọn mặt bằng",
    duration: 3,
    a: 2, m: 3, b: 4,
    dMin: 2, dMax: 3, crashCost: 15, progress: 100,
    resources: { "Nhân công": 4, "Thiết bị": 1 },
    es: 0, ef: 3, ls: 0, lf: 3, slack: 0, isCritical: true,
    feasStart: 0, feasEnd: 3,
  },
  {
    id: "T2",
    name: "Đào đất hố móng",
    duration: 5,
    a: 4, m: 5, b: 8,
    dMin: 3, dMax: 5, crashCost: 25, progress: 100,
    resources: { "Nhân công": 5, "Thiết bị": 2 },
    es: 3, ef: 8, ls: 3, lf: 8, slack: 0, isCritical: true,
    feasStart: 3, feasEnd: 8,
  },
  {
    id: "T3",
    name: "Gia công cốt thép móng",
    duration: 6,
    a: 4, m: 6, b: 8,
    dMin: 4, dMax: 6, crashCost: 18, progress: 80,
    resources: { "Nhân công": 6, "Thiết bị": 1 },
    es: 3, ef: 9, ls: 6, lf: 12, slack: 3, isCritical: false,
    feasStart: 3, feasEnd: 9,
  },
  {
    id: "T4",
    name: "Lắp dựng cốp pha móng",
    duration: 4,
    a: 3, m: 4, b: 5,
    dMin: 3, dMax: 4, crashCost: 20, progress: 40,
    resources: { "Nhân công": 5, "Thiết bị": 1 },
    es: 8, ef: 12, ls: 8, lf: 12, slack: 0, isCritical: true,
    feasStart: 8, feasEnd: 12,
  },
  {
    id: "T5",
    name: "Lắp đặt hệ thống thoát nước",
    duration: 5,
    a: 3, m: 5, b: 9,
    dMin: 3, dMax: 5, crashCost: 12, progress: 20,
    resources: { "Nhân công": 4, "Thiết bị": 2 },
    es: 8, ef: 13, ls: 14, lf: 19, slack: 6, isCritical: false,
    feasStart: 9, feasEnd: 14,
  },
  {
    id: "T6",
    name: "Đổ bê tông móng",
    duration: 2,
    a: 2, m: 2, b: 4,
    dMin: 1, dMax: 2, crashCost: 40, progress: 0,
    resources: { "Nhân công": 8, "Thiết bị": 3 },
    es: 12, ef: 14, ls: 12, lf: 14, slack: 0, isCritical: true,
    feasStart: 14, feasEnd: 16,
  },
  {
    id: "T7",
    name: "Bảo dưỡng & tháo cốp pha",
    duration: 5,
    a: 4, m: 5, b: 6,
    dMin: 4, dMax: 5, crashCost: 30, progress: 0,
    resources: { "Nhân công": 4, "Thiết bị": 1 },
    es: 14, ef: 19, ls: 14, lf: 19, slack: 0, isCritical: true,
    feasStart: 16, feasEnd: 21,
  },
  {
    id: "T8",
    name: "Xây tường kỹ thuật & cột",
    duration: 7,
    a: 5, m: 7, b: 11,
    dMin: 5, dMax: 7, crashCost: 22, progress: 0,
    resources: { "Nhân công": 7, "Thiết bị": 2 },
    es: 14, ef: 21, ls: 16, lf: 23, slack: 2, isCritical: false,
    feasStart: 16, feasEnd: 23,
  },
  {
    id: "T9",
    name: "Lấp đất & đầm nén nền",
    duration: 4,
    a: 3, m: 4, b: 5,
    dMin: 3, dMax: 4, crashCost: 16, progress: 0,
    resources: { "Nhân công": 4, "Thiết bị": 2 },
    es: 19, ef: 23, ls: 19, lf: 23, slack: 0, isCritical: true,
    feasStart: 23, feasEnd: 27,
  },
  {
    id: "T10",
    name: "Nghiệm thu & bàn giao móng",
    duration: 2,
    a: 1, m: 2, b: 3,
    dMin: 1, dMax: 2, crashCost: 35, progress: 0,
    resources: { "Nhân công": 3, "Thiết bị": 1 },
    es: 23, ef: 25, ls: 23, lf: 25, slack: 0, isCritical: true,
    feasStart: 27, feasEnd: 29,
  },
];

export const MOCK_DEPENDENCIES: Dependency[] = [
  { from: "T1", to: "T2", type: "FS", lag: 0 },
  { from: "T1", to: "T3", type: "FS", lag: 0 },
  { from: "T2", to: "T4", type: "FS", lag: 0 },
  { from: "T2", to: "T5", type: "FS", lag: 0 },
  { from: "T3", to: "T6", type: "FS", lag: 0 },
  { from: "T4", to: "T6", type: "FS", lag: 0 },
  { from: "T6", to: "T7", type: "FS", lag: 0, maxLag: 7 }, // Ví dụ F7: tháo cốp pha trong vòng 7 ngày sau khi đổ bê tông
  { from: "T6", to: "T8", type: "FS", lag: 0 },
  { from: "T5", to: "T9", type: "FS", lag: 0 },
  { from: "T7", to: "T9", type: "FS", lag: 0 },
  { from: "T8", to: "T10", type: "FS", lag: 0 },
  { from: "T9", to: "T10", type: "FS", lag: 0 },
];

export const MOCK_EARLY_DURATION = 25;
export const MOCK_FEASIBLE_DURATION = 29;
export const MOCK_CRITICAL_PATH = ["T1", "T2", "T4", "T6", "T7", "T9", "T10"];

export const MOCK_INITIAL_INPUTS: TaskInput[] = MOCK_SCHEDULED_TASKS.map(
  ({ es: _es, ef: _ef, ls: _ls, lf: _lf, slack: _slack, isCritical: _ic, feasStart: _fs, feasEnd: _fe, ...rest }) => rest
);

// Helper thuần giao diện để tổng hợp hiển thị cột tài nguyên theo từng ngày từ lịch đã có sẵn
export function buildDailyUsage(
  tasks: ScheduledTask[],
  mode: "early" | "feasible"
): DailyResourceUsage[] {
  const maxDay = tasks.reduce(
    (acc, t) => Math.max(acc, mode === "early" ? t.ef : t.feasEnd),
    0
  );
  const rows: DailyResourceUsage[] = [];
  for (let d = 0; d < maxDay; d++) {
    const usage: { [k: string]: number } = { "Nhân công": 0, "Thiết bị": 0 };
    const activeTaskIds: string[] = [];
    for (const t of tasks) {
      const start = mode === "early" ? t.es : t.feasStart;
      const end = mode === "early" ? t.ef : t.feasEnd;
      if (d >= start && d < end) {
        activeTaskIds.push(t.id);
        for (const r of Object.keys(usage)) {
          usage[r] += t.resources[r] ?? 0;
        }
      }
    }
    rows.push({ day: d + 1, usage, activeTaskIds });
  }
  return rows;
}

// Dữ liệu mẫu lỗi để kiểm thử khả năng hiển thị trực quan F1 & F7
export const MOCK_CONFLICTS: Record<"cycle_error" | "maxlag_error", ConflictError> = {
  cycle_error: {
    code: "CYCLE_DETECTED",
    title: "Phát hiện chu trình quan hệ phụ thuộc (F1)",
    explanation:
      "Hệ ràng buộc mẫu chứa vòng lặp có hướng T4 → T6 → T7 → T4. Đồ thị không phải DAG nên không thể tính lịch CPM hợp lệ (dữ liệu mô phỏng đầu ra backend).",
    cycleNodes: ["T4", "T6", "T7"],
    cycleEdges: [
      { from: "T4", to: "T6", weightLabel: "FS +0" },
      { from: "T6", to: "T7", weightLabel: "FS +0" },
      { from: "T7", to: "T4", weightLabel: "FS +0 (lỗi)" },
    ],
  },
  maxlag_error: {
    code: "MAX_LAG_CONFLICT",
    title: "Mâu thuẫn ràng buộc độ trễ tối đa (F7 / T5)",
    explanation:
      "Giả lập hai ràng buộc xung đột giữa T6 (Đổ bê tông móng) và T7 (Bảo dưỡng & tháo cốp pha): yêu cầu chờ tối thiểu 8 ngày nhưng độ trễ tối đa cho phép là 7 ngày. Chu trình ràng buộc có tổng trọng số dương (+1 > 0), hệ vô nghiệm (dữ liệu mô phỏng đầu ra Bellman-Ford).",
    cycleNodes: ["T6", "T7"],
    cycleEdges: [
      { from: "T6", to: "T7", weightLabel: "min +8" },
      { from: "T7", to: "T6", weightLabel: "max -7" },
    ],
    totalWeightLabel: "+1 > 0",
  },
};

// Dữ liệu mẫu tĩnh cho F3 (PERT & mô phỏng Monte Carlo 2.000 lần, seed cố định)
export const MOCK_PERT_SUMMARY = {
  criticalMean: 25.67,
  criticalVariance: 1.111,
  criticalStd: 1.054,
  mcMean: 25.76,
  mcStd: 1.15,
  mcRuns: 2000,
  seed: 42,
};

export const MOCK_PERT_BINS: PertBin[] = [
  { label: "22–23", start: 22, end: 23, count: 18, cumProb: 0.009 },
  { label: "23–24", start: 23, end: 24, count: 94, cumProb: 0.056 },
  { label: "24–25", start: 24, end: 25, count: 410, cumProb: 0.261 },
  { label: "25–26", start: 25, end: 26, count: 648, cumProb: 0.585 },
  { label: "26–27", start: 26, end: 27, count: 560, cumProb: 0.865 },
  { label: "27–28", start: 27, end: 28, count: 213, cumProb: 0.972 },
  { label: "28–29", start: 28, end: 29, count: 53, cumProb: 0.998 },
  { label: "29–30", start: 29, end: 30, count: 4, cumProb: 1.0 },
];

// Dữ liệu mẫu tĩnh cho F4 (đường cong lồi chi phí rút ngắn tiến độ — tiền tính toán sẵn)
export const MOCK_CRASHING_CURVE: CrashingPoint[] = [
  { deadline: 25, totalCost: 0, crashedTasks: [] },
  {
    deadline: 24,
    totalCost: 15,
    crashedTasks: [{ id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 }],
  },
  {
    deadline: 23,
    totalCost: 31,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
    ],
  },
  {
    deadline: 22,
    totalCost: 51,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
    ],
  },
  {
    deadline: 21,
    totalCost: 76,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T2", name: "Đào đất hố móng", reduced: 1, cost: 25 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
    ],
  },
  {
    deadline: 20,
    totalCost: 101,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T2", name: "Đào đất hố móng", reduced: 2, cost: 50 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
    ],
  },
  {
    deadline: 19,
    totalCost: 131,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T2", name: "Đào đất hố móng", reduced: 2, cost: 50 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T7", name: "Bảo dưỡng & tháo cốp pha", reduced: 1, cost: 30 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
    ],
  },
  {
    deadline: 18,
    totalCost: 166,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T2", name: "Đào đất hố móng", reduced: 2, cost: 50 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T7", name: "Bảo dưỡng & tháo cốp pha", reduced: 1, cost: 30 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
      { id: "T10", name: "Nghiệm thu & bàn giao móng", reduced: 1, cost: 35 },
    ],
  },
  {
    deadline: 17,
    totalCost: 206,
    crashedTasks: [
      { id: "T1", name: "Khảo sát & dọn mặt bằng", reduced: 1, cost: 15 },
      { id: "T2", name: "Đào đất hố móng", reduced: 2, cost: 50 },
      { id: "T4", name: "Lắp dựng cốp pha móng", reduced: 1, cost: 20 },
      { id: "T6", name: "Đổ bê tông móng", reduced: 1, cost: 40 },
      { id: "T7", name: "Bảo dưỡng & tháo cốp pha", reduced: 1, cost: 30 },
      { id: "T9", name: "Lấp đất & đầm nén nền", reduced: 1, cost: 16 },
      { id: "T10", name: "Nghiệm thu & bàn giao móng", reduced: 1, cost: 35 },
    ],
  },
];

// Tọa độ mặc định cho sơ đồ mạng AoN (tầng theo thứ tự công việc để dễ quan sát)
export const INITIAL_NODE_POSITIONS: Record<string, { x: number; y: number }> = {
  T1: { x: 80, y: 205 },
  T2: { x: 280, y: 120 },
  T3: { x: 280, y: 310 },
  T4: { x: 480, y: 90 },
  T5: { x: 480, y: 230 },
  T6: { x: 680, y: 185 },
  T7: { x: 880, y: 110 },
  T8: { x: 880, y: 280 },
  T9: { x: 1080, y: 130 },
  T10: { x: 1260, y: 205 },
};
