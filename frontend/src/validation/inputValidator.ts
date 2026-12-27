import { Dependency, DependencyType, TaskInput, ValidationIssue } from "../types/project";

const VALID_DEP_TYPES: readonly DependencyType[] = ["FS", "SS", "FF", "SF"];
const ID_REGEX = /^[A-Za-z0-9_-]{1,20}$/;

/**
 * Kiểm tra hợp lệ đầu vào ở phía giao diện (Yêu cầu R6 — Khả dụng).
 * Lưu ý: KHÔNG chứa thuật toán phát hiện chu trình tổng quát (DFS/Bellman-Ford),
 * vì phần đó thuộc lõi thuật toán của Thành viên 2 (T1, T5).
 * Ở đây chỉ kiểm tra tính hợp lệ cấu trúc, miền giá trị và tự lặp trực tiếp (from === to).
 */
export function validateTaskInput(
  task: TaskInput,
  existingIds: string[],
  isEdit = false
): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const trimmedId = task.id.trim();

  if (!trimmedId) {
    issues.push({ field: "id", message: "Mã công việc không được để trống.", severity: "error" });
  } else if (!ID_REGEX.test(trimmedId)) {
    issues.push({
      field: "id",
      taskId: trimmedId,
      message: "Mã công việc chỉ được gồm chữ cái, số, dấu gạch dưới hoặc gạch ngang (tối đa 20 ký tự).",
      severity: "error",
    });
  } else if (!isEdit && existingIds.includes(trimmedId)) {
    issues.push({
      field: "id",
      taskId: trimmedId,
      message: `Mã công việc "${trimmedId}" đã tồn tại. Vui lòng chọn mã khác.`,
      severity: "error",
    });
  }

  if (!task.name.trim()) {
    issues.push({
      field: "name",
      taskId: trimmedId,
      message: "Tên công việc không được để trống.",
      severity: "error",
    });
  }

  if (!Number.isFinite(task.duration) || task.duration < 0) {
    issues.push({
      field: "duration",
      taskId: trimmedId,
      message: "Thời lượng phải là số thực hữu hạn không âm (≥ 0).",
      severity: "error",
    });
  }

  if (!Number.isFinite(task.a) || !Number.isFinite(task.m) || !Number.isFinite(task.b)) {
    issues.push({
      field: "pert",
      taskId: trimmedId,
      message: "Ước lượng PERT (a, m, b) phải là số hợp lệ.",
      severity: "error",
    });
  } else if (task.a < 0 || task.a > task.m || task.m > task.b) {
    issues.push({
      field: "pert",
      taskId: trimmedId,
      message: `Thứ tự PERT không hợp lệ: cần 0 ≤ a (${task.a}) ≤ m (${task.m}) ≤ b (${task.b}).`,
      severity: "error",
    });
  }

  if (
    !Number.isFinite(task.dMin) ||
    !Number.isFinite(task.dMax) ||
    task.dMin < 0 ||
    task.dMin > task.dMax ||
    (Number.isFinite(task.duration) && task.dMin > task.duration)
  ) {
    issues.push({
      field: "crashing",
      taskId: trimmedId,
      message: "Miền rút ngắn tiến độ không hợp lệ: cần 0 ≤ d_min ≤ min(duration, d_max).",
      severity: "error",
    });
  }

  if (!Number.isFinite(task.crashCost) || task.crashCost < 0) {
    issues.push({
      field: "crashCost",
      taskId: trimmedId,
      message: "Chi phí rút ngắn tiến độ phải ≥ 0.",
      severity: "error",
    });
  }

  if (!Number.isFinite(task.progress) || task.progress < 0 || task.progress > 100) {
    issues.push({
      field: "progress",
      taskId: trimmedId,
      message: "Phần trăm tiến độ thực tế phải nằm trong [0, 100].",
      severity: "error",
    });
  }

  for (const [resName, qty] of Object.entries(task.resources)) {
    if (!Number.isFinite(qty) || qty < 0) {
      issues.push({
        field: `resource:${resName}`,
        taskId: trimmedId,
        message: `Nhu cầu tài nguyên "${resName}" không được âm hoặc NaN.`,
        severity: "error",
      });
    }
  }

  return issues;
}

