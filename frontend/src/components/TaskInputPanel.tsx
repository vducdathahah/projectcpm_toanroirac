import React, { useEffect, useState } from "react";
import { Dependency, DependencyType, ResourceCapacity, TaskInput, ValidationIssue } from "../types/project";
import {
  safeParseProjectJson,
  validateDependencyInput,
  validateTaskInput,
} from "../validation/inputValidator";
import { AlertTriangle, CheckCircle2, FileJson, Plus, Trash2 } from "lucide-react";

interface TaskInputPanelProps {
  tasks: TaskInput[];
  dependencies: Dependency[];
  capacities: ResourceCapacity[];
  onTasksChange: (tasks: TaskInput[]) => void;
  onDependenciesChange: (deps: Dependency[]) => void;
  /** Gọi khi JSON thay toàn bộ dự án */
  onProjectReplaced: () => void;
}

const BAD_JSON_SAMPLE = `{
  "tasks": [
    { "id": "T1", "name": "Công việc lỗi", "duration": -4, "a": 5, "m": 3, "b": 2, "progress": 150, "resources": { "Nhân công": -2 } },
    { "id": "T1", "name": "", "duration": "abc" }
  ],
  "dependencies": [
    { "from": "T1", "to": "T1", "type": "XX", "lag": 5, "maxLag": 2 }
  ]
}`;

