import type { Metrics } from "../types";

interface Props {
  metrics: Metrics | null;
}

export function MetricStrip({ metrics }: Props) {
  const cells = metrics
    ? [
        {
          label: "Open conflicts",
          value: String(metrics.open_conflicts),
          sub: `${metrics.conflict_count} recorded · ${metrics.conflict_detection_rate.toFixed(0)}% detected`,
          tone: metrics.open_conflicts > 0 ? "tone-vermilion" : "tone-moss",
        },
        {
          label: "Active memories",
          value: String(metrics.active_memories),
          sub: `${metrics.total_memories} total · ${metrics.archived_memories} archived`,
          tone: "tone-ink",
        },
        {
          label: "Provenance coverage",
          value: `${metrics.provenance_coverage.toFixed(0)}%`,
          sub: `${metrics.provenance_complete} of ${metrics.total_memories} complete`,
          tone: metrics.provenance_coverage >= 85 ? "tone-moss" : "tone-vermilion",
        },
        {
          label: "Retrieval confidence",
          value: `${Math.round(metrics.retrieval_confidence * 100)}%`,
          sub: `p95 ${metrics.retrieval_latency_ms.toFixed(1)} ms · ${metrics.retrieval_latency.samples} queries`,
          tone: "tone-cobalt",
        },
        {
          label: "Temporal precision",
          value: `${metrics.temporal_precision.toFixed(0)}%`,
          sub: `${metrics.temporal_checks.filter((check) => check.passed).length} of ${metrics.temporal_checks.length} windows correct`,
          tone: metrics.temporal_precision === 100 ? "tone-moss" : "tone-amber",
        },
        {
          label: "Graph consistency",
          value: String(metrics.graph_consistency),
          sub: `${metrics.graph_nodes} nodes · ${metrics.graph_edges} edges`,
          tone: metrics.graph_consistency === 100 ? "tone-moss" : "tone-vermilion",
        },
      ]
    : [];

  return (
    <section className="metric-strip" aria-label="Live memory metrics">
      {metrics ? (
        cells.map((cell) => (
          <div className="metric-cell" key={cell.label}>
            <p className="metric-label">{cell.label}</p>
            <p className={`metric-value ${cell.tone}`}>{cell.value}</p>
            <p className="metric-sub">{cell.sub}</p>
          </div>
        ))
      ) : (
        <div className="metric-loading">
          {Array.from({ length: 6 }).map((_, index) => (
            <div className="metric-cell" key={index}>
              <span className="skeleton skeleton-label" />
              <span className="skeleton skeleton-value" />
              <span className="skeleton skeleton-sub" />
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
