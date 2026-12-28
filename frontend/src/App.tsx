import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiCpmResponse,
  ApiCrashingPoint,
  ApiHttpError,
  ApiProjectPayload,
  ApiRcpspResponse,
  PertOptions,
  PertResultView,
  RcpspOptions,
  buildProgressPlan,
  fetchSampleProject,
  formatTaskId,
  fromApiProject,
  mergeProgressTasks,
  mergeScheduledTasks,
  postConstraints,
  postCpm,
  postCrashing,
  postPert,
  postProgress,
  postRcpsp,
  postStochasticRcpsp,
  postValidate,
  toApiProject,
  toCycleConflict,
  toMaxLagConflict,
  toPertView,
} from "./api/client";
import {
  ConflictError,
  Dependency,
  ResourceCapacity,
  ScenarioKey,
  ScheduleMode,
  ScheduledTask,
  TaskInput,
} from "./types/project";
import { GanttChart } from "./components/GanttChart";
import { NetworkDiagram } from "./components/NetworkDiagram";
import { ResourceChart } from "./components/ResourceChart";
import { TaskInputPanel } from "./components/TaskInputPanel";
import { AnalyticsPanels } from "./components/AnalyticsPanels";
import { ProgressPanel } from "./components/ProgressPanel";
import { PsplibPanel, RcpspPanel, SrcpspPanel } from "./components/RcpspPanels";
import { buildDailyUsage, findOverloadedDays, fmtNum } from "./utils/schedule";
import {
  Activity,
  AlertCircle,
  BarChart3,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  FileWarning,
  GitFork,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
} from "lucide-react";

type TabKey = "gantt" | "network" | "progress" | "resources" | "analytics" | "input";
type ConnectionStatus = "loading" | "connected" | "error";

/** Lần tính CPM gần nhất, kèm đúng dữ liệu đã gửi để các bước sau không ghép nhầm. */
interface Solved {
  tasks: TaskInput[];
  payload: ApiProjectPayload;
  cpm: ApiCpmResponse;
}

