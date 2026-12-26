import React, { useEffect, useState } from "react";
import {
  MOCK_CRASHING_CURVE,
  MOCK_PERT_BINS,
  MOCK_PERT_SUMMARY,
} from "../data/mockFixtures";
import { CrashingPoint, PertBin } from "../types/project";
import { ApiCrashingResult, ApiPERTResult } from "../api/client";
import { Activity, RefreshCw, TrendingDown } from "lucide-react";

interface AnalyticsPanelsProps {
  apiMode?: boolean;
  loading?: boolean;
  pertResult?: ApiPERTResult | null;
  pertBins?: PertBin[] | null;
  crashingResult?: ApiCrashingResult | null;
  crashingCurve?: CrashingPoint[] | null;
  numericToId?: Record<number, string>;
  onRefreshPert?: (params: {
    nSamples: number;
    distribution: "beta_pert" | "triangular";
    deadline: number;
  }) => void;
  onSolveCrashTarget?: (targetDuration: number) => void;
}

export const AnalyticsPanels: React.FC<AnalyticsPanelsProps> = ({
  apiMode = false,
  loading = false,
  pertResult = null,
  pertBins = null,
  crashingResult = null,
  crashingCurve = null,
  numericToId = {},
  onRefreshPert,
  onSolveCrashTarget,
}) => {
  const bins = apiMode && pertBins && pertBins.length > 0 ? pertBins : MOCK_PERT_BINS;
  const curve =
    apiMode && crashingCurve && crashingCurve.length > 0
      ? crashingCurve
      : MOCK_CRASHING_CURVE;

  const minD = Math.min(...curve.map((p) => p.deadline));
  const maxD = Math.max(...curve.map((p) => p.deadline));
  const maxCost = Math.max(...curve.map((p) => p.totalCost), 10);

  const pertMinBound = Math.floor(bins[0]?.start ?? 23);
  const pertMaxBound = Math.ceil(bins[bins.length - 1]?.end ?? 30);

  const [selectedDeadline, setSelectedDeadline] = useState(curve[0]?.deadline ?? 21);
  const [pertTarget, setPertTarget] = useState(Math.round((pertMinBound + pertMaxBound) / 2));
  const [pertDist, setPertDist] = useState<"beta_pert" | "triangular">("beta_pert");
  const [pertSamples, setPertSamples] = useState(2000);

  useEffect(() => {
    setSelectedDeadline(curve[Math.floor(curve.length / 2)]?.deadline ?? maxD);
  }, [apiMode, minD, maxD]);

  useEffect(() => {
    setPertTarget(Math.round((pertMinBound + pertMaxBound) / 2));
  }, [apiMode, pertMinBound, pertMaxBound]);

  const crashingPoint = curve.reduce(
    (best, cur) =>
      Math.abs(cur.deadline - selectedDeadline) < Math.abs(best.deadline - selectedDeadline)
        ? cur
        : best,
    curve[0]
  );

  const maxCount = Math.max(...bins.map((b) => b.count), 1);
  const svgW = 480;
  const svgH = 200;
  const padL = 44;
  const padR = 16;
  const padT = 16;
  const padB = 30;
  const spanD = Math.max(maxD - minD, 1);

  const toX = (d: number) => padL + ((d - minD) / spanD) * (svgW - padL - padR);
  const toY = (c: number) => svgH - padB - (c / (maxCost * 1.08)) * (svgH - padT - padB);
  const polylinePoints = curve.map((p) => `${toX(p.deadline)},${toY(p.totalCost)}`).join(" ");

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((r) => Math.round(maxCost * r));
  const critMean = apiMode && pertResult ? pertResult.analytical_mean.toFixed(2) : MOCK_PERT_SUMMARY.criticalMean;
  const critStd = apiMode && pertResult ? pertResult.analytical_std.toFixed(2) : MOCK_PERT_SUMMARY.criticalStd;
  const mcMean = apiMode && pertResult ? pertResult.mc_mean.toFixed(2) : MOCK_PERT_SUMMARY.mcMean;
  const mcStd = apiMode && pertResult ? pertResult.mc_std.toFixed(2) : MOCK_PERT_SUMMARY.mcStd;
  const mcRuns = apiMode && pertResult ? pertResult.n_samples : MOCK_PERT_SUMMARY.mcRuns;
  const mcSeed = apiMode && pertResult ? pertResult.seed : MOCK_PERT_SUMMARY.seed;

  const probWithin =
    apiMode && pertResult && pertResult.deadline === pertTarget && pertResult.mc_prob_on_time !== null
      ? pertResult.mc_prob_on_time
      : bins.filter((b) => b.end <= pertTarget).slice(-1)[0]?.cumProb ?? 0;

  const topCritTasks =
    apiMode && pertResult
      ? Object.entries(pertResult.criticality_index)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 5)
      : [];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* F3: PERT & Monte Carlo */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <Activity className="w-4 h-4 text-indigo-600" />
            Phân tích PERT &amp; Monte Carlo (F3 {apiMode && pertResult ? "— API thật" : "— Mock tĩnh"})
          </h3>
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-600">
            N={mcRuns}, seed={mcSeed}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Đường găng duy nhất (lý thuyết)</div>
            <div className="font-mono font-semibold text-slate-900 text-sm">
              μ = {critMean}d · σ = {critStd}d
            </div>
          </div>
          <div className="p-2.5 rounded-lg bg-indigo-50 border border-indigo-200">
            <div className="text-indigo-700">Monte Carlo (T4: E[max] ≥ max E)</div>
            <div className="font-mono font-semibold text-indigo-900 text-sm">
              μ = {mcMean}d · σ = {mcStd}d
            </div>
          </div>
        </div>

        <div className="pt-2">
          <div className="flex items-end gap-1.5 h-40 border-b border-slate-200 pb-1">
            {bins.map((b) => {
              const hPct = (b.count / maxCount) * 100;
              const isWithin = b.end <= pertTarget;
              return (
                <div key={b.label} className="flex-1 h-full flex flex-col justify-end items-center">
                  <span className="text-[10px] font-mono text-slate-500 mb-0.5">{b.count}</span>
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
            {bins.map((b) => (
              <div key={b.label} className="flex-1 text-center text-[9px] font-mono text-slate-500 truncate" title={b.label}>
                {b.label}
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
            min={pertMinBound}
            max={Math.max(pertMinBound + 1, pertMaxBound)}
            value={pertTarget}
            onChange={(e) => setPertTarget(Number(e.target.value))}
            className="w-full accent-indigo-600"
          />
          <p className="text-slate-700">
            Xác suất hoàn thành ≤ {pertTarget} ngày:{" "}
            <strong className="font-mono text-indigo-700">
              {(probWithin * 100).toFixed(1)}%
            </strong>
          </p>

          {apiMode && onRefreshPert && (
            <div className="pt-2 border-t border-slate-200 flex flex-wrap items-center gap-2">
              <select
                value={pertDist}
                onChange={(e) => setPertDist(e.target.value as "beta_pert" | "triangular")}
                className="border border-slate-300 rounded px-2 py-1 bg-white text-[11px]"
              >
                <option value="beta_pert">Beta-PERT</option>
                <option value="triangular">Tam giác</option>
              </select>
              <input
                type="number"
                min={100}
                max={50000}
                step={500}
                value={pertSamples}
                onChange={(e) => setPertSamples(Math.max(100, Number(e.target.value) || 2000))}
                className="w-20 border border-slate-300 rounded px-2 py-1 bg-white text-[11px] font-mono"
              />
              <button
                disabled={loading}
                onClick={() =>
                  onRefreshPert({
                    nSamples: pertSamples,
                    distribution: pertDist,
                    deadline: pertTarget,
                  })
                }
                className="px-2.5 py-1 rounded bg-indigo-600 text-white text-[11px] font-medium inline-flex items-center gap-1 hover:bg-indigo-700 disabled:opacity-50"
              >
                <RefreshCw className="w-3 h-3" /> Chạy lại PERT
              </button>
            </div>
          )}

          {topCritTasks.length > 0 && (
            <div className="pt-1 flex flex-wrap gap-1.5">
              {topCritTasks.map(([rawId, prob]) => (
                <span key={rawId} className="px-2 py-0.5 rounded bg-white border border-indigo-200 font-mono text-[10px] text-indigo-800">
                  {numericToId[Number(rawId)] ?? rawId}: {(prob * 100).toFixed(0)}%
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* F4: Crashing Trade-off Curve */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <TrendingDown className="w-4 h-4 text-rose-600" />
            Rút ngắn tiến độ tối ưu (F4 / T6 {apiMode && crashingResult ? "— API thật" : "— Mock tĩnh"})
          </h3>
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-rose-50 text-rose-700">
            Hàm lồi từng khúc
          </span>
        </div>

        <div className="w-full overflow-x-auto">
          <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-auto max-h-52">
            {yTicks.map((v) => (
              <g key={v}>
                <line x1={padL} y1={toY(v)} x2={svgW - padR} y2={toY(v)} stroke="#e2e8f0" strokeDasharray="3 3" />
                <text x={padL - 6} y={toY(v) + 3} textAnchor="end" fontSize={10} fontFamily="monospace" fill="#64748b">
                  {v}
                </text>
              </g>
            ))}
            {curve.map((p) => (
              <text key={p.deadline} x={toX(p.deadline)} y={svgH - 10} textAnchor="middle" fontSize={10} fontFamily="monospace" fill="#64748b">
                {p.deadline}d
              </text>
            ))}
            <polyline fill="none" stroke="#e11d48" strokeWidth={2.5} points={polylinePoints} />
            {curve.map((p) => {
              const active = p.deadline === crashingPoint.deadline;
              return (
                <circle
                  key={p.deadline}
                  cx={toX(p.deadline)}
                  cy={toY(p.totalCost)}
                  r={active ? 6 : 4}
                  fill={active ? "#be123c" : "#ffffff"}
                  stroke="#e11d48"
                  strokeWidth={2}
                  className="cursor-pointer"
                  onClick={() => setSelectedDeadline(p.deadline)}
                />
              );
            })}
            <text x={padL} y={12} fontSize={10} fill="#64748b">Chi phí rút ngắn</text>
          </svg>
        </div>

        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
          <div className="flex justify-between items-center gap-2 flex-wrap">
            <label className="text-slate-600 font-medium">Hạn mới mong muốn:</label>
            <span className="font-mono font-semibold text-rose-700">
              {crashingPoint.deadline} ngày · Chi phí: {crashingPoint.totalCost}
            </span>
          </div>
          <input
            type="range"
            min={minD}
            max={Math.max(minD + 1, maxD)}
            step={1}
            value={selectedDeadline}
            onChange={(e) => setSelectedDeadline(Number(e.target.value))}
            className="w-full accent-rose-600"
          />
          {crashingPoint.crashedTasks.length === 0 ? (
            <p className="text-slate-500">Không cần rút ngắn công việc nào (giữ nguyên T = {maxD} ngày).</p>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {crashingPoint.crashedTasks.map((ct) => (
                <span key={ct.id} className="px-2 py-0.5 rounded bg-white border border-rose-200 font-mono text-[11px] text-rose-800">
                  {ct.id}: -{ct.reduced}d ({ct.cost})
                </span>
              ))}
            </div>
          )}

          {apiMode && onSolveCrashTarget && (
            <div className="pt-2 border-t border-slate-200 flex flex-wrap items-center justify-between gap-2">
              <button
                disabled={loading}
                onClick={() => onSolveCrashTarget(selectedDeadline)}
                className="px-2.5 py-1 rounded bg-rose-600 text-white text-[11px] font-medium hover:bg-rose-700 disabled:opacity-50"
              >
                Tính mục tiêu T = {selectedDeadline}d qua API
              </button>
              {crashingResult?.target_point && (
                <span className="text-[11px] font-mono text-rose-800">
                  API: T={crashingResult.target_point.duration}, CP={crashingResult.target_point.total_crash_cost}
                </span>
              )}
              {crashingResult && !crashingResult.feasible_target && (
                <span className="text-[11px] text-amber-700">{crashingResult.message}</span>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
