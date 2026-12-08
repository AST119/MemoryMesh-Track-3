import { useEffect, useState } from "react";
import { ArrowRight, ChevronRight, Workflow } from "lucide-react";
import { api } from "../api";
import type { Run, RunStep } from "../types";
import { decisionMeta, errorMessage, formatDateTime } from "../lib";
import { RetrievalConsole } from "./RetrievalConsole";

interface Props {
  latestRun: Run | null;
  runs: Run[];
  onSelectMemory: (id: string) => void;
}

function stepDetail(step: RunStep): string {
  const output = step.output ?? {};
  switch (step.worker) {
    case "ingest": {
      const candidate = output.candidate as { entity?: string; attribute?: string; value?: string } | undefined;
      return candidate ? `${candidate.entity}.${candidate.attribute} = ${candidate.value}` : "Candidate parsed";
    }
    case "contradiction": {
      const ids = (output.conflicting_ids as string[] | undefined) ?? [];
      return output.has_conflict ? `Conflict found with ${ids.join(", ")}` : "No same-scope conflict";
    }
    case "temporal":
      return `Relation: ${String(output.summary ?? "unknown")}`;
    case "provenance":
      return `Coverage ${Math.round(Number(output.coverage ?? 0) * 100)}% · trust ${Number(
        output.trust_score ?? 0,
      ).toFixed(2)}`;
    case "judge":
      return `Rubric ${Number(output.overall ?? 0).toFixed(2)} · recommends ${String(
        output.recommended_action ?? "—",
      )}`;
    case "supervisor":
      return `${String(output.decision ?? "—")} applied · ${String(output.reason ?? "")}`.slice(0, 180);
    case "retrieval": {
      const ids = (output.result_ids as string[] | undefined) ?? [];
      return `${ids.length} result(s) · confidence ${Math.round(Number(output.confidence ?? 0) * 100)}%`;
    }
    default:
      return step.status;
  }
}

export function AgentsView({ latestRun, runs, onSelectMemory }: Props) {
  const [activeId, setActiveId] = useState<string | null>(latestRun?.id ?? null);
  const [detail, setDetail] = useState<Run | null>(latestRun);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeId) {
      setDetail(latestRun);
      return;
    }
    if (detail?.id === activeId && detail.steps) return;
    let cancelled = false;
    api
      .agentRun(activeId)
      .then((run) => {
        if (!cancelled) setDetail(run);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorMessage(err));
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, latestRun?.id]);

  const run = detail?.id === activeId ? detail : latestRun;
  const steps = run?.steps ?? [];
  const decision = run ? decisionMeta[run.decision] ?? { label: run.decision, tone: "ink" } : null;

  return (
    <div className="view">
      <header className="view-head">
        <div>
          <p className="eyebrow">Agent runtime</p>
          <h1>The supervisor writes; workers only advise</h1>
          <p className="view-lede">
            Each worker receives a narrow handoff envelope, returns structured evidence, and never
            mutates the graph. The supervisor applies the locked policy and records every step.
          </p>
        </div>
        <div className="view-stat">
          <span className="view-stat-value">{steps.length || "—"}</span>
          <span className="view-stat-label">handoffs in the selected run</span>
        </div>
      </header>

      <section className="run-panel">
        <div className="run-head">
          <div>
            <p className="eyebrow">Selected run</p>
            <div className="run-title-row">
              <h2>{run ? run.mode : "No runs yet"}</h2>
              {decision ? <span className={`decision-badge tone-${decision.tone}`}>{decision.label}</span> : null}
              {run ? <span className={`run-status tone-${run.status === "complete" ? "moss" : "vermilion"}`}>{run.status}</span> : null}
            </div>
            <p className="run-summary">{run?.summary ?? "Run a demo replay or post a memory to create a run."}</p>
          </div>
          <div className="run-meta">
            {run ? (
              <>
                <span>
                  <strong>{run.total_ms}</strong> ms total
                </span>
                <span>{formatDateTime(run.started_at)}</span>
                <code>{run.id}</code>
              </>
            ) : null}
          </div>
        </div>

        {steps.length > 0 ? (
          <>
            <ol className="worker-chain" aria-label="Handoff sequence">
              {steps.map((step, index) => (
                <li key={`${step.seq}-${step.worker}`}>
                  <span className="worker-chain-name">{step.worker}</span>
                  {index < steps.length - 1 ? <ArrowRight size={13} aria-hidden="true" /> : null}
                </li>
              ))}
            </ol>

            <div className="handoff-grid">
              {steps.map((step) => (
                <article className="handoff-card" key={`${step.seq}-${step.worker}`}>
                  <header>
                    <span className="handoff-seq">{String(step.seq).padStart(2, "0")}</span>
                    <h3>{step.worker}</h3>
                    <span className="handoff-latency">{step.latency_ms} ms</span>
                  </header>
                  <p>{stepDetail(step)}</p>
                  <div className="handoff-foot">
                    <span>{step.context_tokens} context tokens</span>
                    {step.evidence.length > 0 ? (
                      <span>
                        evidence{" "}
                        {step.evidence.slice(0, 3).map((id) => (
                          <button key={id} type="button" className="inline-id" onClick={() => onSelectMemory(id)}>
                            {id}
                          </button>
                        ))}
                      </span>
                    ) : (
                      <span>no evidence ids</span>
                    )}
                  </div>
                  <details>
                    <summary>Context handed to this worker</summary>
                    <pre>{JSON.stringify(step.context, null, 2)}</pre>
                  </details>
                </article>
              ))}
            </div>
          </>
        ) : (
          <p className="panel-empty">The selected run has no recorded steps.</p>
        )}

        {error ? <p className="form-error">{error}</p> : null}
      </section>

      <section className="runs-table-panel">
        <h2 className="section-heading">Run history</h2>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Started</th>
                <th>Mode</th>
                <th>Decision</th>
                <th>Status</th>
                <th className="num">Duration</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {runs.map((item) => (
                <tr key={item.id} className={item.id === activeId ? "is-selected" : undefined}>
                  <td>{formatDateTime(item.started_at)}</td>
                  <td>{item.mode}</td>
                  <td>
                    <span className={`decision-badge tone-${decisionMeta[item.decision]?.tone ?? "ink"}`}>
                      {decisionMeta[item.decision]?.label ?? item.decision}
                    </span>
                  </td>
                  <td>{item.status}</td>
                  <td className="num">{item.total_ms} ms</td>
                  <td>
                    <button
                      type="button"
                      className="table-action"
                      onClick={() => {
                        setActiveId(item.id);
                        setDetail(null);
                      }}
                    >
                      Inspect <ChevronRight size={13} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {runs.length === 0 ? <p className="panel-empty">No agent runs yet.</p> : null}
      </section>

      <div className="agents-retrieval">
        <div className="section-intro">
          <Workflow size={17} aria-hidden="true" />
          <p>
            The retrieval worker gets only the query, context filters, and token budget. The console below
            calls the same retrieval pipeline directly.
          </p>
        </div>
        <RetrievalConsole />
      </div>
    </div>
  );
}
