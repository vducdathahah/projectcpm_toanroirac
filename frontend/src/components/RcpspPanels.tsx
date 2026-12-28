import React, { useRef, useState } from "react";
import { FileUp, Loader2, Settings2, Shuffle } from "lucide-react";
import {
  ApiPsplibResponse,
  ApiRcpspResponse,
  ApiSrcpspResponse,
  PriorityRule,
  RcpspMethod,
  RcpspOptions,
  SrcpspOptions,
  postPsplib,
} from "../api/client";
import { SAMPLE_SM } from "../data/samplePsplib";
import { fmtNum } from "../utils/schedule";

const RULES: Array<[PriorityRule, string]> = [
  ["LFT", "LFT — kết thúc muộn nhất nhỏ trước"],
  ["LST", "LST — bắt đầu muộn nhất nhỏ trước"],
  ["EFT", "EFT — kết thúc sớm nhất nhỏ trước"],
  ["EST", "EST — bắt đầu sớm nhất nhỏ trước"],
  ["MTS", "MTS — nhiều việc theo sau nhất"],
  ["GRPW", "GRPW — trọng số vị trí lớn nhất"],
];

const selectCls = "border border-slate-300 rounded-lg px-2 py-1.5 bg-white disabled:bg-slate-100 disabled:text-slate-400";

const OptionsForm: React.FC<{ options: RcpspOptions; onChange: (o: RcpspOptions) => void }> = ({
  options,
  onChange,
}) => (
  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
    <label className="flex items-center gap-1.5">
      Phương pháp
      <select
        className={selectCls}
        value={options.method}
        onChange={(e) => onChange({ ...options, method: e.target.value as RcpspMethod })}
      >
        <option value="best">Tốt nhất (thử cả SSGS, PSGS với 6 luật)</option>
        <option value="serial">SSGS (nối tiếp)</option>
        <option value="parallel">PSGS (song song)</option>
      </select>
    </label>
    <label className="flex items-center gap-1.5">
      Luật ưu tiên
      <select
        className={selectCls}
        disabled={options.method === "best"}
        value={options.priorityRule}
        onChange={(e) => onChange({ ...options, priorityRule: e.target.value as PriorityRule })}
      >
        {RULES.map(([value, label]) => (
          <option key={value} value={value}>{label}</option>
        ))}
      </select>
    </label>
    <label className="flex items-center gap-1.5">
      <input
        type="checkbox"
        checked={options.useFbi}
        onChange={(e) => onChange({ ...options, useFbi: e.target.checked })}
      />
      Cải tiến tiến–lùi (FBI)
    </label>
  </div>
);

const Metrics: React.FC<{ res: ApiRcpspResponse }> = ({ res }) => {
  const items: Array<[string, string, string?]> = [
    ["Makespan", `${res.makespan}`],
    ["Cận dưới", `${res.best_lower_bound}`, `CPM ${res.cpm_lower_bound}, tài nguyên ${res.resource_lower_bound}`],
    ["Gap so với cận dưới", `${res.gap_to_lb_pct.toFixed(2)}%`, res.gap_to_lb_pct === 0 ? "tối ưu" : undefined],
    ["Thời gian chạy", `${res.runtime_ms.toFixed(2)} ms`],
    [
      "Lời giải từ",
      `${res.method === "serial" ? "SSGS" : "PSGS"} + ${res.priority_rule}`,
      res.fbi_applied ? "có FBI" : "không FBI",
    ],
  ];
  return (
    <>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-2 text-xs">
        {items.map(([label, value, note]) => (
          <div key={label} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">{label}</div>
            <div className="font-mono font-semibold text-slate-900 text-sm">{value}</div>
            {note && <div className="text-[11px] text-slate-500">{note}</div>}
          </div>
        ))}
      </div>
      {!res.feasible && (
        <p className="text-xs text-rose-700">Lịch vi phạm ràng buộc: {res.violations.join(" · ")}</p>
      )}
    </>
  );
};

interface RcpspPanelProps {
  options: RcpspOptions;
  onOptionsChange: (o: RcpspOptions) => void;
  result: ApiRcpspResponse | null;
  error: string | null;
  /** Dự án có lag hoặc quan hệ SS/FF/SF/max-lag mà bộ giải RCPSP chưa xét. */
  ignoresLags: boolean;
}

