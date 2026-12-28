import { DailyResourceUsage, ResourceCapacity, ScheduledTask, ScheduleMode } from "../types/project";

const EPS = 1e-9;

/** Hiển thị số gọn: tối đa 2 chữ số thập phân, bỏ số 0 thừa. */
export const fmtNum = (n: number): string => String(Math.round(n * 100) / 100);

/** Khoảng thời gian [bắt đầu, kết thúc) của công việc theo loại lịch đang xem. */
export function taskWindow(t: ScheduledTask, mode: ScheduleMode): [number, number] {
  return mode === "feasible" ? [t.feasStart, t.feasEnd] : [t.es, t.ef];
}

/**
 * Mức sử dụng tài nguyên theo ngày, với tên tài nguyên lấy từ `capacities` (dữ liệu API).
 * Mức dùng của một ngày là đỉnh trong ngày đó, nên đúng cả khi mốc thời gian lẻ:
 * hai việc nối tiếp nhau trong cùng một ngày không bị cộng dồn.
 */
export function buildDailyUsage(
  tasks: ScheduledTask[],
  capacities: ResourceCapacity[],
  mode: ScheduleMode
): DailyResourceUsage[] {
  const items = tasks.map((t) => {
    const [start, end] = taskWindow(t, mode);
    return { t, start, end };
  });
  const rawHorizon = items.reduce((m, i) => Math.max(m, i.end), 0);
  const horizon = Number.isFinite(rawHorizon) ? Math.max(0, Math.ceil(rawHorizon - EPS)) : 0;

  return Array.from({ length: horizon }, (_, d) => {
    const active = items.filter((i) => i.end - i.start > EPS && i.start < d + 1 - EPS && i.end > d + EPS);
    // Mức dùng chỉ tăng khi có việc bắt đầu => chỉ cần xét đầu ngày và các mốc bắt đầu trong ngày
    const instants = [d, ...active.map((i) => i.start).filter((s) => s > d)];
    const usage: Record<string, number> = {};
    for (const cap of capacities) {
      usage[cap.name] = instants.reduce(
        (peak, at) =>
          Math.max(
            peak,
            active.reduce(
              (sum, i) =>
                i.start <= at + EPS && i.end > at + EPS ? sum + (i.t.resources[cap.name] ?? 0) : sum,
              0
            )
          ),
        0
      );
    }
    return { day: d + 1, usage, activeTaskIds: active.map((i) => i.t.id) };
  });
}

/** Các ngày có ít nhất một tài nguyên vượt sức chứa. */
export function findOverloadedDays(rows: DailyResourceUsage[], capacities: ResourceCapacity[]): number[] {
  return rows
    .filter((r) => capacities.some((c) => (r.usage[c.name] ?? 0) > c.capacity))
    .map((r) => r.day);
}
