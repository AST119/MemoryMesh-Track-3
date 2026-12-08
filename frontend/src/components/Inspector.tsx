import { useEffect, useState } from "react";
import { ArrowUpRight, FileSearch, ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { MemoryDetail } from "../types";
import {
  errorMessage,
  formatDate,
  formatDateTime,
  statusMeta,
  windowLabel,
  windowProgress,
} from "../lib";

interface Props {
  selectedId: string | null;
  onSelect: (id: string) => void;
  onOpenConflicts: () => void;
}

export function Inspector({ selectedId, onSelect, onOpenConflicts }: Props) {
  const [detail, setDetail] = useState<MemoryDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .memory(selectedId)
      .then((data) => {
        if (!cancelled) setDetail(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  if (!selectedId) {
    return (
      <aside className="inspector inspector-empty">
        <div className="empty-orbit" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <p className="eyebrow">Inspector</p>
        <h2>Pick a fact to see why it is believed</h2>
        <p>
          Every memory carries its validity window, source trust, author, and the edges that connect it
          to the facts it replaced or contradicts.
        </p>
        <p className="empty-note">
          <FileSearch size={15} aria-hidden="true" /> The graph is backed by queryable SQLite edges, not a
          decorative layout.
        </p>
      </aside>
    );
  }

  if (error) {
    return (
      <aside className="inspector">
        <p className="eyebrow">Inspector</p>
        <h2>Could not load this memory</h2>
        <p className="form-error">{error}</p>
      </aside>
    );
  }

  if (!detail) {
    return (
      <aside className="inspector">
        <p className="eyebrow">Inspector</p>
        <div className="skeleton skeleton-title" />
        <div className="skeleton skeleton-line" />
        <div className="skeleton skeleton-line short" />
        {loading ? <p className="loading-note">Reading memory and edges…</p> : null}
      </aside>
    );
  }

  const memory = detail.memory;
  const meta = statusMeta[memory.status] ?? statusMeta.active;
  const related = new Map<string, string>();
  for (const edge of detail.edges) {
    const other = edge.source === memory.id ? edge.target : edge.source;
    if (other !== memory.id) related.set(other, edge.type);
  }

  return (
    <aside className="inspector">
      <div className="inspector-head">
        <p className="eyebrow">Inspector</p>
        <span className={`status-pill tone-${meta.tone}`}>
          <span className="status-dot" aria-hidden="true" />
          {meta.label}
        </span>
      </div>

      <h2 className="inspector-title">{memory.content}</h2>

      <div className="assertion-grid">
        <div>
          <span>Entity</span>
          <code>{memory.entity}</code>
        </div>
        <div>
          <span>Attribute</span>
          <code>{memory.attribute}</code>
        </div>
        <div>
          <span>Value</span>
          <code className="assertion-value">{memory.value}</code>
        </div>
        <div>
          <span>Scope</span>
          <code>
            {[memory.scope.project, memory.scope.environment, memory.scope.domain]
              .filter(Boolean)
              .join(" / ")}
          </code>
        </div>
      </div>

      <section className="inspector-section">
        <div className="section-row">
          <h3>Validity window</h3>
          <span className="mono-note">{windowLabel(memory.valid_from, memory.valid_until, memory.status)}</span>
        </div>
        <div className={`window-track tone-${meta.tone}`}>
          <span style={{ width: `${windowProgress(memory.valid_from, memory.valid_until)}%` }} />
        </div>
        <div className="window-labels">
          <span>{formatDate(memory.valid_from)}</span>
          <span>{memory.valid_until ? formatDate(memory.valid_until) : "open-ended"}</span>
        </div>
        <p className="section-hint">{meta.hint}</p>
      </section>

      <section className="inspector-section">
        <h3>Confidence</h3>
        <div className="score-row">
          <span>Assertion confidence</span>
          <strong>{(memory.confidence * 100).toFixed(0)}%</strong>
        </div>
        <div className="score-track">
          <span style={{ width: `${memory.confidence * 100}%` }} />
        </div>
        <div className="score-row">
          <span>Source trust</span>
          <strong>{((memory.provenance.source_trust ?? 0) * 100).toFixed(0)}%</strong>
        </div>
        <div className="score-track cobalt">
          <span style={{ width: `${(memory.provenance.source_trust ?? 0) * 100}%` }} />
        </div>
      </section>

      <section className="inspector-section">
        <div className="section-row">
          <h3>Provenance</h3>
          <ShieldCheck size={15} className="muted-icon" aria-hidden="true" />
        </div>
        <dl className="provenance-list">
          <div>
            <dt>Source</dt>
            <dd>{memory.provenance.source}</dd>
          </div>
          <div>
            <dt>Author</dt>
            <dd>{memory.provenance.author ?? <span className="missing">not recorded</span>}</dd>
          </div>
          <div>
            <dt>Method</dt>
            <dd>{memory.provenance.collection_method ?? "—"}</dd>
          </div>
          <div>
            <dt>Retrieved</dt>
            <dd>{formatDateTime(memory.provenance.retrieved_at)}</dd>
          </div>
        </dl>
      </section>

      {memory.resolution_note ? (
        <section className="inspector-section resolution-note">
          <h3>Why this status</h3>
          <p>{memory.resolution_note}</p>
        </section>
      ) : null}

      {related.size > 0 ? (
        <section className="inspector-section">
          <h3>Connected facts</h3>
          <div className="related-chips">
            {[...related.entries()].map(([id, type]) => (
              <button key={`${id}-${type}`} type="button" className="related-chip" onClick={() => onSelect(id)}>
                <span>{type.replaceAll("_", " ")}</span>
                <code>{id}</code>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {detail.conflict ? (
        <section className="inspector-alert">
          <p>
            This memory is in an open conflict. It is excluded from normal retrieval until a person
            resolves it.
          </p>
          <button type="button" onClick={onOpenConflicts}>
            Open the conflict <ArrowUpRight size={14} aria-hidden="true" />
          </button>
        </section>
      ) : null}
    </aside>
  );
}
