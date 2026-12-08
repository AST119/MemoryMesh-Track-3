import { useMemo, useState } from "react";
import { Check, ShieldQuestion } from "lucide-react";
import { api } from "../api";
import type { Conflict, Memory } from "../types";
import { decisionMeta, errorMessage, formatDateTime, statusMeta } from "../lib";

interface Props {
  conflicts: Conflict[];
  onResolved: (message: string) => void;
}

function MemoryChoice({
  memory,
  selected,
  onSelect,
}: {
  memory: Memory;
  selected: boolean;
  onSelect: () => void;
}) {
  const meta = statusMeta[memory.status] ?? statusMeta.active;
  return (
    <button
      type="button"
      className={`conflict-memory tone-${meta.tone}${selected ? " is-selected" : ""}`}
      onClick={onSelect}
      aria-pressed={selected}
    >
      <span className="conflict-memory-head">
        <span className={`status-pill tone-${meta.tone}`}>
          <span className="status-dot" aria-hidden="true" />
          {meta.label}
        </span>
        <span className="conflict-choice-mark">{selected ? <Check size={14} aria-hidden="true" /> : null}</span>
      </span>
      <span className="conflict-memory-value">{memory.value}</span>
      <span className="conflict-memory-content">{memory.content}</span>
      <span className="conflict-memory-meta">
        <span>{memory.provenance.source}</span>
        <span>trust {(memory.provenance.source_trust * 100).toFixed(0)}%</span>
        <span>conf {(memory.confidence * 100).toFixed(0)}%</span>
      </span>
      <span className="conflict-memory-window">
        {memory.valid_from.slice(0, 10)} → {memory.valid_until ? memory.valid_until.slice(0, 10) : "open"}
      </span>
    </button>
  );
}

function ConflictCard({ conflict, onResolved }: { conflict: Conflict; onResolved: (message: string) => void }) {
  const defaultChoice = useMemo(
    () =>
      [...conflict.memories].sort((a, b) => (a.valid_from < b.valid_from ? 1 : -1))[0]?.id ?? "",
    [conflict.memories],
  );
  const [choice, setChoice] = useState(defaultChoice);
  const [note, setNote] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const meta = decisionMeta[conflict.decision] ?? { label: conflict.decision, tone: "ink" };
  const open = conflict.status !== "resolved";

  async function resolve(decision: string) {
    setPending(decision);
    setError(null);
    try {
      const response = await api.resolveConflict(conflict.id, {
        decision,
        preferred_memory_id: choice,
        note: note.trim() || undefined,
      });
      onResolved(response.message || `Conflict resolved with ${decision}.`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(null);
    }
  }

  return (
    <article className={`conflict-card${open ? " is-open" : ""}`}>
      <header className="conflict-head">
        <div className="conflict-badges">
          <span className={`decision-badge tone-${meta.tone}`}>{meta.label}</span>
          {conflict.severity === "high" ? <span className="severity-badge">high stakes</span> : null}
          <span className="conflict-context">{conflict.context_key}</span>
        </div>
        <time dateTime={conflict.created_at}>{formatDateTime(conflict.created_at)}</time>
      </header>

      <p className="conflict-explanation">{conflict.explanation}</p>

      <div className="conflict-pair" role="group" aria-label="Choose the preferred fact">
        {conflict.memories.map((memory) => (
          <MemoryChoice
            key={memory.id}
            memory={memory}
            selected={choice === memory.id}
            onSelect={() => setChoice(memory.id)}
          />
        ))}
      </div>

      {Object.keys(conflict.evidence ?? {}).length > 0 ? (
        <div className="evidence-row">
          {Object.entries(conflict.evidence).map(([key, value]) => (
            <span className="evidence-chip" key={key}>
              <span>{key.replaceAll("_", " ")}</span>
              <code>{typeof value === "object" ? JSON.stringify(value) : String(value)}</code>
            </span>
          ))}
        </div>
      ) : null}

      {open ? (
        <div className="resolution-bar">
          <label className="resolution-note">
            <span>Resolution note</span>
            <input
              type="text"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              placeholder="Optional: who approved this, and why"
            />
          </label>
          <div className="resolution-actions">
            <button type="button" className="btn btn-primary" disabled={pending !== null} onClick={() => resolve("REPLACE")}>
              <ShieldQuestion size={15} aria-hidden="true" />
              {pending === "REPLACE" ? "Applying…" : "Keep selected"}
            </button>
            <button type="button" className="btn" disabled={pending !== null} onClick={() => resolve("COEXIST")}>
              {pending === "COEXIST" ? "Applying…" : "Both apply"}
            </button>
            <button type="button" className="btn btn-danger" disabled={pending !== null} onClick={() => resolve("REJECT")}>
              {pending === "REJECT" ? "Applying…" : "Reject selected"}
            </button>
          </div>
        </div>
      ) : (
        <div className="resolved-note">
          <Check size={15} aria-hidden="true" />
          <p>{conflict.resolution ?? "Resolved."}</p>
          <time>{formatDateTime(conflict.resolved_at)}</time>
        </div>
      )}

      {error ? <p className="form-error">{error}</p> : null}
    </article>
  );
}

export function ConflictsView({ conflicts, onResolved }: Props) {
  const open = conflicts.filter((conflict) => conflict.status !== "resolved");
  const resolved = conflicts.filter((conflict) => conflict.status === "resolved");
  return (
    <div className="view">
      <header className="view-head">
        <div>
          <p className="eyebrow">Conflict ledger</p>
          <h1>Every disagreement has a receipt</h1>
          <p className="view-lede">
            The supervisor resolves what policy can prove. When two credible facts claim the same
            scope and neither wins on time or trust, the conflict waits for a person.
          </p>
        </div>
        <div className="view-stat">
          <span className="view-stat-value">{open.length}</span>
          <span className="view-stat-label">awaiting a human</span>
        </div>
      </header>

      <section className="stack">
        <h2 className="section-heading">Open</h2>
        {open.length === 0 ? <p className="panel-empty">No open conflicts. All disagreements are resolved.</p> : null}
        {open.map((conflict) => (
          <ConflictCard key={conflict.id} conflict={conflict} onResolved={onResolved} />
        ))}
      </section>

      <section className="stack">
        <h2 className="section-heading">Resolved</h2>
        {resolved.map((conflict) => (
          <ConflictCard key={conflict.id} conflict={conflict} onResolved={onResolved} />
        ))}
      </section>
    </div>
  );
}
