import React, { useEffect, useMemo, useRef, useState } from "react";
import { ConflictError, Dependency, ScheduledTask } from "../types/project";
import { INITIAL_NODE_POSITIONS } from "../data/mockFixtures";
import { AlertTriangle, GitFork, RotateCcw, ZoomIn, ZoomOut } from "lucide-react";

interface NetworkDiagramProps {
  tasks: ScheduledTask[];
  dependencies: Dependency[];
  conflict?: ConflictError | null;
  selectedTaskId?: string | null;
  onSelectTask?: (taskId: string) => void;
}

const NODE_W = 148;
const NODE_H = 74;
const EPS = 1e-6;

/** Tính bố cục phân tầng cho các công việc chưa có tọa độ mặc định (khi thêm mới / nhập JSON). */
function computeAutoLayout(
  tasks: ScheduledTask[],
  dependencies: Dependency[]
): Record<string, { x: number; y: number }> {
  const layout: Record<string, { x: number; y: number }> = { ...INITIAL_NODE_POSITIONS };
  const ids = tasks.map((t) => t.id);
  const allKnown = ids.length > 0 && ids.every((id) => layout[id] !== undefined);
  if (allKnown) return layout;

  const idSet = new Set(ids);
  const indeg = new Map<string, number>();
  const adj = new Map<string, string[]>();
  const level = new Map<string, number>();
  for (const id of ids) {
    indeg.set(id, 0);
    adj.set(id, []);
    level.set(id, 0);
  }
  for (const d of dependencies) {
    if (idSet.has(d.from) && idSet.has(d.to) && d.from !== d.to) {
      adj.get(d.from)?.push(d.to);
      indeg.set(d.to, (indeg.get(d.to) ?? 0) + 1);
    }
  }
  const queue = ids.filter((id) => (indeg.get(id) ?? 0) === 0);
  const visited = new Set<string>();
  while (queue.length > 0) {
    const u = queue.shift()!;
    visited.add(u);
    const lu = level.get(u) ?? 0;
    for (const v of adj.get(u) ?? []) {
      level.set(v, Math.max(level.get(v) ?? 0, lu + 1));
      const nextDeg = (indeg.get(v) ?? 1) - 1;
      indeg.set(v, nextDeg);
      if (nextDeg === 0) queue.push(v);
    }
  }
  // Với node nằm trong chu trình chưa được xếp tầng, gán tầng mặc định theo thứ tự
  let maxLv = Math.max(0, ...Array.from(level.values()));
  ids.forEach((id) => {
    if (!visited.has(id)) level.set(id, maxLv);
  });

  const layers = new Map<number, string[]>();
  for (const id of ids) {
    const lv = level.get(id) ?? 0;
    const col = layers.get(lv) ?? [];
    col.push(id);
    layers.set(lv, col);
  }

  const out: Record<string, { x: number; y: number }> = {};
  maxLv = Math.max(0, ...Array.from(layers.keys()));
  for (let lv = 0; lv <= maxLv; lv++) {
    const col = layers.get(lv) ?? [];
    col.forEach((id, rowIdx) => {
      out[id] = { x: 60 + lv * 200, y: 60 + rowIdx * 120 };
    });
  }
  return out;
}

