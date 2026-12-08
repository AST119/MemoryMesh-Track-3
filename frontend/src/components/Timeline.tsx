import { GitCompareArrows, Landmark } from "lucide-react";
import type { TimelineEvent } from "../types";
import { formatDate, statusMeta } from "../lib";

interface Props {
  events: TimelineEvent[];
  onSelectMemory?: (id: string) => void;
  compact?: boolean;
}

export function Timeline({ events, onSelectMemory, compact = false }: Props) {
  const shown = events.slice(0, compact ? 8 : 40);
  return (
    <div className="timeline">
      {shown.map((event, index) => {
        const isConflict = event.type === "conflict";
        const tone = isConflict ? "vermilion" : statusMeta[event.status]?.tone ?? "ink";
        return (
          <article className={`timeline-item tone-${tone}`} key={`${event.type}-${event.memory_id}-${index}`}>
            <span className="timeline-marker" aria-hidden="true">
              {isConflict ? <GitCompareArrows size={13} /> : <Landmark size={13} />}
            </span>
            <div className="timeline-body">
              <div className="timeline-meta">
                <span className="timeline-label">{event.label}</span>
                <time dateTime={event.date}>{formatDate(event.date)}</time>
                {event.end_date ? <span className="timeline-window">→ {formatDate(event.end_date)}</span> : null}
              </div>
              <p className="timeline-title">{event.title}</p>
              <div className="timeline-foot">
                <span>{isConflict ? `${event.severity} severity` : event.status.replaceAll("_", " ")}</span>
                {!isConflict && onSelectMemory ? (
                  <button type="button" onClick={() => onSelectMemory(event.memory_id)}>
                    Inspect fact
                  </button>
                ) : null}
              </div>
            </div>
          </article>
        );
      })}
      {shown.length === 0 ? <p className="panel-empty">No timeline events yet.</p> : null}
    </div>
  );
}