export function validateDependencyInput(
  dep: Dependency,
  taskIds: string[],
  existingDeps: Dependency[]
): ValidationIssue[] {
  const issues: ValidationIssue[] = [];

  if (!taskIds.includes(dep.from)) {
    issues.push({
      field: "from",
      message: `Công việc tiền nhiệm "${dep.from}" không tồn tại.`,
      severity: "error",
    });
  }

  if (!taskIds.includes(dep.to)) {
    issues.push({
      field: "to",
      message: `Công việc kế nhiệm "${dep.to}" không tồn tại.`,
      severity: "error",
    });
  }

  if (dep.from && dep.to && dep.from === dep.to) {
    issues.push({
      field: "selfLoop",
      message: `Phát hiện tự lặp trực tiếp (${dep.from} → ${dep.to}). Một công việc không thể phụ thuộc vào chính nó.`,
      severity: "error",
    });
  }

  if (!VALID_DEP_TYPES.includes(dep.type)) {
    issues.push({
      field: "type",
      message: `Kiểu quan hệ "${String(dep.type)}" không hợp lệ. Chỉ chấp nhận: FS, SS, FF, SF.`,
      severity: "error",
    });
  }

  if (!Number.isFinite(dep.lag)) {
    issues.push({
      field: "lag",
      message: "Độ trễ (lag) phải là một số hữu hạn.",
      severity: "error",
    });
  }

  if (dep.maxLag !== undefined) {
    if (!Number.isFinite(dep.maxLag)) {
      issues.push({
        field: "maxLag",
        message: "Độ trễ tối đa (maxLag) phải là số hữu hạn.",
        severity: "error",
      });
    } else if (Number.isFinite(dep.lag) && dep.maxLag < dep.lag) {
      issues.push({
        field: "maxLag",
        message: `Ràng buộc độ trễ mâu thuẫn cục bộ: maxLag (${dep.maxLag}) < lag tối thiểu (${dep.lag}).`,
        severity: "error",
      });
    }
  }

  const duplicated = existingDeps.some(
    (d) => d.from === dep.from && d.to === dep.to && d.type === dep.type
  );
  if (duplicated) {
    issues.push({
      field: "duplicate",
      message: `Quan hệ ${dep.from} → ${dep.to} (${dep.type}) đã tồn tại.`,
      severity: "warning",
    });
  }

  return issues;
}

export interface SafeImportResult {
  tasks: TaskInput[];
  dependencies: Dependency[];
  issues: ValidationIssue[];
  ok: boolean;
}

/**
 * Bộ đọc JSON an toàn (R6): không bao giờ ném ngoại lệ làm sập giao diện.
 */
