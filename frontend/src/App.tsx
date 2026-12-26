import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  MOCK_CAPACITIES,
  MOCK_CONFLICTS,
  MOCK_CRITICAL_PATH,
  MOCK_DEPENDENCIES,
  MOCK_EARLY_DURATION,
  MOCK_FEASIBLE_DURATION,
  MOCK_INITIAL_INPUTS,
  MOCK_PROJECT_NAME,
  MOCK_SCHEDULED_TASKS,
} from "./data/mockFixtures";
import {
  ConflictError,
  Dependency,
  ResourceCapacity,
  ScenarioKey,
  ScheduleMode,
  TaskInput,
} from "./types/project";
import {
  ApiCPMResult,
  ApiCrashingResult,
  ApiError,
  ApiPERTResult,
  ApiRCPSPResult,
  PriorityRule,
  RcpspMethod,
  checkHealth,
  fetchSampleProject,
  solveConstraintsApi,
  solveCpmApi,
  solveCrashingApi,
  solvePertApi,
  solvePsplibApi,
  solveRcpspApi,
  updateProgressApi,
  validateProjectApi,
} from "./api/client";
import {
  IdMaps,
  apiProjectToUi,
  buildScheduledTasks,
  computeDailyUsage,
  constraintResultToConflict,
  crashingResultToCurve,
  pertResultToBins,
  uiToApiProject,
} from "./api/adapters";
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
  FileWarning,
  GitFork,
  Layers,
  ListChecks,
  Play,
  RefreshCw,
  Server,
  X,
} from "lucide-react";

type TabKey = "gantt" | "network" | "resources" | "analytics" | "input";

