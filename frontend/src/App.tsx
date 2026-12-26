import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  ApiCrashingPoint,
  ApiHttpError,
  PertResultView,
  fetchSampleProject,
  formatTaskId,
  fromApiProject,
  mergeScheduledTasks,
  postConstraints,
  postCpm,
  postCrashing,
  postPert,
  postRcpsp,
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
import {
  Activity,
  AlertCircle,
  BarChart3,
  Calendar,
  CheckCircle2,
  FileWarning,
  GitFork,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
} from "lucide-react";

type TabKey = "gantt" | "network" | "resources" | "analytics" | "input";
type ConnectionStatus = "loading" | "connected" | "error";

function computeEsOverloadDays(
  tasks: ScheduledTask[],
  capacities: ResourceCapacity[],
  projectDuration: number
): number[] {
  const maxDay = Math.ceil(projectDuration);
  const overloadedDays: number[] = [];
  for (let day = 0; day < maxDay; day++) {
    let isOver = false;
    for (const cap of capacities) {
      let used = 0;
      for (const t of tasks) {
        if (day >= t.es && day < t.ef) {
          used += t.resources[cap.name] ?? 0;
        }
      }
      if (used > cap.capacity) {
        isOver = true;
        break;
      }
    }
    if (isOver) overloadedDays.push(day + 1);
  }
  return overloadedDays;
}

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

  const [scheduledTasks, setScheduledTasks] = useState<ScheduledTask[]>([]);
  const [earlyDuration, setEarlyDuration] = useState<number>(0);
  const [criticalPath, setCriticalPath] = useState<string[]>([]);
  const [criticalCount, setCriticalCount] = useState<number>(0);
  const [feasibleDuration, setFeasibleDuration] = useState<number | null>(null);
  const [conflict, setConflict] = useState<ConflictError | null>(null);

  const [pertData, setPertData] = useState<PertResultView | null>(null);
  const [crashingPoints, setCrashingPoints] = useState<ApiCrashingPoint[]>([]);
  const [normalDuration, setNormalDuration] = useState<number | null>(null);
  const [minDuration, setMinDuration] = useState<number | null>(null);
  const [crashingMessage, setCrashingMessage] = useState<string>("");

  const [reloadTick, setReloadTick] = useState<number>(0);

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
  }, []);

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
      const hasT2 = localTasks.some((t) => t.id === "T2");
      const hasT4 = localTasks.some((t) => t.id === "T4");
      const from = hasT2 ? "T2" : localTasks[0].id;
      const to = hasT4 ? "T4" : localTasks[1].id;
      return [...localDeps, { from, to, type: "FS", lag: 1, maxLag: 0 }];
    }
    return localDeps;
  }, [localDeps, localTasks, scenario]);

  // 2) Mỗi khi sửa task/phụ thuộc/kịch bản -> gọi thật FastAPI (trễ 350ms để mượt khi gõ)
  useEffect(() => {
    if (localTasks.length === 0) return;

    let cancelled = false;
    const timer = window.setTimeout(async () => {
      setSolving(true);
      setApiError(null);
      setValidationErrors([]);
      setConflict(null);

      const payload = toApiProject(projectName, localTasks, activeDeps, capacities);

      try {
        // Kịch bản mô phỏng lỗi Max-lag: gọi /api/constraints để lấy chu trình dương thật
        if (scenario === "maxlag_error") {
          const conRes = await postConstraints(payload);
          if (cancelled) return;
          if (!conRes.feasible) {
            setConflict(toMaxLagConflict(conRes));
            setValidationErrors(conRes.cycle_explanations);
          }
          setStatus("connected");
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

        // Gọi song song RCPSP, PERT, Crashing
        const [rcpspRes, pertRes, crashRes] = await Promise.all([
          postRcpsp(payload).catch(() => null),
          postPert(payload, 5000, 12).catch(() => null),
          postCrashing(payload).catch(() => null),
        ]);
        if (cancelled) return;

        const merged = mergeScheduledTasks(localTasks, payload, cpmRes, rcpspRes);
        setScheduledTasks(merged);
        setEarlyDuration(cpmRes.project_duration);
        setCriticalCount(cpmRes.critical_tasks.length);
        setCriticalPath(
          (cpmRes.critical_paths[0] ?? cpmRes.critical_tasks).map((id) => formatTaskId(id))
        );
        setFeasibleDuration(rcpspRes ? rcpspRes.makespan : null);

        if (pertRes) {
          setPertData(toPertView(pertRes));
        } else {
          setPertData(null);
        }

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
  }, [projectName, localTasks, activeDeps, capacities, scenario]);

  const overloadedDays = useMemo(
    () => computeEsOverloadDays(scheduledTasks, capacities, earlyDuration),
    [scheduledTasks, capacities, earlyDuration]
  );

  const tabs: Array<{ id: TabKey; label: string; icon: React.ReactNode }> = [
    { id: "gantt", label: "Sơ đồ Gantt (F2)", icon: <Calendar className="w-4 h-4" /> },
    { id: "network", label: "Sơ đồ mạng (F2/F7)", icon: <GitFork className="w-4 h-4" /> },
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
              <option value="maxlag_error">Kiểm thử lỗi: Mâu thuẫn Max-lag F7 (T2→T4: +1 &gt; 0)</option>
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
              {earlyDuration > 0 ? `${earlyDuration} ngày` : "—"}
            </p>
            <p className="text-[11px] text-rose-600 mt-0.5">
              {localTasks.length > 0
                ? `${criticalCount}/${localTasks.length} công việc găng`
                : "Đang tải..."}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Đường găng (slack = 0)</p>
            <p className="text-xs font-mono font-semibold text-rose-700 mt-1.5 leading-snug">
              {criticalPath.length > 0 ? criticalPath.join(" → ") : "—"}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Lịch khả thi (RCPSP)</p>
            <p className="text-xl font-bold font-mono text-emerald-700 mt-0.5">
              {feasibleDuration !== null ? `${feasibleDuration} ngày` : "—"}
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">Không vượt ngưỡng tài nguyên</p>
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
            tasks={scheduledTasks.map((st) => {
              const edited = localTasks.find((lt) => lt.id === st.id);
              return edited ? { ...st, progress: edited.progress } : st;
            })}
            mode={scheduleMode}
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

        {activeTab === "resources" && (
          <ResourceChart
            tasks={scheduledTasks}
            capacities={capacities}
            mode={scheduleMode}
            onModeChange={setScheduleMode}
          />
        )}

        {activeTab === "analytics" && (
          <AnalyticsPanels
            pert={pertData}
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
            onTasksChange={setLocalTasks}
            onDependenciesChange={setLocalDeps}
          />
        )}

        <footer className="pt-2 pb-6 text-[11px] text-slate-400 flex flex-wrap justify-between gap-2">
          <span>
            Đề tài 26 · ProjectCPM — Giao diện React/TypeScript kết nối trực tiếp Backend FastAPI.
          </span>
          <span>
            F1–F7 · R6 Validation · PERT Monte Carlo (N=5000) · Fulkerson Crashing · RCPSP (LFT + FBI).
          </span>
        </footer>
      </main>
    </div>
  );
}

export default App;