export const NetworkDiagram: React.FC<NetworkDiagramProps> = ({
  tasks,
  dependencies,
  conflict,
  selectedTaskId,
  onSelectTask,
}) => {
  const defaultPositions = useMemo(
    () => computeAutoLayout(tasks, dependencies),
    [tasks, dependencies]
  );
  const [positions, setPositions] = useState<Record<string, { x: number; y: number }>>(
    INITIAL_NODE_POSITIONS
  );

  // Bổ sung tọa độ tự động khi xuất hiện công việc mới chưa có vị trí
  useEffect(() => {
    setPositions((prev) => {
      let changed = false;
      const next = { ...prev };
      for (const t of tasks) {
        if (!next[t.id] && defaultPositions[t.id]) {
          next[t.id] = defaultPositions[t.id];
          changed = true;
        }
      }
      return changed ? next : prev;
    });
  }, [tasks, defaultPositions]);
  const [zoom, setZoom] = useState(0.88);
  const [pan, setPan] = useState({ x: 20, y: 20 });
  const [draggingNode, setDraggingNode] = useState<string | null>(null);
  const [isPanning, setIsPanning] = useState(false);
  const dragStartRef = useRef<{
    x: number;
    y: number;
    origX: number;
    origY: number;
    nodeId: string | null;
  } | null>(null);

  const taskMap = Object.fromEntries(tasks.map((t) => [t.id, t]));
  const selectedTask = selectedTaskId ? taskMap[selectedTaskId] : null;

  // Build effective edge list including simulated conflict edge
  const displayedEdges: Array<{
    key: string;
    from: string;
    to: string;
    label: string;
    isCriticalEdge: boolean;
    isConflictEdge: boolean;
    isMaxLag: boolean;
  }> = dependencies.map((d, idx) => {
    const u = taskMap[d.from];
    const v = taskMap[d.to];
    const isCrit =
      !conflict &&
      Boolean(u?.isCritical && v?.isCritical && Math.abs(u.ef + d.lag - v.es) < EPS);
    const conflictMatch = conflict?.cycleEdges.find(
      (ce) => ce.from === d.from && ce.to === d.to
    );
    return {
      key: `${d.from}-${d.to}-${idx}`,
      from: d.from,
      to: d.to,
      label: conflictMatch
        ? conflictMatch.weightLabel
        : d.maxLag !== undefined
        ? `${d.type} +${d.lag} | max ${d.maxLag}`
        : `${d.type}${d.lag !== 0 ? ` ${d.lag > 0 ? `+${d.lag}` : d.lag}` : ""}`,
      isCriticalEdge: isCrit,
      isConflictEdge: Boolean(conflictMatch),
      isMaxLag: d.maxLag !== undefined,
    };
  });

  if (conflict) {
    conflict.cycleEdges.forEach((ce, idx) => {
      const exists = displayedEdges.some((e) => e.from === ce.from && e.to === ce.to);
      if (!exists) {
        displayedEdges.push({
          key: `conflict-${idx}`,
          from: ce.from,
          to: ce.to,
          label: ce.weightLabel,
          isCriticalEdge: false,
          isConflictEdge: true,
          isMaxLag: conflict.code === "MAX_LAG_CONFLICT",
        });
      }
    });
  }

  const handleSvgMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    if (e.button !== 0 || draggingNode) return;
    setIsPanning(true);
    dragStartRef.current = { x: e.clientX, y: e.clientY, origX: pan.x, origY: pan.y, nodeId: null };
  };

  const handleNodeMouseDown = (e: React.MouseEvent, id: string) => {
    if (e.button !== 0) return;
    e.stopPropagation();
    const pos = positions[id] ?? { x: 100, y: 100 };
    setDraggingNode(id);
    onSelectTask?.(id);
    dragStartRef.current = { x: e.clientX, y: e.clientY, origX: pos.x, origY: pos.y, nodeId: id };
  };

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const start = dragStartRef.current;
    if (!start) return;
    // Nếu chuột đã thả ở ngoài vùng SVG thì kết thúc thao tác kéo ngay để tránh dính kéo
    if (e.buttons === 0) {
      handleMouseUp();
      return;
    }
    const dx = e.clientX - start.x;
    const dy = e.clientY - start.y;
    const nodeId = start.nodeId;
    if (nodeId !== null) {
      // Chụp trước tọa độ cục bộ để React updater không bao giờ đọc ref sau khi đã bị reset thành null
      const nextX = start.origX + dx / zoom;
      const nextY = start.origY + dy / zoom;
      setPositions((prev) => ({
        ...prev,
        [nodeId]: { x: nextX, y: nextY },
      }));
    } else {
      const nextPanX = start.origX + dx;
      const nextPanY = start.origY + dy;
      setPan({ x: nextPanX, y: nextPanY });
    }
  };

  const handleMouseUp = () => {
    setDraggingNode(null);
    setIsPanning(false);
    dragStartRef.current = null;
  };

  const resetView = () => {
    setPositions(defaultPositions);
    setZoom(0.88);
    setPan({ x: 20, y: 20 });
  };

  return (
    <div className="bg-white border border-slate-200 rounded-xl shadow-sm overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <GitFork className="w-4 h-4 text-indigo-600" />
          <h2 className="font-semibold text-slate-800 text-sm">
            Sơ đồ mạng tương tác (Activity-on-Node — kéo thả đỉnh, cuộn/kéo khung nhìn)
          </h2>
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          <button
            onClick={() => setZoom((z) => Math.max(0.45, +(z - 0.12).toFixed(2)))}
            className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-600"
            title="Thu nhỏ"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <span className="px-2 font-mono text-slate-600 w-12 text-center">
            {Math.round(zoom * 100)}%
          </span>
          <button
            onClick={() => setZoom((z) => Math.min(1.6, +(z + 0.12).toFixed(2)))}
            className="p-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-600"
            title="Phóng to"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={resetView}
            className="ml-1 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 text-slate-600 inline-flex items-center gap-1"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Đặt lại
          </button>
        </div>
      </div>

      {conflict && (
        <div className="px-4 py-3 bg-rose-50 border-b border-rose-200 flex items-start gap-2.5 text-xs text-rose-800">
          <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">
              {conflict.title}
              {conflict.totalWeightLabel ? ` — Tổng trọng số chu trình: ${conflict.totalWeightLabel}` : ""}
            </p>
            <p className="mt-0.5 text-rose-700">{conflict.explanation}</p>
            <p className="mt-1 font-mono text-[11px] text-rose-900">
              Chu trình:{" "}
              {conflict.cycleNodes.length > 1 &&
              conflict.cycleNodes[0] === conflict.cycleNodes[conflict.cycleNodes.length - 1]
                ? conflict.cycleNodes.join(" → ")
                : [...conflict.cycleNodes, conflict.cycleNodes[0]].filter(Boolean).join(" → ")}
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_260px]">
        <div className="relative bg-slate-50/50 h-[440px] overflow-hidden select-none">
          <svg
            className={`w-full h-full ${isPanning ? "cursor-grabbing" : "cursor-grab"}`}
            onMouseDown={handleSvgMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
          >
            <defs>
              <marker id="arrow-normal" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
                <polygon points="0 0, 8 3.5, 0 7" fill="#64748b" />
              </marker>
              <marker id="arrow-crit" markerWidth="8" markerHeight="8" refX="7" refY="3.5" orient="auto">
                <polygon points="0 0, 8 3.5, 0 7" fill="#e11d48" />
              </marker>
              <marker id="arrow-conflict" markerWidth="9" markerHeight="9" refX="7" refY="3.5" orient="auto">
                <polygon points="0 0, 9 3.5, 0 7" fill="#b45309" />
              </marker>
              <pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">
                <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#e2e8f0" strokeWidth="0.8" />
              </pattern>
            </defs>

            <rect width="100%" height="100%" fill="url(#grid)" />

            <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
              {/* Edges */}
              {displayedEdges.map((edge) => {
                const p1 = positions[edge.from];
                const p2 = positions[edge.to];
                if (!p1 || !p2) return null;

                const isBackEdge = p2.x < p1.x;
                const sx = isBackEdge ? p1.x + NODE_W / 2 : p1.x + NODE_W;
                const sy = isBackEdge ? p1.y + NODE_H : p1.y + NODE_H / 2;
                const tx = isBackEdge ? p2.x + NODE_W / 2 : p2.x;
                const ty = isBackEdge ? p2.y + NODE_H : p2.y + NODE_H / 2;

                const dPath = isBackEdge
                  ? `M ${sx} ${sy} C ${sx} ${sy + 95}, ${tx} ${ty + 95}, ${tx} ${ty}`
                  : `M ${sx} ${sy} C ${sx + 38} ${sy}, ${tx - 38} ${ty}, ${tx} ${ty}`;

                const lx = (sx + tx) / 2;
                const ly = isBackEdge ? Math.max(sy, ty) + 74 : (sy + ty) / 2 - 6;

                const stroke = edge.isConflictEdge
                  ? "#b45309"
                  : edge.isCriticalEdge
                  ? "#e11d48"
                  : edge.isMaxLag
                  ? "#7c3aed"
                  : "#94a3b8";

                const marker = edge.isConflictEdge
                  ? "url(#arrow-conflict)"
                  : edge.isCriticalEdge
                  ? "url(#arrow-crit)"
                  : "url(#arrow-normal)";

                return (
                  <g key={edge.key}>
                    <path
                      d={dPath}
                      fill="none"
                      stroke={stroke}
                      strokeWidth={edge.isConflictEdge ? 3 : edge.isCriticalEdge ? 2.5 : 1.5}
                      strokeDasharray={edge.isMaxLag || edge.isConflictEdge ? "6 4" : undefined}
                      markerEnd={marker}
                    />
                    <g transform={`translate(${lx}, ${ly})`}>
                      <rect
                        x={-Math.max(56, edge.label.length * 6.5 + 14) / 2}
                        y={-9}
                        width={Math.max(56, edge.label.length * 6.5 + 14)}
                        height={15}
                        rx={4}
                        fill={edge.isConflictEdge ? "#fef3c7" : "#ffffff"}
                        stroke={edge.isConflictEdge ? "#d97706" : "#e2e8f0"}
                        strokeWidth={0.8}
                      />
                      <text
                        x={0}
                        y={2}
                        textAnchor="middle"
                        fontSize={9.5}
                        fontFamily="monospace"
                        fill={edge.isConflictEdge ? "#92400e" : edge.isMaxLag ? "#6d28d9" : "#475569"}
                      >
                        {edge.label}
                      </text>
                    </g>
                  </g>
                );
              })}

              {/* Nodes */}
              {tasks.map((t) => {
                const pos = positions[t.id] ?? { x: 40, y: 40 };
                const inConflict = Boolean(conflict?.cycleNodes.includes(t.id));
                const isSelected = selectedTaskId === t.id;
                const borderColor = inConflict
                  ? "#d97706"
                  : t.isCritical && !conflict
                  ? "#e11d48"
                  : isSelected
                  ? "#4f46e5"
                  : "#cbd5e1";

                const headerBg = inConflict
                  ? "#fef3c7"
                  : t.isCritical && !conflict
                  ? "#ffe4e6"
                  : "#f1f5f9";

                return (
                  <g
                    key={t.id}
                    transform={`translate(${pos.x}, ${pos.y})`}
                    onMouseDown={(e) => handleNodeMouseDown(e, t.id)}
                    className="cursor-move"
                  >
                    <rect
                      width={NODE_W}
                      height={NODE_H}
                      rx={8}
                      fill="#ffffff"
                      stroke={borderColor}
                      strokeWidth={isSelected || inConflict || (t.isCritical && !conflict) ? 2.2 : 1.2}
                    />
                    <rect width={NODE_W} height={22} rx={8} fill={headerBg} />
                    <rect y={12} width={NODE_W} height={10} fill={headerBg} />
                    <text
                      x={8}
                      y={15}
                      fontSize={11}
                      fontWeight={700}
                      fontFamily="monospace"
                      fill={inConflict ? "#92400e" : t.isCritical && !conflict ? "#be123c" : "#1e293b"}
                    >
                      {t.id}
                    </text>
                    <text x={NODE_W - 8} y={15} textAnchor="end" fontSize={10} fontFamily="monospace" fill="#475569">
                      d={t.duration}
                    </text>

                    <text x={8} y={39} fontSize={10} fill="#334155">
                      {t.name.length > 21 ? `${t.name.slice(0, 20)}…` : t.name}
                    </text>

                    {/* ES / EF và Total Float / Free Float */}
                    <line x1={0} y1={48} x2={NODE_W} y2={48} stroke="#e2e8f0" strokeWidth={0.8} />
                    <text x={8} y={63} fontSize={9.5} fontFamily="monospace" fill="#475569">
                      ES:{t.es} EF:{t.ef}
                    </text>
                    <text
                      x={NODE_W - 8}
                      y={63}
                      textAnchor="end"
                      fontSize={9.5}
                      fontFamily="monospace"
                      fontWeight={600}
                      fill={Math.abs(t.slack) < EPS ? "#e11d48" : "#d97706"}
                    >
                      {t.slack}/{t.freeFloat}
                    </text>
                  </g>
                );
              })}
            </g>
          </svg>

          <div className="absolute bottom-2.5 left-2.5 flex flex-wrap gap-2 bg-white/95 border border-slate-200 rounded-lg px-2.5 py-1.5 text-[10px] text-slate-600 shadow-sm">
            <span className="inline-flex items-center gap-1">
              <span className="w-3 h-0.5 bg-rose-600 inline-block" /> Đường găng
            </span>
            <span className="font-mono">x/y = TF/FF</span>
            <span className="inline-flex items-center gap-1">
              <span className="w-3 h-0.5 border-t-2 border-dashed border-violet-600 inline-block" /> Max-lag (F7)
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-3 h-0.5 border-t-2 border-dashed border-amber-600 inline-block" /> Chu trình lỗi
            </span>
          </div>
        </div>

        {/* Side inspector */}
        <div className="border-t lg:border-t-0 lg:border-l border-slate-200 p-4 bg-white text-xs">
          <h3 className="font-semibold text-slate-800 mb-3">Chi tiết công việc</h3>
          {selectedTask ? (
            <div className="space-y-3">
              <div>
                <span
                  className={`inline-block px-2 py-0.5 rounded font-mono text-[11px] font-semibold mb-1 ${
                    selectedTask.isCritical
                      ? "bg-rose-100 text-rose-700"
                      : "bg-indigo-100 text-indigo-700"
                  }`}
                >
                  {selectedTask.id} {selectedTask.isCritical ? "· GĂNG" : "· CÓ DỰ TRỮ"}
                </span>
                <p className="font-semibold text-slate-900">{selectedTask.name}</p>
              </div>

              <div className="grid grid-cols-2 gap-2 font-mono text-[11px]">
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-400">ES / EF</div>
                  <div className="font-semibold text-slate-800">
                    {selectedTask.es} / {selectedTask.ef}
                  </div>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-400">LS / LF</div>
                  <div className="font-semibold text-slate-800">
                    {selectedTask.ls} / {selectedTask.lf}
                  </div>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-400">Thời lượng</div>
                  <div className="font-semibold text-slate-800">{selectedTask.duration} ngày</div>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-100">
                  <div className="text-slate-400">Dự trữ toàn phần (TF)</div>
                  <div
                    className={`font-semibold ${
                      Math.abs(selectedTask.slack) < EPS ? "text-rose-600" : "text-amber-600"
                    }`}
                  >
                    {selectedTask.slack} ngày
                  </div>
                </div>
                <div className="p-2 rounded-lg bg-slate-50 border border-slate-100 col-span-2">
                  <div className="text-slate-400">Dự trữ tự do (FF)</div>
                  <div className="font-semibold text-slate-800">{selectedTask.freeFloat} ngày</div>
                </div>
              </div>

              <div className="border-t border-slate-100 pt-2 space-y-1.5">
                <p className="text-slate-500 font-medium">Ước lượng PERT (a, m, b):</p>
                <p className="font-mono text-slate-700">
                  ({selectedTask.a}, {selectedTask.m}, {selectedTask.b}) ngày
                </p>
              </div>

              <div className="border-t border-slate-100 pt-2 space-y-1">
                <p className="text-slate-500 font-medium">Tài nguyên sử dụng:</p>
                {Object.entries(selectedTask.resources).map(([k, v]) => (
                  <div key={k} className="flex justify-between">
                    <span className="text-slate-600">{k}</span>
                    <span className="font-mono font-semibold text-slate-800">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-slate-400 leading-relaxed">
              Nhấp vào một nút bất kỳ trên sơ đồ mạng để xem thông số thời gian, PERT và nhu cầu tài nguyên.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