const SAMPLE_PSPLIB = `jobs (incl. supersource/sink ):  4
horizon                       :  10
RESOURCES
  - renewable                 :  2   R
PRECEDENCE RELATIONS:
jobnr.    #modes  #successors   successors
   1        1          2           2  3
   2        1          1           4
   3        1          1           4
   4        1          0
************************************************************************
REQUESTS/DURATIONS:
jobnr. mode duration  R 1  R 2
------------------------------------------------------------------------
   1    1      0       0    0
   2    1      3       2    1
   3    1      2       1    2
   4    1      0       0    0
************************************************************************
RESOURCEAVAILABILITIES:
  R 1  R 2
    4    3`;

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>("gantt");
  const [scheduleMode, setScheduleMode] = useState<ScheduleMode>("early");
  const [scenario, setScenario] = useState<ScenarioKey>("normal");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>("T6");

  const [projectName, setProjectName] = useState(MOCK_PROJECT_NAME);
  const [localTasks, setLocalTasks] = useState<TaskInput[]>(MOCK_INITIAL_INPUTS);
  const [localDeps, setLocalDeps] = useState<Dependency[]>(MOCK_DEPENDENCIES);
  const [capacities, setCapacities] = useState<ResourceCapacity[]>(MOCK_CAPACITIES);

  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [apiMode, setApiMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [errorMessages, setErrorMessages] = useState<string[]>([]);
  const [statusDate, setStatusDate] = useState(10);

  const [idMaps, setIdMaps] = useState<IdMaps>({ idToNumeric: {}, numericToId: {} });
  const [cpmResult, setCpmResult] = useState<ApiCPMResult | null>(null);
  const [pertResult, setPertResult] = useState<ApiPERTResult | null>(null);
  const [crashingResult, setCrashingResult] = useState<ApiCrashingResult | null>(null);
  const [rcpspResult, setRcpspResult] = useState<ApiRCPSPResult | null>(null);
  const [apiConflict, setApiConflict] = useState<ConflictError | null>(null);

  const [psplibText, setPsplibText] = useState(SAMPLE_PSPLIB);
  const [psplibMethod, setPsplibMethod] = useState<RcpspMethod>("best");
  const [psplibRule, setPsplibRule] = useState<PriorityRule>("LFT");
  const [psplibResult, setPsplibResult] = useState<ApiRCPSPResult | null>(null);

  useEffect(() => {
    let cancelled = false;
    checkHealth()
      .then(() => {
        if (!cancelled) setApiOnline(true);
      })
      .catch(() => {
        if (!cancelled) setApiOnline(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const runApiPipeline = useCallback(
    async (
      name: string,
      tasks: TaskInput[],
      deps: Dependency[],
      caps: ResourceCapacity[],
      nextScenario: ScenarioKey
    ) => {
      setLoading(true);
      setErrorMessages([]);
      setApiConflict(null);
      try {
        const { project, maps } = uiToApiProject(name, tasks, deps, caps);
        setIdMaps(maps);

        if (nextScenario !== "normal" && project.tasks.length >= 2) {
          const tA = project.tasks[Math.min(3, project.tasks.length - 1)].id;
          const tB = project.tasks[Math.min(6, project.tasks.length - 1)].id;
          const testProject = {
            ...project,
            constraints:
              nextScenario === "cycle_error"
                ? [
                    ...project.constraints,
                    { u: tB, v: tA, rel: "FS" as const, min_lag: 0, label: "Cạnh ngược F1" },
                  ]
                : [
                    ...project.constraints,
                    { u: tA, v: tB, rel: "FS" as const, min_lag: 8, label: "min +8" },
                    { u: tA, v: tB, rel: "FS" as const, max_lag: 7, label: "max 7" },
                  ],
          };
          const cRes = await solveConstraintsApi(testProject);
          setApiConflict(
            constraintResultToConflict(
              cRes,
              maps.numericToId,
              nextScenario === "cycle_error" ? "CYCLE_DETECTED" : "MAX_LAG_CONFLICT"
            )
          );
          setApiMode(true);
          return;
        }

        const report = await validateProjectApi(project);
        if (!report.valid) {
          setErrorMessages(report.errors);
          return;
        }

        const cpm = await solveCpmApi(project);
        setCpmResult(cpm);

        const [pert, crash, rcpsp] = await Promise.all([
          solvePertApi({ project, nSamples: 2000, seed: 42, nBins: 10 }),
          solveCrashingApi(project),
          caps.length > 0
            ? solveRcpspApi({ project, method: "best", priorityRule: "LFT", useFbi: true })
            : Promise.resolve(null),
        ]);
        setPertResult(pert);
        setCrashingResult(crash);
        setRcpspResult(rcpsp);
        setApiMode(true);
        setApiOnline(true);
      } catch (err) {
        if (err instanceof ApiError) {
          setErrorMessages(err.errors);
        } else {
          setApiOnline(false);
          setErrorMessages([
            "Không kết nối được FastAPI (http://127.0.0.1:8000). Hãy kiểm tra backend hoặc chuyển về dữ liệu mẫu tĩnh.",
          ]);
        }
      } finally {
        setLoading(false);
      }
    },
    []
  );

  const handleLoadApiSample = async () => {
    setLoading(true);
    setErrorMessages([]);
    try {
      const sample = await fetchSampleProject();
      const ui = apiProjectToUi(sample);
      setProjectName(ui.name);
      setLocalTasks(ui.tasks);
      setLocalDeps(ui.dependencies);
      setCapacities(ui.capacities);
      setSelectedTaskId(ui.tasks[0]?.id ?? null);
      setScenario("normal");
      await runApiPipeline(ui.name, ui.tasks, ui.dependencies, ui.capacities, "normal");
    } catch (err) {
      setErrorMessages(
        err instanceof ApiError
          ? err.errors
          : ["Không gọi được GET /api/sample-project. Đảm bảo đã chạy uvicorn api.main:app --reload."]
      );
      setLoading(false);
    }
  };

  const handleSwitchToMock = () => {
    setApiMode(false);
    setProjectName(MOCK_PROJECT_NAME);
    setLocalTasks(MOCK_INITIAL_INPUTS);
    setLocalDeps(MOCK_DEPENDENCIES);
    setCapacities(MOCK_CAPACITIES);
    setSelectedTaskId("T6");
    setScenario("normal");
    setApiConflict(null);
    setErrorMessages([]);
    setCpmResult(null);
    setPertResult(null);
    setCrashingResult(null);
    setRcpspResult(null);
  };

  const handleProgressUpdate = async () => {
    if (!apiMode || !cpmResult) return;
    setLoading(true);
    setErrorMessages([]);
    try {
      const { project, maps } = uiToApiProject(projectName, localTasks, localDeps, capacities);
      const completedTasks: Record<number, [number, number]> = {};
      const inProgressRemaining: Record<number, number> = {};

      for (const t of localTasks) {
        const nid = maps.idToNumeric[t.id];
        const sch = cpmResult.schedules[String(nid)];
        if (t.progress >= 100 && sch) {
          completedTasks[nid] = [sch.es, sch.ef];
        } else if (t.progress > 0 && t.progress < 100) {
          inProgressRemaining[nid] = Math.max(0.1, Number((t.duration * (1 - t.progress / 100)).toFixed(2)));
        }
      }

      const upd = await updateProgressApi({
        project,
        statusDate,
        completedTasks,
        inProgressRemaining,
      });
      setCpmResult(upd);
    } catch (err) {
      setErrorMessages(err instanceof ApiError ? err.errors : ["Lỗi cập nhật tiến độ F5."]);
    } finally {
      setLoading(false);
    }
  };

  const handleRefreshPert = async (params: {
    nSamples: number;
    distribution: "beta_pert" | "triangular";
    deadline: number;
  }) => {
    setLoading(true);
    setErrorMessages([]);
    try {
      const { project } = uiToApiProject(projectName, localTasks, localDeps, capacities);
      const res = await solvePertApi({
        project,
        nSamples: params.nSamples,
        distribution: params.distribution,
        deadline: params.deadline,
        seed: 42,
        nBins: 10,
      });
      setPertResult(res);
    } catch (err) {
      setErrorMessages(err instanceof ApiError ? err.errors : ["Lỗi chạy mô phỏng PERT."]);
    } finally {
      setLoading(false);
    }
  };

  const handleSolveCrashTarget = async (targetDuration: number) => {
    setLoading(true);
    setErrorMessages([]);
    try {
      const { project } = uiToApiProject(projectName, localTasks, localDeps, capacities);
      const res = await solveCrashingApi(project, targetDuration);
      setCrashingResult(res);
    } catch (err) {
      setErrorMessages(err instanceof ApiError ? err.errors : ["Lỗi tính mục tiêu Crashing."]);
    } finally {
      setLoading(false);
    }
  };

  const handleSolvePsplib = async () => {
    setLoading(true);
    setErrorMessages([]);
    try {
      const res = await solvePsplibApi({
        content: psplibText,
        method: psplibMethod,
        priorityRule: psplibRule,
        useFbi: true,
      });
      setPsplibResult(res);
    } catch (err) {
      setErrorMessages(err instanceof ApiError ? err.errors : ["Lỗi giải nội dung PSPLIB (.sm)."]);
    } finally {
      setLoading(false);
    }
  };

  const displayedTasks = useMemo(() => {
    if (apiMode && cpmResult) {
      return buildScheduledTasks(localTasks, cpmResult, rcpspResult, idMaps);
    }
    return MOCK_SCHEDULED_TASKS.map((st) => {
      const edited = localTasks.find((lt) => lt.id === st.id);
      return edited ? { ...st, progress: edited.progress } : st;
    });
  }, [apiMode, cpmResult, rcpspResult, localTasks, idMaps]);

  const conflict = apiMode
    ? apiConflict
    : scenario === "cycle_error"
    ? MOCK_CONFLICTS.cycle_error
    : scenario === "maxlag_error"
    ? MOCK_CONFLICTS.maxlag_error
    : null;

  const earlyDuration = apiMode && cpmResult ? cpmResult.project_duration : MOCK_EARLY_DURATION;
  const feasibleDuration = apiMode && rcpspResult ? rcpspResult.makespan : MOCK_FEASIBLE_DURATION;
  const criticalPath =
    apiMode && cpmResult
      ? (cpmResult.critical_paths[0] ?? cpmResult.critical_tasks).map(
          (id) => idMaps.numericToId[id] ?? String(id)
        )
      : MOCK_CRITICAL_PATH;

  const overloadedDaysCount = useMemo(() => {
    const rows = computeDailyUsage(displayedTasks, capacities, "early");
    return rows.filter((r) => capacities.some((c) => (r.usage[c.name] ?? 0) > c.capacity)).length;
  }, [displayedTasks, capacities]);

  const pertBins = useMemo(
    () => (apiMode && pertResult ? pertResultToBins(pertResult) : null),
    [apiMode, pertResult]
  );

  const crashingCurve = useMemo(() => {
    if (!apiMode || !crashingResult) return null;
    const nameMap = Object.fromEntries(localTasks.map((t) => [t.id, t.name]));
    const costMap = Object.fromEntries(localTasks.map((t) => [t.id, t.crashCost]));
    return crashingResultToCurve(crashingResult, nameMap, costMap, idMaps.numericToId);
  }, [apiMode, crashingResult, localTasks, idMaps.numericToId]);

  const tabs: Array<{ id: TabKey; label: string; icon: React.ReactNode }> = [
    { id: "gantt", label: "Sơ đồ Gantt (F2)", icon: <Calendar className="w-4 h-4" /> },
    { id: "network", label: "Sơ đồ mạng (F2/F7)", icon: <GitFork className="w-4 h-4" /> },
    { id: "resources", label: "Tài nguyên (F6)", icon: <BarChart3 className="w-4 h-4" /> },
    { id: "analytics", label: "PERT & Rút ngắn (F3/F4)", icon: <Activity className="w-4 h-4" /> },
    { id: "input", label: "Nhập liệu & Lỗi R6 (F1)", icon: <ListChecks className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center shadow-sm">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-bold text-slate-900 text-base">ProjectCPM</h1>
                <span
                  className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border inline-flex items-center gap-1 ${
                    apiMode
                      ? "bg-emerald-100 text-emerald-800 border-emerald-200"
                      : apiOnline
                      ? "bg-sky-100 text-sky-800 border-sky-200"
                      : "bg-amber-100 text-amber-800 border-amber-200"
                  }`}
                >
                  <Server className="w-3 h-3" />
                  {apiMode
                    ? "Đang dùng FastAPI thật"
                    : apiOnline
                    ? "API sẵn sàng (đang xem Mock)"
                    : "Dữ liệu mẫu tĩnh (API offline)"}
                </span>
              </div>
              <p className="text-xs text-slate-500">{projectName}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              disabled={loading}
              onClick={handleLoadApiSample}
              className="px-2.5 py-1.5 rounded-lg bg-indigo-600 text-white font-medium hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center gap-1"
            >
              <Play className="w-3.5 h-3.5" /> Nạp mẫu API &amp; tính
            </button>
            {apiMode ? (
              <>
                <button
                  disabled={loading}
                  onClick={() => runApiPipeline(projectName, localTasks, localDeps, capacities, scenario)}
                  className="px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 font-medium hover:bg-indigo-100 disabled:opacity-50 inline-flex items-center gap-1"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Tính lại API
                </button>
                <button
                  onClick={handleSwitchToMock}
                  className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                >
                  Về mock tĩnh
                </button>
              </>
            ) : null}

            <span className="text-slate-500 inline-flex items-center gap-1 ml-1">
              <FileWarning className="w-3.5 h-3.5" />
            </span>
            <select
              value={scenario}
              onChange={(e) => {
                const next = e.target.value as ScenarioKey;
                setScenario(next);
                if (next !== "normal") setActiveTab("network");
                if (apiMode) {
                  void runApiPipeline(projectName, localTasks, localDeps, capacities, next);
                }
              }}
              className="border border-slate-300 rounded-lg px-2 py-1.5 bg-white text-slate-700 font-medium"
            >
              <option value="normal">Dự án chuẩn DAG</option>
              <option value="cycle_error">Kiểm tra lỗi: Chu trình F1</option>
              <option value="maxlag_error">Kiểm tra lỗi: Max-lag F7 (+1 &gt; 0)</option>
            </select>
          </div>
        </div>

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

      <main className="max-w-7xl mx-auto px-4 py-5 space-y-4">
        {errorMessages.length > 0 && (
          <div className="bg-rose-50 border border-rose-200 rounded-xl p-3 text-xs text-rose-800 flex items-start justify-between gap-2">
            <div className="flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-600" />
              <ul className="list-disc pl-4 space-y-0.5">
                {errorMessages.map((msg, i) => (
                  <li key={i}>{msg}</li>
                ))}
              </ul>
            </div>
            <button onClick={() => setErrorMessages([])} className="text-rose-500 hover:text-rose-700">
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* KPI cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Thời gian sớm nhất (CPM)</p>
            <p className="text-xl font-bold font-mono text-slate-900 mt-0.5">
              {earlyDuration} ngày
            </p>
            <p className="text-[11px] text-rose-600 mt-0.5">
              {displayedTasks.filter((t) => t.isCritical).length}/{displayedTasks.length} công việc găng
              {cpmResult?.delta_duration !== null && cpmResult?.delta_duration !== undefined
                ? ` (Δ=${cpmResult.delta_duration >= 0 ? "+" : ""}${cpmResult.delta_duration.toFixed(1)}d)`
                : ""}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Đường găng (slack = 0)</p>
            <p className="text-xs font-mono font-semibold text-rose-700 mt-1.5 leading-snug">
              {criticalPath.join(" → ")}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Lịch khả thi (RCPSP)</p>
            <p className="text-xl font-bold font-mono text-emerald-700 mt-0.5">
              {feasibleDuration} ngày
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              {apiMode && rcpspResult
                ? `${rcpspResult.method}/${rcpspResult.priority_rule} · gap ${rcpspResult.gap_to_lb_pct.toFixed(1)}%`
                : "Không vượt ngưỡng tài nguyên"}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Quá tải tài nguyên trên ES</p>
            <p className="text-xl font-bold font-mono text-amber-600 mt-0.5">
              {overloadedDaysCount} ngày
            </p>
            {apiMode && cpmResult && (
              <div className="mt-1 flex items-center gap-1.5 text-[11px]">
                <input
                  type="number"
                  min={0}
                  value={statusDate}
                  onChange={(e) => setStatusDate(Math.max(0, Number(e.target.value) || 0))}
                  className="w-12 border border-slate-300 rounded px-1 py-0.5 font-mono"
                />
                <button
                  disabled={loading}
                  onClick={handleProgressUpdate}
                  className="px-1.5 py-0.5 rounded bg-sky-600 text-white hover:bg-sky-700 disabled:opacity-50"
                >
                  Cập nhật F5
                </button>
              </div>
            )}
          </div>
        </div>

        {activeTab === "gantt" && (
          <GanttChart
            tasks={displayedTasks}
            mode={scheduleMode}
            onModeChange={setScheduleMode}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
          />
        )}

        {activeTab === "network" && (
          <NetworkDiagram
            tasks={displayedTasks}
            dependencies={localDeps}
            conflict={conflict}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
          />
        )}

        {activeTab === "resources" && (
          <div className="space-y-4">
            <ResourceChart
              key={capacities.map((c) => c.name).join("|")}
              tasks={displayedTasks}
              capacities={capacities}
              mode={scheduleMode}
              onModeChange={setScheduleMode}
            />

            <details className="bg-white border border-slate-200 rounded-xl shadow-sm p-4 text-xs">
              <summary className="cursor-pointer font-semibold text-slate-800">
                Giải trực tiếp dữ liệu PSPLIB (.sm) qua API (`/api/rcpsp/psplib`)
              </summary>
              <div className="mt-3 space-y-2">
                <textarea
                  rows={8}
                  value={psplibText}
                  onChange={(e) => setPsplibText(e.target.value)}
                  className="w-full font-mono text-[11px] border border-slate-300 rounded-lg p-2"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={psplibMethod}
                    onChange={(e) => setPsplibMethod(e.target.value as RcpspMethod)}
                    className="border border-slate-300 rounded px-2 py-1 bg-white"
                  >
                    <option value="best">best</option>
                    <option value="serial">serial</option>
                    <option value="parallel">parallel</option>
                  </select>
                  <select
                    value={psplibRule}
                    onChange={(e) => setPsplibRule(e.target.value as PriorityRule)}
                    className="border border-slate-300 rounded px-2 py-1 bg-white"
                  >
                    <option value="LFT">LFT</option>
                    <option value="LST">LST</option>
                    <option value="EFT">EFT</option>
                    <option value="EST">EST</option>
                    <option value="MTS">MTS</option>
                    <option value="GRPW">GRPW</option>
                  </select>
                  <button
                    disabled={loading}
                    onClick={handleSolvePsplib}
                    className="px-3 py-1 rounded bg-emerald-600 text-white font-medium hover:bg-emerald-700 disabled:opacity-50"
                  >
                    Giải PSPLIB (.sm)
                  </button>
                  {psplibResult && (
                    <span className="font-mono text-emerald-800">
                      Makespan={psplibResult.makespan} · LB={psplibResult.best_lower_bound} · gap={psplibResult.gap_to_lb_pct.toFixed(1)}% · {psplibResult.runtime_ms.toFixed(2)}ms · {psplibResult.feasible ? "FEASIBLE" : "VIOLATION"}
                    </span>
                  )}
                </div>
              </div>
            </details>
          </div>
        )}

        {activeTab === "analytics" && (
          <AnalyticsPanels
            apiMode={apiMode}
            loading={loading}
            pertResult={pertResult}
            pertBins={pertBins}
            crashingResult={crashingResult}
            crashingCurve={crashingCurve}
            numericToId={idMaps.numericToId}
            onRefreshPert={handleRefreshPert}
            onSolveCrashTarget={handleSolveCrashTarget}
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
            Đề tài 26 · Thành viên 4 (Lê Duy Anh — Frontend React/TypeScript, REST API integration, R3/R6).
          </span>
          <span>
            Chạy thử cục bộ: uvicorn api.main:app --reload &amp; npm run dev (trong frontend/).
          </span>
        </footer>
      </main>
    </div>
  );
}

export default App;
