import React, { useState } from "react";
import {
  MOCK_CRASHING_CURVE,
  MOCK_PERT_BINS,
  MOCK_PERT_SUMMARY,
} from "../data/mockFixtures";
import { Activity, TrendingDown } from "lucide-react";

export const AnalyticsPanels: React.FC = () => {
  const [selectedDeadline, setSelectedDeadline] = useState(21);
  const [pertTarget, setPertTarget] = useState(26);

  const crashingPoint =
    MOCK_CRASHING_CURVE.find((p) => p.deadline === selectedDeadline) ?? MOCK_CRASHING_CURVE[0];

  const maxCount = Math.max(...MOCK_PERT_BINS.map((b) => b.count));
  // SVG polyline for convex crashing curve
  const svgW = 480;
  const svgH = 200;
  const padL = 44;
  const padR = 16;
  const padT = 16;
  const padB = 30;
  const minD = 17;
  const maxD = 25;
  const maxCost = 220;

  const toX = (d: number) => padL + ((d - minD) / (maxD - minD)) * (svgW - padL - padR);
  const toY = (c: number) => svgH - padB - (c / maxCost) * (svgH - padT - padB);
  const polylinePoints = MOCK_CRASHING_CURVE.map((p) => `${toX(p.deadline)},${toY(p.totalCost)}`).join(" ");

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* F3: PERT Mock Histogram */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <Activity className="w-4 h-4 text-indigo-600" />
            Phân tích PERT & Monte Carlo (F3 — Mock tĩnh)
          </h3>
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-600">
            N={MOCK_PERT_SUMMARY.mcRuns}, seed={MOCK_PERT_SUMMARY.seed}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Đường găng duy nhất (lý thuyết)</div>
            <div className="font-mono font-semibold text-slate-900 text-sm">
              μ = {MOCK_PERT_SUMMARY.criticalMean}d · σ = {MOCK_PERT_SUMMARY.criticalStd}d
            </div>
          </div>
          <div className="p-2.5 rounded-lg bg-indigo-50 border border-indigo-200">
            <div className="text-indigo-700">Monte Carlo (minh họa T4: E[max] ≥ max E)</div>
            <div className="font-mono font-semibold text-indigo-900 text-sm">
              μ = {MOCK_PERT_SUMMARY.mcMean}d · σ = {MOCK_PERT_SUMMARY.mcStd}d
            </div>
          </div>
        </div>

        <div className="pt-2">
          <div className="flex items-end gap-2 h-40 border-b border-slate-200 pb-1">
            {MOCK_PERT_BINS.map((b) => {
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
          <div className="flex gap-2 mt-1">
            {MOCK_PERT_BINS.map((b) => (
              <div key={b.label} className="flex-1 text-center text-[10px] font-mono text-slate-500">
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
            min={23}
            max={30}
            value={pertTarget}
            onChange={(e) => setPertTarget(Number(e.target.value))}
            className="w-full accent-indigo-600"
          />
          <p className="text-slate-700">
            Xác suất tích lũy mẫu hoàn thành trước {pertTarget} ngày:{" "}
            <strong className="font-mono text-indigo-700">
              {((MOCK_PERT_BINS.filter((b) => b.end <= pertTarget).slice(-1)[0]?.cumProb ?? 0) * 100).toFixed(1)}
              %
            </strong>
          </p>
        </div>
      </div>

      {/* F4: Crashing Trade-off Curve */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <TrendingDown className="w-4 h-4 text-rose-600" />
            Rút ngắn tiến độ tối ưu (F4 / T6 — Mock tĩnh)
          </h3>
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-rose-50 text-rose-700">
            Hàm lồi từng khúc
          </span>
        </div>

        <div className="w-full overflow-x-auto">
          <svg viewBox={`0 0 ${svgW} ${svgH}`} className="w-full h-auto max-h-52">
            {/* Y grid */}
            {[0, 50, 100, 150, 200].map((v) => (
              <g key={v}>
                <line x1={padL} y1={toY(v)} x2={svgW - padR} y2={toY(v)} stroke="#e2e8f0" strokeDasharray="3 3" />
                <text x={padL - 6} y={toY(v) + 3} textAnchor="end" fontSize={10} fontFamily="monospace" fill="#64748b">
                  {v}
                </text>
              </g>
            ))}
            {/* X ticks */}
            {MOCK_CRASHING_CURVE.map((p) => (
              <text key={p.deadline} x={toX(p.deadline)} y={svgH - 10} textAnchor="middle" fontSize={10} fontFamily="monospace" fill="#64748b">
                {p.deadline}d
              </text>
            ))}
            {/* Polyline */}
            <polyline fill="none" stroke="#e11d48" strokeWidth={2.5} points={polylinePoints} />
            {/* Points */}
            {MOCK_CRASHING_CURVE.map((p) => {
              const active = p.deadline === selectedDeadline;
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
            <text x={padL} y={12} fontSize={10} fill="#64748b">Chi phí (triệu VNĐ)</text>
          </svg>
        </div>

        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3 text-xs space-y-2">
          <div className="flex justify-between items-center">
            <label className="text-slate-600 font-medium">Hạn mới mong muốn:</label>
            <span className="font-mono font-semibold text-rose-700">
              {selectedDeadline} ngày · Chi phí: {crashingPoint.totalCost} triệu VNĐ
            </span>
          </div>
          <input
            type="range"
            min={17}
            max={25}
            value={selectedDeadline}
            onChange={(e) => setSelectedDeadline(Number(e.target.value))}
            className="w-full accent-rose-600"
          />
          {crashingPoint.crashedTasks.length === 0 ? (
            <p className="text-slate-500">Không cần rút ngắn công việc nào (giữ nguyên T = 25 ngày).</p>
          ) : (
            <div className="flex flex-wrap gap-1.5">
              {crashingPoint.crashedTasks.map((ct) => (
                <span key={ct.id} className="px-2 py-0.5 rounded bg-white border border-rose-200 font-mono text-[11px] text-rose-800">
                  {ct.id}: -{ct.reduced}d ({ct.cost}tr)
                </span>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
