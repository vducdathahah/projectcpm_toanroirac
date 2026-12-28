import React, { useMemo, useState } from "react";
import { ResourceCapacity, ScheduledTask, ScheduleMode } from "../types/project";
import { buildDailyUsage, fmtNum } from "../utils/schedule";
import { AlertCircle, BarChart3, CheckCircle2 } from "lucide-react";

interface ResourceChartProps {
  tasks: ScheduledTask[];
  capacities: ResourceCapacity[];
  mode: ScheduleMode;
  onModeChange: (mode: ScheduleMode) => void;
  hasActual: boolean;
  hasFeasible: boolean;
}

export const ResourceChart: React.FC<ResourceChartProps> = ({
  tasks,
  capacities,
  mode,
  onModeChange,
  hasActual,
  hasFeasible,
}) => {
  const [selectedResource, setSelectedResource] = useState(capacities[0]?.name ?? "");
  const [selectedDay, setSelectedDay] = useState<number | null>(null);

  const activeCap = capacities.find((c) => c.name === selectedResource) ?? capacities[0];
  const dailyRows = useMemo(() => buildDailyUsage(tasks, capacities, mode), [tasks, capacities, mode]);

  if (!activeCap || dailyRows.length === 0) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-6 text-sm text-slate-500">
        {activeCap ? "Chưa có lịch để vẽ biểu đồ tài nguyên." : "Dự án chưa khai báo tài nguyên."}
      </div>
    );
  }

  const overloadedDays = dailyRows.filter(
    (r) => (r.usage[activeCap.name] ?? 0) > activeCap.capacity
  );
  const maxUsage = dailyRows.reduce(
    (m, r) => Math.max(m, r.usage[activeCap.name] ?? 0),
    activeCap.capacity + 2
  );

  const chartHeight = 220;
  const inspected = selectedDay ? dailyRows.find((r) => r.day === selectedDay) : null;
  const taskMap = Object.fromEntries(tasks.map((t) => [t.id, t]));

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-4 h-4 text-indigo-600" />
          <h2 className="font-semibold text-slate-800 text-sm">
            Biểu đồ sử dụng & cảnh báo quá tải tài nguyên (F6)
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
            {capacities.map((c) => (
              <button
                key={c.name}
                onClick={() => setSelectedResource(c.name)}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  activeCap.name === c.name
                    ? "bg-slate-800 text-white"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {c.name} (R={c.capacity} {c.unit})
              </button>
            ))}
          </div>

          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
            <button
              onClick={() => {
                onModeChange("early");
                setSelectedDay(null);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition ${
                mode === "early" ? "bg-rose-600 text-white" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Lịch sớm nhất (CPM)
            </button>
            <button
              disabled={!hasFeasible}
              onClick={() => {
                onModeChange("feasible");
                setSelectedDay(null);
              }}
              className={`px-2.5 py-1 rounded-md font-medium transition ${
                mode === "feasible"
                  ? "bg-emerald-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Lịch khả thi (RCPSP)
            </button>
            {hasActual && (
              <button
                onClick={() => {
                  onModeChange("actual");
                  setSelectedDay(null);
                }}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  mode === "actual" ? "bg-sky-600 text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Theo thực tế (F5)
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Warning / Status banner */}
      <div
        className={`px-4 py-2.5 border-b text-xs flex items-start gap-2 ${
          overloadedDays.length > 0
            ? "bg-rose-50 border-rose-200 text-rose-800"
            : "bg-emerald-50 border-emerald-200 text-emerald-800"
        }`}
      >
        {overloadedDays.length > 0 ? (
          <>
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <strong>
                Cảnh báo quá tải {activeCap.name}: {overloadedDays.length} ngày vượt ngưỡng R = {activeCap.capacity} {activeCap.unit}.
              </strong>{" "}
              Các ngày quá tải:{" "}
              <span className="font-mono">
                {overloadedDays
                  .map((d) => `Ngày ${d.day} (${fmtNum(d.usage[activeCap.name])}/${activeCap.capacity})`)
                  .join(", ")}
              </span>
              .{mode !== "feasible" && hasFeasible && (
                <> Hãy chuyển sang <em>Lịch khả thi (RCPSP)</em> để xem kết quả sau khi điều phối.</>
              )}
            </div>
          </>
        ) : (
          <>
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <div>
              <strong>Hợp lệ:</strong> Toàn bộ {dailyRows.length} ngày đều thỏa mãn ràng buộc tài nguyên{" "}
              {activeCap.name} ≤ {activeCap.capacity} {activeCap.unit}.
            </div>
          </>
        )}
      </div>

      {/* Chart */}
      <div className="p-4">
        <div className="overflow-x-auto pb-2">
          <div className="min-w-[680px] relative" style={{ height: `${chartHeight + 36}px` }}>
            {/* Threshold line */}
            <div
              style={{
                bottom: `${32 + (activeCap.capacity / maxUsage) * chartHeight}px`,
              }}
              className="absolute inset-x-0 border-t-2 border-dashed border-rose-600 z-10 pointer-events-none flex justify-end"
            >
              <span className="-mt-5 bg-rose-600 text-white text-[10px] font-mono px-1.5 py-0.5 rounded shadow-sm">
                Ngưỡng R = {activeCap.capacity}
              </span>
            </div>

            {/* Bars */}
            <div className="absolute inset-x-0 bottom-8 flex items-end gap-1" style={{ height: `${chartHeight}px` }}>
              {dailyRows.map((row) => {
                const val = row.usage[activeCap.name] ?? 0;
                const overloaded = val > activeCap.capacity;
                const heightPct = (val / maxUsage) * 100;
                const isSelected = selectedDay === row.day;

                return (
                  <button
                    key={row.day}
                    onClick={() => setSelectedDay(row.day === selectedDay ? null : row.day)}
                    className="flex-1 h-full flex flex-col justify-end items-center group focus:outline-none"
                    title={`Ngày ${row.day}: ${val} ${activeCap.unit} (${row.activeTaskIds.join(", ")})`}
                  >
                    <span
                      className={`text-[10px] font-mono mb-0.5 transition ${
                        overloaded
                          ? "text-rose-700 font-bold"
                          : "text-slate-400 opacity-0 group-hover:opacity-100"
                      }`}
                    >
                      {val}
                    </span>
                    <div
                      style={{ height: `${heightPct}%` }}
                      className={`w-full rounded-t transition-all ${
                        overloaded
                          ? "bg-rose-500 hover:bg-rose-600"
                          : isSelected
                          ? "bg-indigo-600"
                          : "bg-indigo-400/80 hover:bg-indigo-500"
                      } ${isSelected ? "ring-2 ring-slate-800 ring-offset-1" : ""}`}
                    />
                  </button>
                );
              })}
            </div>

            {/* X-axis labels */}
            <div className="absolute inset-x-0 bottom-0 h-7 border-t border-slate-200 flex items-center gap-1">
              {dailyRows.map((row) => (
                <div
                  key={row.day}
                  className="flex-1 text-center text-[10px] font-mono text-slate-500"
                >
                  {row.day}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Day breakdown */}
        <div className="mt-3 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
          {inspected ? (
            <div>
              <p className="font-semibold text-slate-800 mb-2">
                Phân bổ ngày {inspected.day} — Tổng {activeCap.name}:{" "}
                <span
                  className={`font-mono ${
                    (inspected.usage[activeCap.name] ?? 0) > activeCap.capacity
                      ? "text-rose-600"
                      : "text-emerald-700"
                  }`}
                >
                  {inspected.usage[activeCap.name] ?? 0} / {activeCap.capacity} {activeCap.unit}
                </span>
              </p>
              <div className="flex flex-wrap gap-2">
                {inspected.activeTaskIds.map((tid) => {
                  const t = taskMap[tid];
                  return (
                    <span
                      key={tid}
                      className="px-2.5 py-1 rounded-md bg-white border border-slate-200 text-slate-700 font-mono"
                    >
                      {tid} ({t?.resources[activeCap.name] ?? 0} {activeCap.unit})
                    </span>
                  );
                })}
              </div>
            </div>
          ) : (
            <p className="text-slate-500">
              Nhấp vào cột của một ngày bất kỳ trên biểu đồ để xem danh sách công việc đang chạy song song và mức tiêu thụ tài nguyên.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