const errorText = (err: unknown): string => (err instanceof Error ? err.message : "Lỗi không xác định.");

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>("gantt");
  const [scheduleMode, setScheduleMode] = useState<ScheduleMode>("early");
  const [scenario, setScenario] = useState<ScenarioKey>("normal");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>("T4");

  const [projectName, setProjectName] = useState<string>("Đang tải dự án mẫu...");
  const [localTasks, setLocalTasks] = useState<TaskInput[]>([]);
  const [localDeps, setLocalDeps] = useState<Dependency[]>([]);
  const [capacities, setCapacities] = useState<ResourceCapacity[]>([]);

  const [status, setStatus] = useState<ConnectionStatus>("loading");
  const [solving, setSolving] = useState<boolean>(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [validationErrors, setValidationErrors] = useState<string[]>([]);

  const [solved, setSolved] = useState<Solved | null>(null);
  const [pathIndex, setPathIndex] = useState<number>(0);
  const [conflict, setConflict] = useState<ConflictError | null>(null);

  const [rcpspOptions, setRcpspOptions] = useState<RcpspOptions>({
    method: "best",
    priorityRule: "LFT",
    useFbi: true,
  });
  const [rcpspState, setRcpspState] = useState<{
    solved: Solved;
    res: ApiRcpspResponse | null;
    error: string | null;
  } | null>(null);

  const [statusDate, setStatusDate] = useState<number | null>(null);
  const [progressState, setProgressState] = useState<{
    solved: Solved;
    res: ApiCpmResponse;
    tasks: ScheduledTask[];
  } | null>(null);
  const [progressLoading, setProgressLoading] = useState<boolean>(false);
  const [progressError, setProgressError] = useState<string | null>(null);

  const [pertOptions, setPertOptions] = useState<PertOptions>({
    nSamples: 5000,
    seed: 42,
    distribution: "beta_pert",
    nBins: 12,
  });
  const [chosenDeadline, setChosenDeadline] = useState<number | null>(null);
  const [pertData, setPertData] = useState<PertResultView | null>(null);
  const [pertLoading, setPertLoading] = useState<boolean>(false);
  const [pertError, setPertError] = useState<string | null>(null);
  const [crashingPoints, setCrashingPoints] = useState<ApiCrashingPoint[]>([]);
  const [normalDuration, setNormalDuration] = useState<number | null>(null);
  const [minDuration, setMinDuration] = useState<number | null>(null);
  const [crashingMessage, setCrashingMessage] = useState<string>("");

  const [reloadTick, setReloadTick] = useState<number>(0);

  // Ngày cập nhật, hạn PERT và đường găng đang xem thuộc về dự án cũ
  const resetProjectChoices = useCallback(() => {
    setStatusDate(null);
    setChosenDeadline(null);
    setPathIndex(0);
  }, []);

  // 1) Tải dự án mẫu từ GET /api/sample-project khi mới mở web
  const loadSample = useCallback(async () => {
    setStatus("loading");
    setApiError(null);
    try {
      const sample = await fetchSampleProject();
      const parsed = fromApiProject(sample);
      setProjectName(parsed.projectName);
      setLocalTasks(parsed.tasks);
      setLocalDeps(parsed.dependencies);
      setCapacities(parsed.capacities);
      resetProjectChoices();
      if (parsed.tasks.length > 0) {
        setSelectedTaskId(parsed.tasks[0].id);
      }
      setStatus("connected");
    } catch (err) {
      setStatus("error");
      setApiError(
        err instanceof Error
          ? `Không kết nối được FastAPI (/api/sample-project): ${err.message}. Hãy chắc chắn đã chạy "python -m uvicorn api.main:app --reload".`
          : "Không kết nối được FastAPI."
      );
    }
  }, [resetProjectChoices]);

  useEffect(() => {
    loadSample();
  }, [loadSample, reloadTick]);

  // Thêm cạnh lỗi thật theo kịch bản để Backend tự bắt lỗi
  const activeDeps = useMemo<Dependency[]>(() => {
    if (localTasks.length < 2) return localDeps;
    if (scenario === "cycle_error") {
      const hasT4 = localTasks.some((t) => t.id === "T4");
      const hasT7 = localTasks.some((t) => t.id === "T7");
      const from = hasT7 ? "T7" : localTasks[localTasks.length - 1].id;
      const to = hasT4 ? "T4" : localTasks[0].id;
      return [...localDeps, { from, to, type: "FS", lag: 0 }];
    }
    if (scenario === "maxlag_error") {
      // Dùng ràng buộc đơn lẻ hợp lệ (min=0 <= max=5) nhưng mâu thuẫn với đường T2->T4->T7 (d2+d4 >= 14 => S7-F2 >= 8 > 5)
      // để Bellman-Ford (T5) phát hiện và trả về chu trình dương thật sự thay vì bị chặn sớm ở bước validate cú pháp.
      const hasT2 = localTasks.some((t) => t.id === "T2");
      const hasT7 = localTasks.some((t) => t.id === "T7");
      const from = hasT2 ? "T2" : localTasks[0].id;
      const to = hasT7 ? "T7" : localTasks[localTasks.length - 1].id;
      return [...localDeps, { from, to, type: "FS", lag: 0, maxLag: 5 }];
    }
    return localDeps;
  }, [localDeps, localTasks, scenario]);

  // Payload không chứa % tiến độ: sửa % chỉ chạy lại F5, không chạy lại CPM/PERT/Crashing
  const payloadKey = useMemo(
    () => JSON.stringify(toApiProject(projectName, localTasks, activeDeps, capacities)),
    [projectName, localTasks, activeDeps, capacities]
  );

  // 2) Mỗi khi sửa task/phụ thuộc/kịch bản -> gọi thật FastAPI (trễ 350ms để mượt khi gõ)
  useEffect(() => {
    if (localTasks.length === 0) {
      setSolved(null);
      setConflict(null);
      setValidationErrors([]);
      setCrashingPoints([]);
      setNormalDuration(null);
      setMinDuration(null);
      setCrashingMessage("");
      setPertData(null);
      setPertError(null);
      setRcpspState(null);
      setProgressState(null);
      setSolving(false);
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setSolving(true);
      setApiError(null);
      setValidationErrors([]);
      setConflict(null);

      const payload = JSON.parse(payloadKey) as ApiProjectPayload;

      try {
        // Kịch bản mô phỏng lỗi Max-lag: gọi /api/constraints để lấy chu trình dương thật từ Bellman-Ford (T5)
        if (scenario === "maxlag_error") {
          try {
            const conRes = await postConstraints(payload);
            if (cancelled) return;
            if (!conRes.feasible) {
              setConflict(toMaxLagConflict(conRes));
              setValidationErrors(conRes.cycle_explanations);
            } else {
              setValidationErrors([]);
            }
            setStatus("connected");
          } catch (err) {
            if (cancelled) return;
            if (err instanceof ApiHttpError && err.status === 422) {
              setConflict(toCycleConflict(err.errors, [localTasks[0].id, localTasks[localTasks.length - 1].id]));
              setValidationErrors(err.errors);
              setStatus("connected");
            } else {
              throw err;
            }
          }
          setSolving(false);
          return;
        }

        // Kiểm tra tính hợp lệ trước
        const valRes = await postValidate(payload);
        if (cancelled) return;
        if (!valRes.valid) {
          setValidationErrors(valRes.errors);
        }

        // Gọi /api/cpm
        let cpmRes;
        try {
          cpmRes = await postCpm(payload);
        } catch (err) {
          if (cancelled) return;
          if (err instanceof ApiHttpError && err.status === 422) {
            const fallback =
              scenario === "cycle_error"
                ? ["T4", "T7", "T4"]
                : [localTasks[0].id, localTasks[localTasks.length - 1].id];
            setConflict(toCycleConflict(err.errors, fallback));
            setValidationErrors(err.errors);
            setStatus("connected");
            setSolving(false);
            return;
          }
          throw err;
        }

        if (cancelled) return;

        // Kiểm tra thêm ràng buộc mở rộng nếu có constraints (F7)
        if (payload.constraints.length > 0) {
          const conRes = await postConstraints(payload);
          if (cancelled) return;
          if (!conRes.feasible) {
            setConflict(toMaxLagConflict(conRes));
            setValidationErrors(conRes.cycle_explanations);
          }
        }

        // RCPSP, PERT và tiến độ thực tế có effect riêng, chạy lại khi `solved` đổi
        const crashRes = await postCrashing(payload).catch(() => null);
        if (cancelled) return;

        setSolved({ tasks: localTasks, payload, cpm: cpmRes });

        if (crashRes) {
          setCrashingPoints(crashRes.points);
          setNormalDuration(crashRes.normal_duration);
          setMinDuration(crashRes.min_duration);
          setCrashingMessage(crashRes.message);
        } else {
          setCrashingPoints([]);
          setNormalDuration(null);
          setMinDuration(null);
          setCrashingMessage("");
        }

        setStatus("connected");
      } catch (err) {
        if (cancelled) return;
        setStatus("error");
        setApiError(
          err instanceof Error
            ? `Lỗi khi gọi API tính toán: ${err.message}`
            : "Lỗi kết nối máy chủ FastAPI."
        );
      } finally {
        if (!cancelled) setSolving(false);
      }
    }, 350);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // localTasks chỉ dùng để ghép tên/mã; thay đổi ảnh hưởng lịch đều nằm trong payloadKey
  }, [payloadKey, scenario]);

  // 3) RCPSP (F6): chạy lại khi lịch hoặc tùy chọn bộ giải đổi
  useEffect(() => {
    if (!solved) return;
    let cancelled = false;
    postRcpsp(solved.payload, rcpspOptions)
      .then((res) => !cancelled && setRcpspState({ solved, res, error: null }))
      .catch((err) => !cancelled && setRcpspState({ solved, res: null, error: errorText(err) }));
    return () => {
      cancelled = true;
    };
  }, [solved, rcpspOptions]);

  // 4) PERT (F3): hạn mục tiêu mặc định là thời gian CPM
  const pertDeadline = chosenDeadline ?? Math.ceil(solved?.cpm.project_duration ?? 0);
  useEffect(() => {
    if (!solved) return;
    let cancelled = false;
    setPertLoading(true);
    const timer = window.setTimeout(async () => {
      try {
        const res = await postPert(solved.payload, pertOptions, pertDeadline);
        if (cancelled) return;
        setPertData(toPertView(res));
        setPertError(null);
      } catch (err) {
        if (cancelled) return;
        setPertData(null);
        setPertError(errorText(err));
      }
      setPertLoading(false);
    }, 300);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [solved, pertOptions, pertDeadline]);

  // 5) Tiến độ thực tế (F5)
  const rcpspRes = rcpspState?.solved === solved ? rcpspState?.res ?? null : null;
  const rcpspError = rcpspState?.solved === solved ? rcpspState?.error ?? null : null;

  const scheduledTasks = useMemo<ScheduledTask[]>(
    () => (solved ? mergeScheduledTasks(solved.tasks, solved.payload, solved.cpm, rcpspRes) : []),
    [solved, rcpspRes]
  );

  const progressPlan = useMemo(() => {
    const started = localTasks.some((t) => t.progress > 0) || (statusDate ?? 0) > 0;
    // Chờ CPM tính xong nếu danh sách công việc vừa thay đổi
    const inSync = solved?.tasks.length === localTasks.length && solved.tasks.every((t, i) => t.id === localTasks[i].id);
    return solved && started && inSync
      ? buildProgressPlan(localTasks, solved.payload, solved.cpm, statusDate)
      : null;
  }, [localTasks, solved, statusDate]);

  useEffect(() => {
    setProgressError(null);
    if (!solved || !progressPlan || progressPlan.errors.length > 0) {
      setProgressState(null);
      setProgressLoading(false);
      return;
    }
    let cancelled = false;
    setProgressLoading(true);
    const timer = window.setTimeout(async () => {
      try {
        const res = await postProgress(solved.payload, progressPlan.payload);
        if (cancelled) return;
        const base = mergeScheduledTasks(solved.tasks, solved.payload, solved.cpm, null);
        setProgressState({
          solved,
          res,
          tasks: mergeProgressTasks(base, localTasks, solved.payload, progressPlan, res),
        });
      } catch (err) {
        if (cancelled) return;
        setProgressState(null);
        setProgressError(errorText(err));
      }
      setProgressLoading(false);
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
    // progressPlan đã phụ thuộc localTasks
  }, [solved, progressPlan]);

  const progressView = progressState?.solved === solved ? progressState : null;

  const labelOf = useCallback(
    (apiId: number): string => {
      const idx = solved?.payload.tasks.findIndex((t) => t.id === apiId) ?? -1;
      return solved?.tasks[idx]?.id ?? formatTaskId(apiId);
    },
    [solved]
  );

  const earlyDuration = solved?.cpm.project_duration ?? 0;
  const criticalCount = solved?.cpm.critical_tasks.length ?? 0;
  const criticalPaths = useMemo<string[][]>(
    () => (solved?.cpm.critical_paths ?? []).map((p) => p.map(labelOf)),
    [solved, labelOf]
  );
  const shownPath = Math.min(pathIndex, Math.max(0, criticalPaths.length - 1));

  // Đường găng còn lại sau cập nhật: bỏ các việc đã xong khỏi từng đường rồi gộp trùng
  const remainingPaths = useMemo<string[][]>(() => {
    if (!progressView) return [];
    const open = progressView.tasks.filter((t) => t.isCritical).map((t) => t.id);
    const paths = progressView.res.critical_paths
      .map((p) => p.map(labelOf).filter((id) => open.includes(id)))
      .filter((p) => p.length > 0);
    const unique = [...new Map(paths.map((p) => [p.join(">"), p])).values()];
    return unique.length > 0 || open.length === 0 ? unique : [open];
  }, [progressView, labelOf]);

  // Lịch đang xem không còn dữ liệu (vd. vừa xóa tiến độ) thì quay về lịch sớm nhất
  const viewMode: ScheduleMode =
    (scheduleMode === "actual" && !progressView) || (scheduleMode === "feasible" && !rcpspRes)
      ? "early"
      : scheduleMode;
  const viewTasks = useMemo<ScheduledTask[]>(() => {
    if (viewMode === "actual" && progressView) return progressView.tasks;
    const progressById = new Map(localTasks.map((t) => [t.id, t.progress]));
    return scheduledTasks.map((t) => ({ ...t, progress: progressById.get(t.id) ?? t.progress }));
  }, [viewMode, progressView, scheduledTasks, localTasks]);

  const overloadedDays = useMemo(
    () => findOverloadedDays(buildDailyUsage(scheduledTasks, capacities, "early"), capacities),
    [scheduledTasks, capacities]
  );

  const tabs: Array<{ id: TabKey; label: string; icon: React.ReactNode }> = [
    { id: "gantt", label: "Sơ đồ Gantt (F2)", icon: <Calendar className="w-4 h-4" /> },
    { id: "network", label: "Sơ đồ mạng (F2/F7)", icon: <GitFork className="w-4 h-4" /> },
    { id: "progress", label: "Tiến độ thực tế (F5)", icon: <ClipboardCheck className="w-4 h-4" /> },
    { id: "resources", label: "Tài nguyên (F6)", icon: <BarChart3 className="w-4 h-4" /> },
    { id: "analytics", label: "PERT & Rút ngắn (F3/F4)", icon: <Activity className="w-4 h-4" /> },
    { id: "input", label: "Nhập liệu & Lỗi R6 (F1)", icon: <ListChecks className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-sm">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-bold text-slate-900 text-base">ProjectCPM</h1>
                {status === "connected" && !solving && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-100 text-emerald-800 border border-emerald-200 inline-flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> Đã kết nối FastAPI (Dữ liệu thật)
                  </span>
                )}
                {(status === "loading" || solving) && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-indigo-100 text-indigo-800 border border-indigo-200 inline-flex items-center gap-1">
                    <Loader2 className="w-3 h-3 animate-spin" /> Đang gọi FastAPI...
                  </span>
                )}
                {status === "error" && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-rose-100 text-rose-800 border border-rose-200 inline-flex items-center gap-1">
                    <AlertCircle className="w-3 h-3" /> Mất kết nối API
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500">{projectName}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-500 inline-flex items-center gap-1">
              <FileWarning className="w-3.5 h-3.5" /> Kịch bản kiểm thử API:
            </span>
            <select
              value={scenario}
              onChange={(e) => {
                const next = e.target.value as ScenarioKey;
                setScenario(next);
                if (next !== "normal") setActiveTab("network");
              }}
              className="border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-700 font-medium"
            >
              <option value="normal">Dự án mẫu 10 việc (Chuẩn DAG)</option>
              <option value="cycle_error">Kiểm thử lỗi: Chu trình F1 (T4→T7→T4)</option>
              <option value="maxlag_error">Kiểm thử lỗi: Mâu thuẫn Max-lag F7 (T2→T7 max 5 &lt; 8)</option>
            </select>
          </div>
        </div>

        {/* Nav Tabs */}
        <div className="max-w-7xl mx-auto px-4 flex gap-1 overflow-x-auto border-t border-slate-100">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-3.5 py-2.5 text-xs font-medium inline-flex items-center gap-2 border-b-2 whitespace-nowrap transition ${
                activeTab === tab.id
                  ? "border-indigo-600 text-indigo-700 bg-indigo-50/40"
                  : "border-transparent text-slate-600 hover:text-slate-900 hover:bg-slate-50"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 py-5 space-y-4">
        {/* Cảnh báo lỗi kết nối */}
        {apiError && (
          <div className="bg-rose-50 border border-rose-200 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs text-rose-800">
            <div className="flex items-start gap-2">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <span>{apiError}</span>
            </div>
            <button
              onClick={() => setReloadTick((n) => n + 1)}
              className="px-3 py-1.5 rounded-lg bg-rose-600 text-white font-medium hover:bg-rose-700 inline-flex items-center gap-1.5"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Thử lại
            </button>
          </div>
        )}

        {/* Cảnh báo lỗi dữ liệu từ /api/validate hoặc 422 */}
        {validationErrors.length > 0 && (
          <div className="bg-amber-50 border border-amber-200 rounded-xl p-3.5 text-xs text-amber-900 space-y-1">
            <div className="font-semibold flex items-center gap-1.5">
              <FileWarning className="w-4 h-4 text-amber-600" />
              Phát hiện lỗi ràng buộc từ Backend (R6):
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {validationErrors.map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
          </div>
        )}

        {/* KPI cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Thời gian sớm nhất (CPM)</p>
            <p className="text-xl font-bold font-mono text-slate-900 mt-0.5">
              {earlyDuration > 0 ? `${fmtNum(earlyDuration)} ngày` : "—"}
            </p>
            <p className="text-[11px] text-rose-600 mt-0.5">
              {localTasks.length > 0
                ? `${criticalCount}/${localTasks.length} công việc găng`
                : "Đang tải..."}
            </p>
            {progressView && (
              <p className="text-[11px] text-sky-700 mt-0.5">
                Theo thực tế (F5): {fmtNum(progressView.res.project_duration)} ngày (
                {(progressView.res.delta_duration ?? 0) > 0 ? "+" : ""}
                {fmtNum(progressView.res.delta_duration ?? 0)})
              </p>
            )}
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-medium text-slate-500">Đường găng (slack = 0)</p>
              {criticalPaths.length > 1 && (
                <button
                  onClick={() => setPathIndex((shownPath + 1) % criticalPaths.length)}
                  className="text-[11px] font-medium text-indigo-700 hover:underline whitespace-nowrap"
                  title="Xem đường găng tiếp theo"
                >
                  {shownPath + 1}/{criticalPaths.length}
                  {solved?.cpm.critical_paths_truncated ? "+" : ""} · Tiếp
                </button>
              )}
            </div>
            <p className="text-xs font-mono font-semibold text-rose-700 mt-1.5 leading-snug">
              {criticalPaths.length > 0 ? criticalPaths[shownPath].join(" → ") : "—"}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Lịch khả thi (RCPSP)</p>
            <p className="text-xl font-bold font-mono text-emerald-700 mt-0.5">
              {rcpspRes ? `${rcpspRes.makespan} ngày` : "—"}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              {rcpspRes
                ? `Cận dưới ${rcpspRes.best_lower_bound}, gap ${rcpspRes.gap_to_lb_pct.toFixed(1)}%`
                : rcpspError
                ? "Không có lịch, xem tab Tài nguyên"
                : "Đang tải..."}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Ràng buộc quá tải trên ES</p>
            <p className="text-xl font-bold font-mono text-amber-600 mt-0.5">
              {scheduledTasks.length > 0 ? `${overloadedDays.length} ngày` : "—"}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5 truncate">
              {overloadedDays.length > 0
                ? `Ngày ${overloadedDays.slice(0, 6).join(", ")}${overloadedDays.length > 6 ? "..." : ""} vượt R`
                : scheduledTasks.length > 0
                ? "Không vượt ngưỡng R"
                : "Đang tải..."}
            </p>
          </div>
        </div>

        {/* Active View */}
        {activeTab === "gantt" && (
          <GanttChart
            tasks={viewTasks}
            mode={viewMode}
            hasActual={progressView !== null}
            hasFeasible={rcpspRes !== null}
            onModeChange={setScheduleMode}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
          />
        )}

        {activeTab === "network" && (
          <NetworkDiagram
            tasks={scheduledTasks}
            dependencies={activeDeps}
            conflict={conflict}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
          />
        )}

        {activeTab === "progress" && (
          <ProgressPanel
            tasks={localTasks}
            scheduled={scheduledTasks}
            actual={progressView?.tasks ?? null}
            result={progressView?.res ?? null}
            criticalPaths={remainingPaths}
            plan={progressPlan}
            statusDate={statusDate}
            loading={progressLoading}
            error={progressError}
            onStatusDateChange={setStatusDate}
            onTasksChange={setLocalTasks}
          />
        )}

        {activeTab === "resources" && (
          <>
            <ResourceChart
              tasks={viewTasks}
              capacities={capacities}
              mode={viewMode}
              onModeChange={setScheduleMode}
              hasActual={progressView !== null}
              hasFeasible={rcpspRes !== null}
            />
            <RcpspPanel
              options={rcpspOptions}
              onOptionsChange={setRcpspOptions}
              result={rcpspRes}
              error={rcpspError}
              ignoresLags={localDeps.some((d) => d.type !== "FS" || d.lag !== 0 || d.maxLag !== undefined)}
            />
            {solved && (
              <SrcpspPanel
                onRun={(opts) => postStochasticRcpsp(solved.payload, opts)}
              />
            )}
            <PsplibPanel />
          </>
        )}

        {activeTab === "analytics" && (
          <AnalyticsPanels
            pert={pertData}
            pertOptions={pertOptions}
            onPertOptionsChange={setPertOptions}
            pertDeadline={pertDeadline}
            onPertDeadlineChange={setChosenDeadline}
            pertLoading={pertLoading}
            pertError={pertError}
            labelOf={labelOf}
            crashingPoints={crashingPoints}
            normalDuration={normalDuration}
            minDuration={minDuration}
            crashingMessage={crashingMessage}
            tasks={localTasks}
            loading={solving || status === "loading"}
            error={apiError}
          />
        )}

        {activeTab === "input" && (
          <TaskInputPanel
            tasks={localTasks}
            dependencies={localDeps}
            capacities={capacities}
            onTasksChange={setLocalTasks}
            onDependenciesChange={setLocalDeps}
            onProjectReplaced={resetProjectChoices}
          />
        )}

        <footer className="pt-2 pb-6 text-[11px] text-slate-400 flex flex-wrap justify-between gap-2">
          <span>
            Đề tài 26 · ProjectCPM — Giao diện React/TypeScript kết nối trực tiếp Backend FastAPI.
          </span>
          <span>
            F1–F7 · R6 Validation · PERT Monte Carlo · Fulkerson Crashing · RCPSP (SSGS/PSGS + FBI).
          </span>
        </footer>
      </main>
    </div>
  );
}

export default App;