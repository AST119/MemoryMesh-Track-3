import { useEffect, useMemo, useRef } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge as FlowEdge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Edge, Graph, GraphNode } from "../types";
import { edgeMeta, formatDate, statusMeta } from "../lib";

interface Props {
  graph: Graph;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

const POSITIONS: Record<string, { x: number; y: number }> = {
  mem_py310_atlas: { x: 0, y: 0 },
  mem_py312_atlas: { x: 0, y: 132 },
  mem_py310_staging: { x: 232, y: 66 },
  mem_pg15_atlas: { x: 0, y: 286 },
  mem_pg16_atlas: { x: 0, y: 418 },
  mem_mfa_required: { x: 232, y: 286 },
  mem_backend_owner: { x: 232, y: 418 },
  mem_retention_30: { x: 464, y: 286 },
  mem_retention_90: { x: 464, y: 418 },
  mem_py38_blog: { x: 464, y: 66 },
};

function layoutPosition(node: GraphNode, index: number) {
  return POSITIONS[node.id] ?? { x: (index % 3) * 232, y: Math.floor(index / 3) * 132 };
}

const toneByStatus = (status: string) => statusMeta[status]?.tone ?? "ink";

function MemoryNode({ data, selected }: NodeProps) {
  const node = (data as { memory: GraphNode }).memory;
  const tone = toneByStatus(node.status);
  return (
    <div className={`memory-node tone-${tone}${selected ? " is-selected" : ""}`}>
      <Handle type="target" position={Position.Left} className="graph-handle" />
      <div className="memory-node-top">
        <span className="memory-node-status">
          <span className="status-dot" aria-hidden="true" />
          {statusMeta[node.status]?.label ?? node.status}
        </span>
        {node.criticality === "high" ? <span className="high-flag">high stakes</span> : null}
      </div>
      <p className="memory-node-value">{node.value}</p>
      <p className="memory-node-attr">{node.attribute.replaceAll("_", " ")}</p>
      <div className="memory-node-foot">
        <span>{node.scope.environment ?? "any scope"}</span>
        <span>{node.valid_until ? `→ ${formatDate(node.valid_until)}` : "open"}</span>
      </div>
      <Handle type="source" position={Position.Right} className="graph-handle" />
    </div>
  );
}

const nodeTypes = { memory: MemoryNode };

function toFlowEdge(edge: Edge): FlowEdge {
  const meta = edgeMeta[edge.type] ?? { label: edge.type, color: "#6E7A8F" };
  const openContradiction =
    edge.type === "contradicts" && (edge.metadata as { resolved?: boolean } | undefined)?.resolved !== true;
  return {
    id: `${edge.source}-${edge.target}-${edge.type}`,
    source: edge.source,
    target: edge.target,
    type: "smoothstep",
    animated: openContradiction,
    style: {
      stroke: meta.color,
      strokeWidth: openContradiction ? 2 : 1.4,
      strokeDasharray: meta.dash,
      opacity: 0.9,
    },
    markerEnd: {
      type: MarkerType.ArrowClosed,
      color: meta.color,
      width: 14,
      height: 14,
    },
  };
}

export function GraphView({ graph, selectedId, onSelect }: Props) {
  const instance = useRef<ReactFlowInstance | null>(null);
  const canvasRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const element = canvasRef.current;
    if (!element) return;
    let frame = 0;
    const observer = new ResizeObserver(() => {
      window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        instance.current?.fitView({ padding: 0.16 });
      });
    });
    observer.observe(element);
    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, []);

  const nodes = useMemo<Node[]>(
    () =>
      graph.nodes.map((node, index) => ({
        id: node.id,
        type: "memory",
        position: layoutPosition(node, index),
        data: { memory: node },
        selected: node.id === selectedId,
        ariaLabel: `${node.attribute} equals ${node.value}, ${node.status}`,
      })),
    [graph.nodes, selectedId],
  );

  const edges = useMemo(() => graph.edges.map(toFlowEdge), [graph.edges]);

  return (
    <div className="graph-panel">
      <div className="panel-heading graph-heading">
        <div>
          <p className="eyebrow">Memory graph</p>
          <h2>Facts, and what happened between them</h2>
        </div>
        <div className="graph-legend" aria-label="Edge legend">
          {["contradicts", "temporal_next", "supersedes", "depends_on"].map((type) => (
            <span key={type} className="legend-item">
              <span className="legend-line" style={{ background: edgeMeta[type].color }} />
              {edgeMeta[type].label}
            </span>
          ))}
        </div>
      </div>

      <div className="graph-canvas" ref={canvasRef}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.16 }}
          minZoom={0.4}
          maxZoom={1.6}
          proOptions={{ hideAttribution: true }}
          onInit={(flow) => {
            instance.current = flow;
            window.requestAnimationFrame(() => flow.fitView({ padding: 0.16 }));
          }}
          onNodeClick={(_, node) => onSelect(node.id)}
          nodesDraggable={false}
          nodesConnectable={false}
          elementsSelectable
        >
          <Background color="rgba(236, 226, 207, 0.16)" gap={26} size={1} />
          <Controls showInteractive={false} position="bottom-right" />
        </ReactFlow>
      </div>

      <div className="graph-foot">
        <span>{graph.nodes.length} memories</span>
        <span>{graph.edges.length} typed edges</span>
        <span>Click a memory to inspect its evidence</span>
      </div>
    </div>
  );
}
