import React from "react";
import { AlertTriangle, ClipboardCheck, Loader2 } from "lucide-react";
import { ApiCpmResponse, ProgressPlan, remainingOf } from "../api/client";
import { ScheduledTask, TaskInput } from "../types/project";
import { fmtNum } from "../utils/schedule";

interface ProgressPanelProps {
  tasks: TaskInput[];
  scheduled: ScheduledTask[];
  /** Lịch tính lại theo thực tế; null khi chưa nhập tiến độ hoặc dữ liệu chưa hợp lệ. */
  actual: ScheduledTask[] | null;
  result: ApiCpmResponse | null;
  criticalPaths: string[][];
  plan: ProgressPlan | null;
  statusDate: number | null;
  loading: boolean;
  error: string | null;
  onStatusDateChange: (value: number | null) => void;
  onTasksChange: (tasks: TaskInput[]) => void;
}

const inputCls = "w-16 text-right border border-slate-300 rounded px-1.5 py-0.5 font-mono disabled:bg-slate-100 disabled:text-slate-400";

export const ProgressPanel: React.FC<ProgressPanelProps> = ({
  tasks,
  scheduled,
  actual,
  result,
  criticalPaths,
  plan,
  statusDate,
  loading,
  error,
  onStatusDateChange,
  onTasksChange,
}) => {
  const patch = (id: string, change: Partial<TaskInput>) =>
    onTasksChange(tasks.map((t) => (t.id === id ? { ...t, ...change } : t)));

  const baseById = Object.fromEntries(scheduled.map((t) => [t.id, t]));
  const actualById = Object.fromEntries((actual ?? []).map((t) => [t.id, t]));
  const delta = result?.delta_duration ?? 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold text-slate-800 text-sm flex items-center gap-2">
          <ClipboardCheck className="w-4 h-4 text-indigo-600" />
          Cập nhật tiến độ thực tế (F5)
          {loading && <Loader2 className="w-3.5 h-3.5 animate-spin text-indigo-600" />}
        </h2>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <label className="flex items-center gap-2 text-slate-600">
            Ngày cập nhật
            <input
              type="number"
              min={0}
              step="any"
              className={inputCls}
              placeholder={plan ? fmtNum(plan.statusDate) : "0"}
              value={statusDate ?? ""}
              onChange={(e) => {
                const v = Number(e.target.value);
                onStatusDateChange(e.target.value === "" || !Number.isFinite(v) || v < 0 ? null : v);
              }}
            />
          </label>
          <span className="text-slate-500">
            {statusDate === null ? "để trống = tự suy ra từ tiến độ" : "do bạn chọn"}
          </span>
          <button
            onClick={() => {
              onStatusDateChange(null);
              onTasksChange(
                tasks.map((t) => ({
                  ...t,
                  progress: 0,
                  actualStart: undefined,
                  actualDuration: undefined,
                  remaining: undefined,
                }))
              );
            }}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          >
            Xóa tiến độ
          </button>
        </div>
      </div>

      {(error || (plan && plan.errors.length > 0)) && (
        <div className="px-4 py-2.5 bg-rose-50 border-b border-rose-200 text-xs text-rose-800 space-y-0.5">
          {[...(plan?.errors ?? []), ...(error ? [error] : [])].map((m) => (
            <p key={m}>{m}</p>
          ))}
        </div>
      )}
      {plan && plan.warnings.length > 0 && (
        <div className="px-4 py-2.5 bg-amber-50 border-b border-amber-200 text-xs text-amber-900 space-y-0.5">
          {plan.warnings.map((m) => (
            <p key={m} className="flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 shrink-0" /> {m}
            </p>
          ))}
        </div>
      )}

      <div className="px-4 py-3 border-b border-slate-200 text-xs text-slate-700">
        {result ? (
          <div className="space-y-1">
            <p>
              Kế hoạch <strong className="font-mono">{fmtNum(result.baseline_duration ?? 0)} ngày</strong>, dự báo
              mới <strong className="font-mono">{fmtNum(result.project_duration)} ngày</strong>{" "}
              <strong className={delta > 0 ? "text-rose-600" : "text-emerald-700"}>
                ({delta > 0 ? `chậm ${fmtNum(delta)}` : delta < 0 ? `sớm ${fmtNum(-delta)}` : "đúng hạn, lệch 0"} ngày)
              </strong>
            </p>
            <p>
              Đường găng phần việc còn lại:{" "}
              <span className="font-mono text-rose-700">
                {criticalPaths.length > 0 ? criticalPaths.map((p) => p.join(" → ")).join("  |  ") : "không còn"}
              </span>
            </p>
          </div>
        ) : (
          <p className="text-slate-500">
            Nhập % hoàn thành cho ít nhất một công việc để tính lại lịch và đường găng.
          </p>
        )}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-3 py-2">Công việc</th>
              <th className="px-3 py-2 text-right">Kế hoạch ES–EF</th>
              <th className="px-3 py-2 text-right">% xong</th>
              <th className="px-3 py-2 text-right">Bắt đầu thực tế</th>
              <th className="px-3 py-2 text-right">Thời lượng thực tế</th>
              <th className="px-3 py-2 text-right">Còn lại (ngày)</th>
              <th className="px-3 py-2 text-right">Lịch mới</th>
              <th className="px-3 py-2 text-right">TF mới</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tasks.map((t) => {
              const base = baseById[t.id];
              const now = actualById[t.id];
              const started = t.progress > 0;
              const done = t.progress >= 100;
              const num = (raw: string) => {
                const v = Number(raw);
                return raw === "" || !Number.isFinite(v) || v < 0 ? undefined : v;
              };
              return (
                <tr key={t.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2 text-slate-700">
                    <span className={`font-mono font-semibold mr-2 ${now?.isCritical ? "text-rose-600" : "text-slate-800"}`}>
                      {t.id}
                    </span>
                    {t.name}
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-500">
                    {base ? `${fmtNum(base.es)}–${fmtNum(base.ef)}` : "—"}
                  </td>
                  <td className="px-3 py-2 text-right">
                    <input
                      type="number"
                      min={0}
                      max={100}
                      aria-label={`% hoàn thành ${t.id}`}
                      className={inputCls}
                      value={t.progress}
                      onChange={(e) =>
                        patch(t.id, {
                          progress: Math.min(100, num(e.target.value) ?? 0),
                          remaining: undefined,
                        })
                      }
                    />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <input
                      type="number"
                      min={0}
                      step="any"
                      aria-label={`Bắt đầu thực tế ${t.id}`}
                      disabled={!started}
                      className={inputCls}
                      placeholder={started && base ? fmtNum(base.es) : ""}
                      value={started ? t.actualStart ?? "" : ""}
                      onChange={(e) => patch(t.id, { actualStart: num(e.target.value) })}
                    />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <input
                      type="number"
                      min={0}
                      step="any"
                      aria-label={`Thời lượng thực tế ${t.id}`}
                      disabled={!done}
                      className={inputCls}
                      placeholder={done ? fmtNum(t.duration) : ""}
                      value={done ? t.actualDuration ?? "" : ""}
                      onChange={(e) => patch(t.id, { actualDuration: num(e.target.value) })}
                    />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <input
                      type="number"
                      min={0}
                      step="any"
                      aria-label={`Thời gian còn lại ${t.id}`}
                      disabled={!started || done}
                      className={inputCls}
                      placeholder={started && !done ? fmtNum(remainingOf({ ...t, remaining: undefined })) : ""}
                      value={started && !done ? t.remaining ?? "" : ""}
                      onChange={(e) => patch(t.id, { remaining: num(e.target.value) })}
                    />
                  </td>
                  <td className="px-3 py-2 text-right font-mono">
                    {now ? `${fmtNum(now.es)}–${fmtNum(now.ef)}` : "—"}
                  </td>
                  <td className={`px-3 py-2 text-right font-mono ${now?.isCritical ? "text-rose-600 font-semibold" : "text-slate-600"}`}>
                    {!now ? "—" : done ? "đã xong" : `${fmtNum(now.slack)}${now.isCritical ? " ★" : ""}`}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="px-4 py-2.5 border-t border-slate-200 bg-slate-50 text-[11px] text-slate-500">
        Ô để trống dùng giá trị mờ: bắt đầu theo ES kế hoạch, còn lại = thời lượng × (100% − % xong). Việc đang làm
        được tính tiếp từ ngày cập nhật.
      </p>
    </div>
  );
};