export const RcpspPanel: React.FC<RcpspPanelProps> = ({ options, onOptionsChange, result, error, ignoresLags }) => (
  <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
    <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
      <Settings2 className="w-4 h-4 text-indigo-600" /> Bộ giải RCPSP cho dự án (F6)
    </h3>
    <OptionsForm options={options} onChange={onOptionsChange} />
    {ignoresLags && (
      <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-2.5">
        Bộ giải RCPSP chỉ xét quan hệ FS không trễ. Lịch khả thi dưới đây chưa tính lag và các ràng buộc SS/FF/SF/max-lag của dự án.
      </p>
    )}
    {error ? (
      <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-2.5">{error}</p>
    ) : result ? (
      <Metrics res={result} />
    ) : (
      <p className="text-xs text-slate-500">Chưa có kết quả.</p>
    )}
  </div>
);

export const PsplibPanel: React.FC = () => {
  const [options, setOptions] = useState<RcpspOptions>({ method: "best", priorityRule: "LFT", useFbi: true });
  const [content, setContent] = useState("");
  const [fileName, setFileName] = useState<string | null>(null);
  const [result, setResult] = useState<ApiPsplibResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = (text: string, name: string | null) => {
    setContent(text);
    setFileName(name);
    setResult(null);
    setError(null);
  };

  const solve = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await postPsplib(content, options));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không giải được bài toán.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
          <FileUp className="w-4 h-4 text-indigo-600" /> Giải bài toán PSPLIB từ file .sm (F6)
        </h3>
        <div className="flex gap-2 text-xs">
          <button
            onClick={() => load(SAMPLE_SM, null)}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          >
            Nạp ví dụ nhỏ
          </button>
          <button
            onClick={() => fileRef.current?.click()}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          >
            Chọn file .sm
          </button>
          <input
            ref={fileRef}
            type="file"
            accept=".sm,.txt"
            className="hidden"
            onChange={async (e) => {
              const input = e.target;
              const file = input.files?.[0];
              if (file) {
                try {
                  load(await file.text(), file.name);
                } catch {
                  setError(`Không đọc được tệp "${file.name}". Vui lòng kiểm tra định dạng tệp văn bản.`);
                }
              }
              input.value = ""; // cho phép chọn lại đúng file đó
            }}
          />
        </div>
      </div>
      <textarea
        rows={6}
        aria-label="Nội dung file .sm"
        className="w-full border border-slate-300 rounded-lg p-2.5 font-mono text-xs bg-slate-50"
        placeholder="Dán nội dung file .sm (J30, J60, J90, J120) vào đây"
        value={content}
        onChange={(e) => load(e.target.value, null)}
      />
      {fileName && <p className="text-xs text-slate-500">Đang dùng: {fileName}</p>}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <OptionsForm
          options={options}
          onChange={(o) => {
            setOptions(o);
            setResult(null);
          }}
        />
        <button
          onClick={solve}
          disabled={loading || !content.trim()}
          className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-300 text-white text-xs font-medium inline-flex items-center gap-1.5"
        >
          {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />} Giải
        </button>
      </div>
      {error && <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-2.5">{error}</p>}
      {result && (
        <>
          <Metrics res={result} />
          <p className="text-xs text-slate-600">
            Đỉnh sử dụng:{" "}
            <span className="font-mono">
              {result.capacities
                .map((cap, k) => {
                  const peak = (result.resource_profile[k] ?? []).reduce((m, v) => Math.max(m, v), 0);
                  return `R${k + 1} ${peak}/${cap}`;
                })
                .join(", ")}
            </span>
          </p>
          <div className="max-h-96 overflow-auto border border-slate-200 rounded-lg">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-slate-500 sticky top-0">
                <tr>
                  <th className="px-3 py-2 text-left">Việc</th>
                  <th className="px-3 py-2 text-right">Bắt đầu</th>
                  <th className="px-3 py-2 text-right">Kết thúc</th>
                  <th className="px-3 py-2 w-3/5" aria-label="Thanh thời gian" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {result.start_times.map((s, j) => {
                  const f = result.finish_times[j];
                  const span = Math.max(1, result.makespan);
                  return (
                    <tr key={j}>
                      <td className="px-3 py-1">{j + 1}</td>
                      <td className="px-3 py-1 text-right">{fmtNum(s)}</td>
                      <td className="px-3 py-1 text-right">{fmtNum(f)}</td>
                      <td className="px-3 py-1">
                        <div className="relative h-3">
                          <div
                            className="absolute h-3 rounded-sm bg-emerald-600"
                            style={{ left: `${(s / span) * 100}%`, width: `${((f - s) / span) * 100}%` }}
                          />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};

const POLICY_LABELS: Record<string, string> = {
  RB_det_FBI: "RB-Policy (giữ mốc bắt đầu nền SGS+FBI)",
  List_LFT: "List Policy (ưu tiên phản ứng theo LFT)",
  List_FBI: "List Policy (ưu tiên phản ứng theo thứ tự FBI)",
};

/** Hướng mở rộng 1: Đánh giá chính sách RCPSP ngẫu nhiên (SRCPSP) bằng mô phỏng Monte Carlo. */
export const SrcpspPanel: React.FC<{
  onRun: (options: SrcpspOptions) => Promise<ApiSrcpspResponse>;
}> = ({ onRun }) => {
  const [options, setOptions] = useState<SrcpspOptions>({
    nScenarios: 300,
    cv: 0.25,
    distribution: "triangular",
    seed: 42,
  });
  const [result, setResult] = useState<ApiSrcpspResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      setResult(await onRun(options));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không chạy được mô phỏng SRCPSP.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
          <Shuffle className="w-4 h-4 text-violet-600" />
          Hướng mở rộng: RCPSP ngẫu nhiên (SRCPSP — so sánh chính sách phản ứng)
        </h3>
        <button
          onClick={run}
          disabled={loading}
          className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 disabled:bg-slate-300 text-white text-xs font-medium inline-flex items-center gap-1.5"
        >
          {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />} Chạy mô phỏng
        </button>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs text-slate-600">
        <label className="space-y-1">
          <span>Số kịch bản</span>
          <input
            type="number"
            min={20}
            max={5000}
            step={20}
            className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
            value={options.nScenarios}
            onChange={(e) => {
              const v = Number(e.target.value);
              if (!Number.isFinite(v)) return;
              setOptions({ ...options, nScenarios: Math.min(5000, Math.max(20, Math.trunc(v))) });
            }}
          />
        </label>
        <label className="space-y-1">
          <span>Hệ số biến thiên (CV)</span>
          <input
            type="number"
            min={0.05}
            max={1}
            step={0.05}
            className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
            value={options.cv}
            onChange={(e) => {
              const v = Number(e.target.value);
              if (!Number.isFinite(v)) return;
              setOptions({ ...options, cv: Math.max(0.05, Math.min(1, v)) });
            }}
          />
        </label>
        <label className="space-y-1">
          <span>Phân phối</span>
          <select
            className="w-full border border-slate-300 rounded-lg px-2 py-1.5 bg-white"
            value={options.distribution}
            onChange={(e) => setOptions({ ...options, distribution: e.target.value as SrcpspOptions["distribution"] })}
          >
            <option value="triangular">Tam giác</option>
            <option value="lognormal">Log-normal</option>
          </select>
        </label>
        <label className="space-y-1">
          <span>Seed</span>
          <input
            type="number"
            step={1}
            className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
            value={options.seed}
            onChange={(e) => {
              const v = Number(e.target.value);
              if (!Number.isFinite(v)) return;
              setOptions({ ...options, seed: Math.trunc(v) });
            }}
          />
        </label>
      </div>
      {error && <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg p-2.5">{error}</p>}
      {result && (
        <div className="space-y-2 text-xs">
          <p className="text-slate-600">
            Chính sách tốt nhất ({result.n_scenarios} kịch bản, CV={result.cv}, seed={result.seed}):{" "}
            <strong className="text-violet-700 font-mono">{result.best_policy}</strong>
          </p>
          <div className="overflow-x-auto border border-slate-200 rounded-lg">
            <table className="w-full text-left">
              <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-3 py-2">Chính sách</th>
                  <th className="px-3 py-2 text-right">TB</th>
                  <th className="px-3 py-2 text-right">ĐLC</th>
                  <th className="px-3 py-2 text-right">P50</th>
                  <th className="px-3 py-2 text-right">P90</th>
                  <th className="px-3 py-2 text-right">Min–Max</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {Object.entries(result.policies).map(([key, st]) => (
                  <tr key={key} className={key === result.best_policy ? "bg-violet-50/60" : ""}>
                    <td className="px-3 py-1.5 font-sans">
                      <span className="font-mono font-semibold text-slate-800">{key}</span>
                      <span className="block text-[11px] text-slate-500">{POLICY_LABELS[key] ?? ""}</span>
                    </td>
                    <td className="px-3 py-1.5 text-right">{st.mean.toFixed(2)}</td>
                    <td className="px-3 py-1.5 text-right">{st.std.toFixed(2)}</td>
                    <td className="px-3 py-1.5 text-right">{st.p50.toFixed(2)}</td>
                    <td className="px-3 py-1.5 text-right">{st.p90.toFixed(2)}</td>
                    <td className="px-3 py-1.5 text-right">{st.min.toFixed(0)}–{st.max.toFixed(0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