export function safeParseProjectJson(rawText: string, resourceNames: string[]): SafeImportResult {
  const issues: ValidationIssue[] = [];

  if (!rawText.trim()) {
    return {
      tasks: [],
      dependencies: [],
      issues: [{ field: "json", message: "Nội dung JSON trống.", severity: "error" }],
      ok: false,
    };
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(rawText);
  } catch (err) {
    return {
      tasks: [],
      dependencies: [],
      issues: [
        {
          field: "json",
          message: `Sai cú pháp JSON: ${err instanceof Error ? err.message : "Không thể phân tích chuỗi."}`,
          severity: "error",
        },
      ],
      ok: false,
    };
  }

  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    return {
      tasks: [],
      dependencies: [],
      issues: [{ field: "json", message: "Cấu trúc gốc phải là đối tượng JSON chứa mảng tasks và dependencies.", severity: "error" }],
      ok: false,
    };
  }

  const obj = parsed as Record<string, unknown>;
  if (!Array.isArray(obj.tasks)) {
    issues.push({ field: "tasks", message: "Thiếu trường mảng 'tasks' hợp lệ.", severity: "error" });
  }
  if (obj.dependencies !== undefined && !Array.isArray(obj.dependencies)) {
    issues.push({ field: "dependencies", message: "Trường 'dependencies' phải là một mảng.", severity: "error" });
  }

  if (issues.length > 0) {
    return { tasks: [], dependencies: [], issues, ok: false };
  }

  const tasks: TaskInput[] = [];
  const seenIds: string[] = [];

  for (let i = 0; i < (obj.tasks as unknown[]).length; i++) {
    const raw = (obj.tasks as unknown[])[i];
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      issues.push({ field: `tasks[${i}]`, message: `Phần tử thứ ${i + 1} không phải đối tượng công việc.`, severity: "error" });
      continue;
    }
    const r = raw as Record<string, unknown>;
    const candidate: TaskInput = {
      id: typeof r.id === "string" ? r.id : "",
      name: typeof r.name === "string" ? r.name : "",
      duration: Number(r.duration),
      a: r.a !== undefined ? Number(r.a) : Number(r.duration),
      m: r.m !== undefined ? Number(r.m) : Number(r.duration),
      b: r.b !== undefined ? Number(r.b) : Number(r.duration),
      dMin: r.dMin !== undefined ? Number(r.dMin) : Number(r.duration),
      dMax: r.dMax !== undefined ? Number(r.dMax) : Number(r.duration),
      crashCost: r.crashCost !== undefined ? Number(r.crashCost) : 0,
      progress: r.progress !== undefined ? Number(r.progress) : 0,
      resources:
        r.resources && typeof r.resources === "object" && !Array.isArray(r.resources)
          ? Object.fromEntries(
              Object.entries(r.resources as Record<string, unknown>).map(([k, v]) => [k, Number(v)])
            )
          : {},
    };
    const taskIssues = validateTaskInput(candidate, seenIds, false);
    issues.push(...taskIssues.map((it) => ({ ...it, field: `tasks[${i}].${it.field}` })));
    if (candidate.id.trim() && !seenIds.includes(candidate.id.trim())) {
      seenIds.push(candidate.id.trim());
    }
    const unknown = Object.keys(candidate.resources).filter((k) => !resourceNames.includes(k));
    if (unknown.length > 0) {
      issues.push({
        field: `tasks[${i}].resources`,
        taskId: candidate.id,
        message: `Tài nguyên ${unknown.map((k) => `"${k}"`).join(", ")} không có trong dự án (${resourceNames.join(", ")}) nên sẽ bị bỏ qua.`,
        severity: "warning",
      });
    }
    tasks.push(candidate);
  }

  const dependencies: Dependency[] = [];
  if (Array.isArray(obj.dependencies)) {
    for (let i = 0; i < obj.dependencies.length; i++) {
      const raw = obj.dependencies[i];
      if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
        issues.push({ field: `dependencies[${i}]`, message: `Quan hệ thứ ${i + 1} không hợp lệ.`, severity: "error" });
        continue;
      }
      const r = raw as Record<string, unknown>;
      const dep: Dependency = {
        from: typeof r.from === "string" ? r.from : "",
        to: typeof r.to === "string" ? r.to : "",
        type: (typeof r.type === "string" ? r.type : "FS") as DependencyType,
        lag: r.lag !== undefined ? Number(r.lag) : 0,
        maxLag: r.maxLag !== undefined ? Number(r.maxLag) : undefined,
      };
      const depIssues = validateDependencyInput(dep, seenIds, dependencies);
      issues.push(...depIssues.map((it) => ({ ...it, field: `dependencies[${i}].${it.field}` })));
      dependencies.push(dep);
    }
  }

  const hasError = issues.some((it) => it.severity === "error");
  return { tasks, dependencies, issues, ok: !hasError };
}
