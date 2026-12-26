import React, { useEffect, useMemo, useState } from "react";
import { Activity, TrendingDown } from "lucide-react";
import { ApiCrashingPoint, PertResultView } from "../api/client";
import { TaskInput } from "../types/project";

export interface AnalyticsPanelsProps {
  pert: PertResultView | null;
  crashingPoints: ApiCrashingPoint[];
  normalDuration: number | null;
  minDuration: number | null;
  crashingMessage?: string;
  tasks: TaskInput[];
  loading?: boolean;
  error?: string | null;
}

const fmt = (val: number, digits = 1): string =>
  Number.isInteger(val) ? String(val) : val.toFixed(digits);

export const AnalyticsPanels: React.FC<AnalyticsPanelsProps> = ({
  pert,
  crashingPoints,
  normalDuration,
  minDuration,
  crashingMessage,
  tasks,
  loading = false,
  error = null,
}) => {
  const sortedPoints = useMemo(
    () => [...crashingPoints].sort((a, b) => a.duration - b.duration),
    [crashingPoints]
  );

  const minD = minDuration !== null ? Math.ceil(minDuration) : 0;
  const maxD = normalDuration !== null ? Math.floor(normalDuration) : 0;

  const pertSliderMin = pert ? Math.floor(pert.mcMin) : 0;
  const pertSliderMax = pert ? Math.max(Math.ceil(pert.mcMax), pertSliderMin + 1) : 1;

  const [selectedDeadline, setSelectedDeadline] = useState<number>(maxD);
  const [pertTarget, setPertTarget] = useState<number>(pertSliderMin);

  useEffect(() => {
    if (normalDuration !== null && minDuration !== null) {
      setSelectedDeadline((prev) =>
        prev < minD || prev > maxD ? Math.round((minD + maxD) / 2) : prev
      );
    }
  }, [minD, maxD, normalDuration, minDuration]);

  useEffect(() => {
    if (pert) {
      const p80 = pert.percentiles?.P80 ?? pert.mcMean;
      setPertTarget((prev) =>
        prev < pertSliderMin || prev > pertSliderMax
          ? Math.max(pertSliderMin, Math.min(pertSliderMax, Math.round(p80)))
          : prev
      );
    }
  }, [pert, pertSliderMin, pertSliderMax]);

  // Nội suy tuyến tính trên hàm lồi từng khúc từ Fulkerson
  const interpolated = useMemo(() => {
    if (sortedPoints.length === 0) {
      return { totalCost: 0, crashedTasks: [] as Array<{ id: string; name: string; reduced: number; cost: number }> };
    }
    const clampedD = Math.max(
      sortedPoints[0].duration,
      Math.min(sortedPoints[sortedPoints.length - 1].duration, selectedDeadline)
    );

    let lo = sortedPoints[0];
    let hi = sortedPoints[sortedPoints.length - 1];
    for (let i = 0; i < sortedPoints.length - 1; i++) {
      if (clampedD >= sortedPoints[i].duration && clampedD <= sortedPoints[i + 1].duration) {
        lo = sortedPoints[i];
        hi = sortedPoints[i + 1];
        break;
      }
    }

    const span = hi.duration - lo.duration;
    const ratio = span > 1e-9 ? (hi.duration - clampedD) / span : 0;
    const totalCost = hi.total_crash_cost + ratio * (lo.total_crash_cost - hi.total_crash_cost);

    const keySet = new Set([
      ...Object.keys(lo.crashed_amounts ?? {}),
      ...Object.keys(hi.crashed_amounts ?? {}),
    ]);
    const crashedTasks: Array<{ id: string; name: string; reduced: number; cost: number }> = [];
    for (const k of keySet) {
      const loAmt = lo.crashed_amounts?.[k] ?? 0;
      const hiAmt = hi.crashed_amounts?.[k] ?? 0;
      const reduced = hiAmt + ratio * (loAmt - hiAmt);
      if (reduced > 1e-4) {
        const tid = `T${k}`;
        const found = tasks.find((t) => t.id === tid);
        crashedTasks.push({
          id: tid,
          name: found?.name ?? tid,
          reduced,
          cost: reduced * (found?.crashCost ?? 0),
        });
      }
    }
    crashedTasks.sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }));

    return { totalCost, crashedTasks };
  }, [sortedPoints, selectedDeadline, tasks]);

  if (loading && !pert && sortedPoints.length === 0) {
    return (
      <div className="bg-white border border-slate-200 rounded-xl p-6 text-sm text-slate-500">
        Đang tính toán PERT Monte Carlo &amp; đường cong rút ngắn Fulkerson từ FastAPI...
      </div>
    );
  }

  if (error && !pert && sortedPoints.length === 0) {
    return (
      <div className="bg-rose-50 border border-rose-200 rounded-xl p-5 text-sm text-rose-700">
        Không thể tải dữ liệu phân tích F3/F4: {error}
      </div>
    );
  }

  // Tham số SVG cho biểu đồ Crashing
  const svgW = 480;
  const svgH = 200;
  const padL = 46;
  const padR = 16;
  const padT = 18;
  const padB = 30;
  const chartMinD = sortedPoints.length > 0 ? sortedPoints[0].duration : 0;
  const chartMaxD = sortedPoints.length > 0 ? sortedPoints[sortedPoints.length - 1].duration : 1;
  const rawMaxCost = Math.max(0, ...sortedPoints.map((p) => p.total_crash_cost));
  const maxCost = rawMaxCost > 0 ? Math.ceil(rawMaxCost / 50) * 50 : 50;

  const toX = (d: number) =>
    chartMaxD === chartMinD
      ? (padL + svgW - padR) / 2
      : padL + ((d - chartMinD) / (chartMaxD - chartMinD)) * (svgW - padL - padR);
  const toY = (c: number) => svgH - padB - (c / maxCost) * (svgH - padT - padB);
  const polylinePoints = sortedPoints.map((p) => `${toX(p.duration)},${toY(p.total_crash_cost)}`).join(" ");
  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((r) => Math.round(maxCost * r));

  // Biểu đồ PERT
  const maxCount = pert ? Math.max(1, ...pert.bins.map((b) => b.count)) : 1;
  const cumProbAtTarget = pert
    ? (pert.bins.filter((b) => b.end <= pertTarget).slice(-1)[0]?.cumProb ??
        (pertTarget >= pert.mcMax ? 1 : 0)) * 100
    : 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* F3: PERT & Monte Carlo (Live API) */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <Activity className="w-4 h-4 text-indigo-600" />
            Phân tích PERT &amp; Monte Carlo (F3 — API thật)
          </h3>
          {pert && (
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
              N={pert.nSamples}, seed={pert.seed}
            </span>
          )}
        </div>

        {pert ? (
          <>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                <div className="text-slate-500">Đường găng giải tích (lý thuyết)</div>
                <div className="font-mono font-semibold text-slate-900 text-sm">
                  μ = {pert.analyticalMean.toFixed(2)}d · σ = {pert.analyticalStd.toFixed(2)}d
                </div>
              </div>
              <div className="p-2.5 rounded-lg bg-indigo-50 border border-indigo-200">
                <div className="text-indigo-700">Monte Carlo (T4: E[max] ≥ max E)</div>
                <div className="font-mono font-semibold text-indigo-900 text-sm">
                  μ = {pert.mcMean.toFixed(2)}d · σ = {pert.mcStd.toFixed(2)}d
                </div>
              </div>
            </div>

            <div className="flex flex-wrap gap-1.5 text-[11px] font-mono">
              {["P50", "P80", "P90", "P95"].map((key) =>
                pert.percentiles?.[key] !== undefined ? (
                  <span
                    key={key}
                    className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-200"
                  >
                    {key}: {pert.percentiles[key].toFixed(1)}d
                  </span>
                ) : null
              )}
            </div>

            <div className="pt-1">
              <div className="flex items-end gap-1.5 h-40 border-b border-slate-200 pb-1">
                {pert.bins.map((b) => {
                  const hPct = (b.count / maxCount) * 100;
                  const isWithin = b.end <= pertTarget;
                  return (
                    <div
                      key={b.label}
                      className="flex-1 h-full flex flex-col justify-end items-center"
                      title={`${b.start.toFixed(1)}–${b.end.toFixed(1)} ngày: ${b.count} mẫu (${(b.cumProb * 100).toFixed(1)}% tích lũy)`}
                    >
                      <span className="text-[9px] font-mono text-slate-500 mb-0.5">{b.count}</span>
                      <div
                        style={{ height: `${hPct}%` }}
                        className={`w-full rounded-t transition-colors ${
                          isWithin ? "bg-indigo-500" : "bg-slate-300"
                        }`}
                      />
                    </div>
                  );
                })}
              </div>
              <div className="flex gap-1.5 mt-1">
                {pert.bins.map((b, idx) => (
                  <div
                    key={b.label}
                    className="flex-1 text-center text-[9px] font-mono text-slate-500 truncate"
                  >
                    {idx % 2 === 0 || idx === pert.bins.length - 1 ? Math.round(b.start) : ""}
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
              <div className="flex justify-between items-center">
                <label className="text-slate-600 font-medium">Chọn hạn hoàn thành mục tiêu:</label>
                <span className="font-mono font-semibold text-indigo-700">{pertTarget} ngày</span>
              </div>
              <input
                type="range"
                min={pertSliderMin}
                max={pertSliderMax}
                value={pertTarget}
                onChange={(e) => setPertTarget(Number(e.target.value))}
                className="w-full accent-indigo-600"
              />
              <p className="text-slate-700">
                Xác suất tích lũy hoàn thành trước {pertTarget} ngày:{" "}
                <strong className="font-mono text-indigo-700">
                  {cumProbAtTarget.toFixed(1)}%
                </strong>
              </p>
            </div>
          </>
        ) : (
          <p className="text-xs text-slate-500">Chưa có dữ liệu PERT (kiểm tra chu trình / lỗi đầu vào).</p>
        )}
      </div>

      {/* F4: Crashing Trade-off Curve (Live API) */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <TrendingDown className="w-4 h-4 text-rose-600" />
            Rút ngắn tiến độ tối ưu (F4 / T6 — API thật)
          </h3>
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">
            {sortedPoints.length} điểm gãy
          </span>
        </div>

        {sortedPoints.length > 0 ? (
          <>
            <div className="w-full overflow-x-auto">
              <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-auto max-h-52">
                {yTicks.map((v) => (
                  <g key={v}>
                    <line
                      x1={padL}
                      y1={toY(v)}
                      x2={svgW - padR}
                      y2={toY(v)}
                      stroke="#e2e8f0"
                      strokeDasharray="3 3"
                    />
                    <text
                      x={padL - 6}
                      y={toY(v) + 3}
                      textAnchor="end"
                      fontSize={10}
                      fontFamily="monospace"
                      fill="#64748b"
                    >
                      {v}
                    </text>
                  </g>
                ))}
                {sortedPoints.map((p) => (
                  <text
                    key={`t-${p.duration}`}
                    x={toX(p.duration)}
                    y={svgH - 10}
                    textAnchor="middle"
                    fontSize={9}
                    fontFamily="monospace"
                    fill="#64748b"
                  >
                    {fmt(p.duration)}d
                  </text>
                ))}
                <polyline fill="none" stroke="#e11d48" strokeWidth={2.5} points={polylinePoints} />
                {sortedPoints.map((p) => {
                  const active = Math.abs(p.duration - selectedDeadline) < 0.01;
                  return (
                    <circle
                      key={`c-${p.duration}`}
                      cx={toX(p.duration)}
                      cy={toY(p.total_crash_cost)}
                      r={active ? 6 : 4}
                      fill={active ? "#be123c" : "#ffffff"}
                      stroke="#e11d48"
                      strokeWidth={2}
                      className="cursor-pointer"
                      onClick={() => setSelectedDeadline(Math.round(p.duration))}
                    />
                  );
                })}
                {/* Điểm đang chọn trên đường nội suy */}
                <circle
                  cx={toX(selectedDeadline)}
                  cy={toY(interpolated.totalCost)}
                  r={5}
                  fill="#0f172a"
                  stroke="#ffffff"
                  strokeWidth={1.5}
                />
                <text x={padL} y={12} fontSize={10} fill="#64748b">
                  Chi phí (triệu VNĐ)
                </text>
              </svg>
            </div>

            <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
              <div className="flex justify-between items-center gap-2">
                <label className="text-slate-600 font-medium">Hạn mới mong muốn:</label>
                <span className="font-mono font-semibold text-rose-700">
                  {selectedDeadline} ngày · Chi phí: {fmt(interpolated.totalCost)} triệu VNĐ
                </span>
              </div>
              {maxD > minD && (
                <input
                  type="range"
                  min={minD}
                  max={maxD}
                  value={selectedDeadline}
                  onChange={(e) => setSelectedDeadline(Number(e.target.value))}
                  className="w-full accent-rose-600"
                />
              )}
              {interpolated.crashedTasks.length === 0 ? (
                <p className="text-slate-500">
                  Không cần rút ngắn công việc nào (giữ nguyên T = {fmt(chartMaxD)} ngày).
                </p>
              ) : (
                <div className="flex flex-wrap gap-1.5">
                  {interpolated.crashedTasks.map((ct) => (
                    <span
                      key={ct.id}
                      title={ct.name}
                      className="px-2 py-0.5 rounded bg-white border border-rose-200 font-mono text-[11px] text-rose-800"
                    >
                      {ct.id}: -{fmt(ct.reduced)}d ({fmt(ct.cost)}tr)
                    </span>
                  ))}
                </div>
              )}
              {crashingMessage && (
                <p className="text-[11px] text-slate-500 pt-1 border-t border-slate-200">
                  {crashingMessage}
                </p>
              )}
            </div>
          </>
        ) : (
          <p className="text-xs text-slate-500">Chưa có dữ liệu rút ngắn tiến độ.</p>
        )}
      </div>
    </div>
  );
};