import React, { useState } from "react";
import { ScheduledTask, ScheduleMode } from "../types/project";
import { fmtNum, taskWindow } from "../utils/schedule";
import { Calendar, Eye, EyeOff, Info, ZoomIn, ZoomOut } from "lucide-react";

interface GanttChartProps {
  tasks: ScheduledTask[];
  mode: ScheduleMode;
  onModeChange: (mode: ScheduleMode) => void;
  hasActual: boolean;
  hasFeasible: boolean;
  onSelectTask?: (taskId: string) => void;
  selectedTaskId?: string | null;
}

export const GanttChart: React.FC<GanttChartProps> = ({
  tasks,
  mode,
  onModeChange,
  hasActual,
  hasFeasible,
  onSelectTask,
  selectedTaskId,
}) => {
  const [dayWidth, setDayWidth] = useState(32);
  const [showSlack, setShowSlack] = useState(true);
  const [showProgress, setShowProgress] = useState(true);
  const [onlyCritical, setOnlyCritical] = useState(false);
  const [hoveredTask, setHoveredTask] = useState<ScheduledTask | null>(null);

  // Chỉ lịch thực tế mới đánh dấu "đã xong"; hai lịch kế hoạch giữ nguyên TF/FF
  const isDone = (t: ScheduledTask) => mode === "actual" && t.progress >= 100;

  const visibleTasks = onlyCritical ? tasks.filter((t) => t.isCritical) : tasks;
  const finish = tasks.reduce((m, t) => Math.max(m, taskWindow(t, mode)[1]), 0);
  const totalDays = Number.isFinite(finish) ? Math.max(1, Math.ceil(finish - 1e-9)) : 1; // trục ngày luôn là số nguyên
  const modeTitle =
    mode === "early" ? "Sớm nhất" : mode === "feasible" ? "Khả thi RCPSP" : "Theo tiến độ thực tế";
  const days = Array.from({ length: totalDays + 1 }, (_, i) => i);

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
      {/* Toolbar */}
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Calendar className="w-4 h-4 text-indigo-600" />
          <h2 className="font-semibold text-slate-800 text-sm">
            Sơ đồ Gantt tiến độ ({modeTitle}: T = {fmtNum(finish)} ngày)
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
            <button
              onClick={() => onModeChange("early")}
              className={`px-2.5 py-1 rounded-md font-medium transition ${
                mode === "early"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              Lịch sớm nhất (CPM)
            </button>
            <button
              disabled={!hasFeasible}
              onClick={() => onModeChange("feasible")}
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
                onClick={() => onModeChange("actual")}
                className={`px-2.5 py-1 rounded-md font-medium transition ${
                  mode === "actual" ? "bg-sky-600 text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Theo thực tế (F5)
              </button>
            )}
          </div>

          <button
            onClick={() => setOnlyCritical((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg border font-medium transition ${
              onlyCritical
                ? "border-rose-300 bg-rose-50 text-rose-700"
                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            Chỉ đường găng
          </button>

          {mode !== "feasible" && (
            <button
              onClick={() => setShowSlack((v) => !v)}
              className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 inline-flex items-center gap-1"
            >
              {showSlack ? <Eye className="w-3.5 h-3.5" /> : <EyeOff className="w-3.5 h-3.5" />}
              Dự trữ (Slack)
            </button>
          )}

          <button
            onClick={() => setShowProgress((v) => !v)}
            className={`px-2.5 py-1.5 rounded-lg border font-medium transition ${
              showProgress
                ? "border-sky-300 bg-sky-50 text-sky-700"
                : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            % Hoàn thành (F5)
          </button>

          <div className="inline-flex items-center border border-slate-200 bg-white rounded-lg">
            <button
              onClick={() => setDayWidth((w) => Math.max(20, w - 6))}
              className="p-1.5 text-slate-600 hover:bg-slate-100 rounded-l-lg"
              title="Thu nhỏ"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setDayWidth((w) => Math.min(54, w + 6))}
              className="p-1.5 text-slate-600 hover:bg-slate-100 rounded-r-lg border-l border-slate-200"
              title="Phóng to"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Legend */}
      <div className="px-4 py-2 border-b border-slate-100 bg-white flex flex-wrap items-center gap-4 text-[11px] text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm bg-rose-600 inline-block" /> Công việc găng (slack = 0)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm bg-indigo-500 inline-block" /> Công việc thường (slack &gt; 0)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-sm bg-amber-100 border border-dashed border-amber-500 inline-block" /> Thời gian dự trữ [EF, LF]
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-3 h-1.5 rounded-sm bg-slate-900/40 inline-block" /> Tiến độ thực tế (F5)
        </span>
      </div>

      {/* Body */}
      <div className="overflow-x-auto relative">
        <div className="flex min-w-max">
          {/* Left fixed task table */}
          <div className="w-[330px] shrink-0 border-r border-slate-200 bg-white sticky left-0 z-10">
            <div className="h-9 px-3 border-b border-slate-200 bg-slate-50 flex items-center text-[11px] font-semibold text-slate-600 uppercase tracking-wide">
              <span className="w-12">Mã</span>
              <span className="flex-1">Công việc</span>
              <span className="w-10 text-right">d</span>
              <span className="w-[72px] text-right" title="Total Float / Free Float">TF / FF</span>
            </div>
            {visibleTasks.map((t) => {
              const selected = selectedTaskId === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => onSelectTask?.(t.id)}
                  onMouseEnter={() => setHoveredTask(t)}
                  onMouseLeave={() => setHoveredTask(null)}
                  className={`w-full h-11 px-3 border-b border-slate-100 flex items-center text-left text-xs transition ${
                    selected ? "bg-indigo-50" : "hover:bg-slate-50"
                  }`}
                >
                  <span
                    className={`w-12 font-mono font-semibold ${
                      t.isCritical ? "text-rose-600" : "text-slate-700"
                    }`}
                  >
                    {t.id}
                  </span>
                  <span className="flex-1 truncate pr-2 text-slate-800">{t.name}</span>
                  <span className="w-10 text-right tabular-nums text-slate-600">{t.duration}</span>
                  <span
                    className={`w-[72px] text-right tabular-nums font-medium ${
                      isDone(t) ? "text-slate-400" : t.isCritical ? "text-rose-600" : "text-amber-600"
                    }`}
                  >
                    {isDone(t) ? "đã xong" : `${fmtNum(t.slack)} / ${fmtNum(t.freeFloat)}${t.isCritical ? " ★" : ""}`}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Right timeline grid */}
          <div className="flex-1" style={{ width: `${(totalDays + 1) * dayWidth}px` }}>
            {/* Day ruler */}
            <div className="h-9 border-b border-slate-200 bg-slate-50 flex">
              {days.slice(0, totalDays).map((d) => (
                <div
                  key={d}
                  style={{ width: `${dayWidth}px` }}
                  className="shrink-0 border-r border-slate-200/80 flex items-center justify-center text-[10px] font-mono text-slate-500"
                >
                  {d + 1}
                </div>
              ))}
            </div>

            {/* Rows */}
            <div className="relative">
              {visibleTasks.map((t) => {
                const [start, end] = taskWindow(t, mode);
                const shifted = mode === "feasible" && start !== t.es;
                const barLeft = start * dayWidth;
                const barWidth = (end - start) * dayWidth;
                const slackLeft = t.ef * dayWidth;
                const slackWidth = t.slack * dayWidth;

                return (
                  <div
                    key={t.id}
                    className={`h-11 border-b border-slate-100 relative flex items-center ${
                      selectedTaskId === t.id ? "bg-indigo-50/40" : ""
                    }`}
                    onMouseEnter={() => setHoveredTask(t)}
                    onMouseLeave={() => setHoveredTask(null)}
                  >
                    {/* Grid lines */}
                    <div className="absolute inset-0 flex pointer-events-none">
                      {days.slice(0, totalDays).map((d) => (
                        <div
                          key={d}
                          style={{ width: `${dayWidth}px` }}
                          className="shrink-0 border-r border-slate-100 h-full"
                        />
                      ))}
                    </div>

                    {/* Slack ghost bar */}
                    {mode !== "feasible" && showSlack && t.slack > 0 && (
                      <div
                        style={{ left: `${slackLeft}px`, width: `${slackWidth}px` }}
                        className="absolute h-6 bg-amber-100/80 border border-dashed border-amber-500 rounded-r-md pointer-events-none flex items-center justify-center text-[10px] font-mono text-amber-700"
                      >
                        {slackWidth >= 34 ? `+${fmtNum(t.slack)}` : ""}
                      </div>
                    )}

                    {/* Original ES ghost marker in feasible mode if shifted */}
                    {shifted && (
                      <div
                        style={{ left: `${t.es * dayWidth}px`, width: `${t.duration * dayWidth}px` }}
                        className="absolute h-7 border border-dashed border-slate-400 bg-slate-200/40 rounded-md pointer-events-none"
                        title={`Vị trí gốc (ES): ${t.es} → ${t.ef}`}
                      />
                    )}

                    {/* Main task bar */}
                    <button
                      onClick={() => onSelectTask?.(t.id)}
                      style={{ left: `${barLeft}px`, width: `${Math.max(barWidth, 16)}px` }}
                      className={`absolute h-7 rounded-md shadow-sm transition-transform hover:scale-[1.02] overflow-hidden flex items-center px-2 text-[11px] font-medium text-white ${
                        isDone(t)
                          ? "bg-slate-500 hover:bg-slate-600"
                          : mode !== "feasible"
                          ? t.isCritical
                            ? "bg-rose-600 hover:bg-rose-700"
                            : "bg-indigo-500 hover:bg-indigo-600"
                          : shifted
                          ? "bg-emerald-600 hover:bg-emerald-700"
                          : t.isCritical
                          ? "bg-rose-600/90 hover:bg-rose-700"
                          : "bg-indigo-500/90 hover:bg-indigo-600"
                      }`}
                    >
                      {showProgress && t.progress > 0 && (
                        <span
                          style={{ width: `${t.progress}%` }}
                          className="absolute inset-y-0 left-0 bg-slate-900/30 pointer-events-none"
                        />
                      )}
                      <span className="relative z-10 truncate tabular-nums">
                        {t.id} [{fmtNum(start)}–{fmtNum(end)}]
                      </span>
                    </button>
                  </div>
                );
              })}

              {/* Finish milestone marker */}
              <div
                style={{ left: `${finish * dayWidth}px` }}
                className="absolute inset-y-0 w-0.5 bg-rose-500/70 pointer-events-none"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Footer status / hovered inspector */}
      <div className="px-4 py-2.5 border-t border-slate-200 bg-slate-50 text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2">
        {hoveredTask ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[11px]">
            <span className="font-sans font-semibold text-slate-800">
              {hoveredTask.id}: {hoveredTask.name}
            </span>
            <span>ES={fmtNum(hoveredTask.es)}</span>
            <span>EF={fmtNum(hoveredTask.ef)}</span>
            <span>LS={fmtNum(hoveredTask.ls)}</span>
            <span>LF={fmtNum(hoveredTask.lf)}</span>
            <span className={hoveredTask.isCritical ? "text-rose-600 font-semibold" : "text-amber-700"}>
              TF={fmtNum(hoveredTask.slack)} FF={fmtNum(hoveredTask.freeFloat)}
            </span>
            <span>Tiến độ={hoveredTask.progress}%</span>
          </div>
        ) : (
          <div className="inline-flex items-center gap-1.5 text-slate-500">
            <Info className="w-3.5 h-3.5" />
            Di chuột hoặc nhấp vào từng công việc để xem ES, EF, LS, LF, dự trữ và tài nguyên.
          </div>
        )}
        <span className="text-[11px] text-slate-500">
          Nguồn: FastAPI
        </span>
      </div>
    </div>
  );
};
