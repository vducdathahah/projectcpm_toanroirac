import React, { useState } from "react";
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
import { Dependency, ScenarioKey, ScheduleMode, TaskInput } from "./types/project";
import { GanttChart } from "./components/GanttChart";
import { NetworkDiagram } from "./components/NetworkDiagram";
import { ResourceChart } from "./components/ResourceChart";
import { TaskInputPanel } from "./components/TaskInputPanel";
import { AnalyticsPanels } from "./components/AnalyticsPanels";
import {
  Activity,
  BarChart3,
  Calendar,
  FileWarning,
  GitFork,
  Layers,
  ListChecks,
} from "lucide-react";

type TabKey = "gantt" | "network" | "resources" | "analytics" | "input";

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>("gantt");
  const [scheduleMode, setScheduleMode] = useState<ScheduleMode>("early");
  const [scenario, setScenario] = useState<ScenarioKey>("normal");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>("T6");
  const [localTasks, setLocalTasks] = useState<TaskInput[]>(MOCK_INITIAL_INPUTS);
  const [localDeps, setLocalDeps] = useState<Dependency[]>(MOCK_DEPENDENCIES);

  const conflict =
    scenario === "cycle_error"
      ? MOCK_CONFLICTS.cycle_error
      : scenario === "maxlag_error"
      ? MOCK_CONFLICTS.maxlag_error
      : null;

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
                <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-100 text-amber-800 border border-amber-200">
                  Dữ liệu mẫu tĩnh (Chưa nối API)
                </span>
              </div>
              <p className="text-xs text-slate-500">{MOCK_PROJECT_NAME}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="text-slate-500 inline-flex items-center gap-1">
              <FileWarning className="w-3.5 h-3.5" /> Kịch bản giao diện:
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
              <option value="cycle_error">Mô phỏng lỗi: Chu trình F1 (T4→T6→T7→T4)</option>
              <option value="maxlag_error">Mô phỏng lỗi: Mâu thuẫn Max-lag F7 (+1 &gt; 0)</option>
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
        {/* KPI cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Thời gian sớm nhất (CPM)</p>
            <p className="text-xl font-bold font-mono text-slate-900 mt-0.5">
              {MOCK_EARLY_DURATION} ngày
            </p>
            <p className="text-[11px] text-rose-600 mt-0.5">7/10 công việc găng</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Đường găng (slack = 0)</p>
            <p className="text-xs font-mono font-semibold text-rose-700 mt-1.5 leading-snug">
              {MOCK_CRITICAL_PATH.join(" → ")}
            </p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Lịch khả thi mẫu (RCPSP)</p>
            <p className="text-xl font-bold font-mono text-emerald-700 mt-0.5">
              {MOCK_FEASIBLE_DURATION} ngày
            </p>
            <p className="text-[11px] text-slate-500 mt-0.5">Không vượt ngưỡng tài nguyên</p>
          </div>
          <div className="bg-white border border-slate-200 rounded-xl p-3.5 shadow-sm">
            <p className="text-[11px] font-medium text-slate-500">Ràng buộc quá tải trên ES</p>
            <p className="text-xl font-bold font-mono text-amber-600 mt-0.5">4 ngày</p>
            <p className="text-[11px] text-slate-500 mt-0.5">Ngày 9, 13, 20, 21 vượt R</p>
          </div>
        </div>

        {/* Active View */}
        {activeTab === "gantt" && (
          <GanttChart
            tasks={MOCK_SCHEDULED_TASKS.map((st) => {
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
            tasks={MOCK_SCHEDULED_TASKS}
            dependencies={MOCK_DEPENDENCIES}
            conflict={conflict}
            selectedTaskId={selectedTaskId}
            onSelectTask={setSelectedTaskId}
          />
        )}

        {activeTab === "resources" && (
          <ResourceChart
            tasks={MOCK_SCHEDULED_TASKS}
            capacities={MOCK_CAPACITIES}
            mode={scheduleMode}
            onModeChange={setScheduleMode}
          />
        )}

        {activeTab === "analytics" && <AnalyticsPanels />}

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
            Đề tài 26 · Phần việc độc lập Thành viên 4 (Lê Duy Anh — Frontend React/TypeScript & Xử lý lỗi R6).
          </span>
          <span>
            Chưa kết nối FastAPI / lõi Python / Lean 4 / bộ kiểm thử Hypothesis & Mutation testing.
          </span>
        </footer>
      </main>
    </div>
  );
}

export default App;