export const TaskInputPanel: React.FC<TaskInputPanelProps> = ({
  tasks,
  dependencies,
  capacities,
  onTasksChange,
  onDependenciesChange,
  onProjectReplaced,
}) => {
  const [newTask, setNewTask] = useState<TaskInput>({
    id: "",
    name: "",
    duration: 3,
    a: 2,
    m: 3,
    b: 5,
    dMin: 2,
    dMax: 3,
    crashCost: 15,
    progress: 0,
    resources: Object.fromEntries(capacities.map((c) => [c.name, Math.min(1, c.capacity)])),
  });

  const [newDep, setNewDep] = useState<Dependency>({
    from: tasks[0]?.id ?? "",
    to: tasks[1]?.id ?? "",
    type: "FS",
    lag: 0,
    maxLag: undefined,
  });

  // Đồng bộ danh sách tài nguyên mặc định và lựa chọn cạnh khi dữ liệu từ API tải xong
  useEffect(() => {
    if (capacities.length > 0) {
      setNewTask((prev) => {
        const nextRes: Record<string, number> = {};
        for (const c of capacities) {
          nextRes[c.name] = prev.resources[c.name] ?? Math.min(1, c.capacity);
        }
        return { ...prev, resources: nextRes };
      });
    }
  }, [capacities]);

  useEffect(() => {
    if (tasks.length >= 2) {
      setNewDep((prev) => ({
        ...prev,
        from: tasks.some((t) => t.id === prev.from) ? prev.from : tasks[0].id,
        to: tasks.some((t) => t.id === prev.to) ? prev.to : tasks[1].id,
      }));
    }
  }, [tasks]);

  const [jsonText, setJsonText] = useState("");
  const [taskIssues, setTaskIssues] = useState<ValidationIssue[]>([]);
  const [depIssues, setDepIssues] = useState<ValidationIssue[]>([]);
  const [jsonIssues, setJsonIssues] = useState<ValidationIssue[]>([]);
  const [feedback, setFeedback] = useState<string | null>(null);

  const handleAddTask = (e: React.FormEvent) => {
    e.preventDefault();
    const issues = validateTaskInput(
      newTask,
      tasks.map((t) => t.id),
      false
    );
    setTaskIssues(issues);
    if (issues.some((i) => i.severity === "error")) {
      setFeedback(null);
      return;
    }
    onTasksChange([...tasks, { ...newTask, id: newTask.id.trim(), name: newTask.name.trim() }]);
    setFeedback(
      `Đã thêm công việc "${newTask.id.trim()}" (kiểm tra R6 hợp lệ). Lịch và đường găng đang được tính lại.`
    );
    setNewTask({ ...newTask, id: "", name: "" });
  };

  const handleAddDep = (e: React.FormEvent) => {
    e.preventDefault();
    const issues = validateDependencyInput(
      newDep,
      tasks.map((t) => t.id),
      dependencies
    );
    setDepIssues(issues);
    if (issues.some((i) => i.severity === "error")) {
      setFeedback(null);
      return;
    }
    onDependenciesChange([...dependencies, newDep]);
    setFeedback(
      `Đã thêm ràng buộc ${newDep.from} → ${newDep.to} (${newDep.type}, lag=${newDep.lag}${
        newDep.maxLag !== undefined ? `, max=${newDep.maxLag}` : ""
      }).`
    );
  };

  const handleValidateJson = () => {
    const res = safeParseProjectJson(
      jsonText,
      capacities.map((c) => c.name)
    );
    setJsonIssues(res.issues);
    if (res.ok) {
      onTasksChange(res.tasks);
      onDependenciesChange(res.dependencies);
      onProjectReplaced();
      setFeedback(`Đã nạp ${res.tasks.length} công việc và ${res.dependencies.length} quan hệ từ JSON hợp lệ.`);
    } else {
      setFeedback(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-3.5 text-xs text-amber-900">
        <strong>Xử lý lỗi đầu vào (R6):</strong> Form này kiểm tra định dạng, miền giá trị, quan hệ tự lặp và đọc JSON an toàn. Mỗi thay đổi hợp lệ được gửi tới FastAPI để tính lại đường găng, phát hiện chu trình (T1) và mâu thuẫn max-lag (T5).
      </div>

      {feedback && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 text-xs text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* Form 1: Add task */}
        <form onSubmit={handleAddTask} className="bg-white border border-slate-200 rounded-xl p-4 space-y-3 shadow-sm">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <Plus className="w-4 h-4 text-indigo-600" /> Thêm công việc mới (F1, F3, F4)
          </h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <label className="space-y-1">
              <span className="text-slate-600">Mã công việc *</span>
              <input
                className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5 font-mono"
                placeholder="VD: T11"
                value={newTask.id}
                onChange={(e) => setNewTask({ ...newTask, id: e.target.value })}
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Thời lượng (ngày) *</span>
              <input
                type="number"
                step="any"
                className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5"
                value={newTask.duration}
                onChange={(e) => {
                  const val = Number(e.target.value);
                  setNewTask({ ...newTask, duration: val, dMax: val, m: val });
                }}
              />
            </label>
            <label className="space-y-1 col-span-2">
              <span className="text-slate-600">Tên công việc *</span>
              <input
                className="w-full border border-slate-300 rounded-lg px-2.5 py-1.5"
                placeholder="VD: Sơn hoàn thiện"
                value={newTask.name}
                onChange={(e) => setNewTask({ ...newTask, name: e.target.value })}
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">PERT (a / m / b)</span>
              <div className="flex gap-1">
                <input type="number" step="any" className="w-full border border-slate-300 rounded px-1.5 py-1" value={newTask.a} onChange={(e) => setNewTask({ ...newTask, a: Number(e.target.value) })} />
                <input type="number" step="any" className="w-full border border-slate-300 rounded px-1.5 py-1" value={newTask.m} onChange={(e) => setNewTask({ ...newTask, m: Number(e.target.value) })} />
                <input type="number" step="any" className="w-full border border-slate-300 rounded px-1.5 py-1" value={newTask.b} onChange={(e) => setNewTask({ ...newTask, b: Number(e.target.value) })} />
              </div>
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Rút ngắn d_min / d_max</span>
              <div className="flex gap-1">
                <input type="number" step="any" className="w-full border border-slate-300 rounded px-1.5 py-1" value={newTask.dMin} onChange={(e) => setNewTask({ ...newTask, dMin: Number(e.target.value) })} />
                <input type="number" step="any" className="w-full border border-slate-300 rounded px-1.5 py-1" value={newTask.dMax} onChange={(e) => setNewTask({ ...newTask, dMax: Number(e.target.value) })} />
              </div>
            </label>
            {capacities.length > 0 && (
              <div className="space-y-1 col-span-2">
                <span className="text-slate-600">Nhu cầu tài nguyên (F6)</span>
                <div className="grid grid-cols-2 gap-2.5">
                  {capacities.map((c) => (
                    <label key={c.name} className="flex items-center gap-2">
                      <span className="flex-1 text-slate-500">{c.name} (≤ {c.capacity})</span>
                      <input
                        type="number"
                        min={0}
                        max={c.capacity}
                        step={1}
                        className="w-16 border border-slate-300 rounded px-1.5 py-1"
                        value={newTask.resources[c.name] ?? 0}
                        onChange={(e) =>
                          setNewTask({
                            ...newTask,
                            resources: { ...newTask.resources, [c.name]: Number(e.target.value) },
                          })
                        }
                      />
                    </label>
                  ))}
                </div>
              </div>
            )}
          </div>
          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={() => {
                const bad: TaskInput = { ...newTask, id: "T1", name: "", duration: -3, a: 5, m: 3, b: 2, progress: 120 };
                setTaskIssues(validateTaskInput(bad, tasks.map((t) => t.id), false));
              }}
              className="text-xs text-amber-700 hover:underline"
            >
              Thử kiểm tra dữ liệu lỗi (R6)
            </button>
            <button type="submit" className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium rounded-lg">
              Kiểm tra & Thêm
            </button>
          </div>
          {taskIssues.length > 0 && (
            <div className="bg-rose-50 border border-rose-200 rounded-lg p-2.5 space-y-1 text-[11px] text-rose-800">
              {taskIssues.map((it, idx) => (
                <div key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-rose-600" />
                  <span><strong>{it.field}:</strong> {it.message}</span>
                </div>
              ))}
            </div>
          )}
        </form>

        {/* Form 2: Add dependency (FS/SS/FF/SF + max-lag) */}
        <form onSubmit={handleAddDep} className="bg-white border border-slate-200 rounded-xl p-4 space-y-3 shadow-sm">
          <h3 className="font-semibold text-sm text-slate-800">
            Thêm quan hệ phụ thuộc & độ trễ tối đa (F1, F7)
          </h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <label className="space-y-1">
              <span className="text-slate-600">Tiền nhiệm (From)</span>
              <select
                className="w-full border border-slate-300 rounded-lg px-2 py-1.5 font-mono"
                value={newDep.from}
                onChange={(e) => setNewDep({ ...newDep, from: e.target.value })}
              >
                {tasks.map((t) => (
                  <option key={t.id} value={t.id}>{t.id} — {t.name}</option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Kế nhiệm (To)</span>
              <select
                className="w-full border border-slate-300 rounded-lg px-2 py-1.5 font-mono"
                value={newDep.to}
                onChange={(e) => setNewDep({ ...newDep, to: e.target.value })}
              >
                {tasks.map((t) => (
                  <option key={t.id} value={t.id}>{t.id} — {t.name}</option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Loại quan hệ</span>
              <select
                className="w-full border border-slate-300 rounded-lg px-2 py-1.5 font-mono"
                value={newDep.type}
                onChange={(e) => setNewDep({ ...newDep, type: e.target.value as DependencyType })}
              >
                <option value="FS">FS (Finish-to-Start)</option>
                <option value="SS">SS (Start-to-Start)</option>
                <option value="FF">FF (Finish-to-Finish)</option>
                <option value="SF">SF (Start-to-Finish)</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Lag / Max-lag (F7, tùy chọn)</span>
              <div className="flex gap-1">
                <input
                  type="number"
                  className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
                  placeholder="Lag"
                  value={newDep.lag}
                  onChange={(e) => setNewDep({ ...newDep, lag: Number(e.target.value) })}
                />
                <input
                  type="number"
                  className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
                  placeholder="Max"
                  value={newDep.maxLag ?? ""}
                  onChange={(e) =>
                    setNewDep({
                      ...newDep,
                      maxLag: e.target.value === "" ? undefined : Number(e.target.value),
                    })
                  }
                />
              </div>
            </label>
          </div>
          <div className="flex justify-end pt-1">
            <button type="submit" className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-medium rounded-lg">
              Kiểm tra & Thêm quan hệ
            </button>
          </div>
          {depIssues.length > 0 && (
            <div className="bg-rose-50 border border-rose-200 rounded-lg p-2.5 space-y-1 text-[11px] text-rose-800">
              {depIssues.map((it, idx) => (
                <div key={idx} className="flex items-start gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-rose-600" />
                  <span>{it.message}</span>
                </div>
              ))}
            </div>
          )}
        </form>
      </div>

      {/* Safe JSON Import (R6) */}
      <div className="bg-white border border-slate-200 rounded-xl p-4 space-y-3 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold text-sm text-slate-800 flex items-center gap-2">
            <FileJson className="w-4 h-4 text-indigo-600" /> Nhập dữ liệu JSON an toàn (Kiểm thử R6)
          </h3>
          <div className="flex gap-2 text-xs">
            <button
              onClick={() => setJsonText(BAD_JSON_SAMPLE)}
              className="px-2.5 py-1 rounded-lg border border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100"
            >
              Nạp JSON lỗi mẫu
            </button>
            <button
              onClick={() => setJsonText("{ sai cú pháp JSON :::")}
              className="px-2.5 py-1 rounded-lg border border-rose-300 bg-rose-50 text-rose-700 hover:bg-rose-100"
            >
              Nạp JSON gãy cú pháp
            </button>
            <button
              onClick={handleValidateJson}
              className="px-3 py-1 rounded-lg bg-slate-800 text-white hover:bg-slate-900"
            >
              Kiểm tra & Nhập
            </button>
          </div>
        </div>
        <textarea
          rows={5}
          className="w-full border border-slate-300 rounded-lg p-2.5 font-mono text-xs bg-slate-50"
          placeholder='{"tasks": [...], "dependencies": [...]}'
          value={jsonText}
          onChange={(e) => setJsonText(e.target.value)}
        />
        {jsonIssues.length > 0 && (
          <div className="bg-rose-50 border border-rose-200 rounded-lg p-3 space-y-1 text-[11px] text-rose-800 max-h-48 overflow-y-auto">
            <p className="font-semibold mb-1">Phát hiện {jsonIssues.length} vấn đề dữ liệu (ứng dụng không bị dừng đột ngột):</p>
            {jsonIssues.map((it, i) => (
              <div key={i} className="font-mono">
                • [{it.severity.toUpperCase()}] {it.field}: {it.message}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Current local task list */}
      <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
        <div className="px-4 py-2.5 border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-700">
          Danh sách công việc hiện tại ({tasks.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
              <tr>
                <th className="px-3 py-2">Mã</th>
                <th className="px-3 py-2">Tên công việc</th>
                <th className="px-3 py-2 text-right">d</th>
                <th className="px-3 py-2 text-center">PERT (a/m/b)</th>
                <th className="px-3 py-2 text-center">Rút ngắn</th>
                <th className="px-3 py-2 text-right">%</th>
                <th className="px-3 py-2 text-center">Xóa</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tasks.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-mono font-semibold text-slate-800">{t.id}</td>
                  <td className="px-3 py-2 text-slate-700">{t.name}</td>
                  <td className="px-3 py-2 text-right font-mono">{t.duration}</td>
                  <td className="px-3 py-2 text-center font-mono text-slate-600">{t.a}/{t.m}/{t.b}</td>
                  <td className="px-3 py-2 text-center font-mono text-slate-600">[{t.dMin}–{t.dMax}] · {t.crashCost}tr</td>
                  <td className="px-3 py-2 text-right font-mono">
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={t.progress}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        if (!Number.isFinite(val) || val < 0 || val > 100) {
                          setTaskIssues([
                            {
                              field: `progress (${t.id})`,
                              taskId: t.id,
                              message: "Phần trăm tiến độ thực tế (F5) phải nằm trong [0, 100].",
                              severity: "error",
                            },
                          ]);
                          return;
                        }
                        setTaskIssues([]);
                        onTasksChange(tasks.map((x) => (x.id === t.id ? { ...x, progress: val, remaining: undefined } : x)));
                        setFeedback(`Đã cập nhật tiến độ ${t.id} = ${val}%. Lịch theo thực tế được tính lại; xem và chỉnh chi tiết ở tab Tiến độ thực tế (F5).`);
                      }}
                      className="w-14 text-right border border-slate-300 rounded px-1.5 py-0.5 text-xs font-mono"
                    />%
                  </td>
                  <td className="px-3 py-2 text-center">
                    <button
                      onClick={() => {
                        onTasksChange(tasks.filter((x) => x.id !== t.id));
                        onDependenciesChange(dependencies.filter((d) => d.from !== t.id && d.to !== t.id));
                      }}
                      className="text-slate-400 hover:text-rose-600"
                      title="Xóa công việc"
                    >
                      <Trash2 className="w-3.5 h-3.5 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
