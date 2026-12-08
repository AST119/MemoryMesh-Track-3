import { useState } from "react";
import { Search, SlidersHorizontal } from "lucide-react";
import { api } from "../api";
import type { RetrievalResponse } from "../types";
import { errorMessage, formatDate, statusMeta } from "../lib";

interface FormState {
  query: string;
  project: string;
  environment: string;
  domain: string;
  asOf: string;
  includeHistorical: boolean;
}

const initialState: FormState = {
  query: "What Python version should the Atlas backend use in production?",
  project: "atlas",
  environment: "production",
  domain: "",
  asOf: "",
  includeHistorical: false,
};

const presets = [
  {
    label: "Current runtime",
    values: {
      query: "What Python version should the Atlas backend use in production?",
      environment: "production",
      asOf: "",
      includeHistorical: false,
    },
  },
  {
    label: "Before the upgrade",
    values: {
      query: "What Python version did the Atlas backend use?",
      environment: "production",
      asOf: "2025-01-01",
      includeHistorical: false,
    },
  },
  {
    label: "Staging runbook",
    values: {
      query: "What Python version runs in staging?",
      environment: "staging",
      asOf: "",
      includeHistorical: false,
    },
  },
  {
    label: "Retention policy",
    values: {
      query: "How long are production logs retained?",
      environment: "production",
      asOf: "",
      includeHistorical: false,
    },
  },
];

export function RetrievalConsole() {
  const [form, setForm] = useState<FormState>(initialState);
  const [result, setResult] = useState<RetrievalResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function run(overrides?: Partial<FormState>) {
    const active = { ...form, ...overrides };
    if (!active.query.trim()) {
      setError("Enter a question to retrieve memory.");
      return;
    }
    setPending(true);
    setError(null);
    const params = new URLSearchParams({ q: active.query });
    if (active.project) params.set("project", active.project);
    if (active.environment) params.set("environment", active.environment);
    if (active.domain) params.set("domain", active.domain);
    if (active.asOf) params.set("as_of", `${active.asOf}T12:00:00Z`);
    if (active.includeHistorical) params.set("include_historical", "true");
    try {
      setResult(await api.retrieve(params));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="retrieval-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Retrieval console</p>
          <h2>Ask the graph a question</h2>
        </div>
        <SlidersHorizontal size={18} className="muted-icon" aria-hidden="true" />
      </div>

      <div className="preset-row">
        {presets.map((preset) => (
          <button
            key={preset.label}
            type="button"
            className="preset"
            onClick={() => {
              setForm((current) => ({ ...current, ...preset.values }));
              void run(preset.values);
            }}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <form
        className="retrieval-form"
        onSubmit={(event) => {
          event.preventDefault();
          void run();
        }}
      >
        <label className="search-field">
          <Search size={16} aria-hidden="true" />
          <input
            type="text"
            value={form.query}
            onChange={(event) => update("query", event.target.value)}
            placeholder="Which Python version runs in production?"
            aria-label="Retrieval question"
          />
        </label>
        <div className="filter-row">
          <label>
            <span>Project</span>
            <input type="text" value={form.project} onChange={(event) => update("project", event.target.value)} />
          </label>
          <label>
            <span>Environment</span>
            <select value={form.environment} onChange={(event) => update("environment", event.target.value)}>
              <option value="">Any</option>
              <option value="production">production</option>
              <option value="staging">staging</option>
            </select>
          </label>
          <label>
            <span>Domain</span>
            <select value={form.domain} onChange={(event) => update("domain", event.target.value)}>
              <option value="">Any</option>
              <option value="engineering">engineering</option>
              <option value="compliance">compliance</option>
            </select>
          </label>
          <label>
            <span>As of</span>
            <input type="date" value={form.asOf} onChange={(event) => update("asOf", event.target.value)} />
          </label>
          <label className="checkbox-field">
            <input
              type="checkbox"
              checked={form.includeHistorical}
              onChange={(event) => update("includeHistorical", event.target.checked)}
            />
            <span>Include history</span>
          </label>
          <button type="submit" className="btn btn-primary" disabled={pending}>
            {pending ? "Retrieving…" : "Retrieve"}
          </button>
        </div>
      </form>

      {error ? <p className="form-error">{error}</p> : null}

      {result ? (
        <div className="retrieval-output">
          <div className="retrieval-summary">
            <span>
              <strong>{result.result_count}</strong> returned
            </span>
            <span>
              <strong>{result.candidate_count}</strong> candidates
            </span>
            <span>
              <strong>{result.excluded.length}</strong> excluded
            </span>
            <span>
              confidence <strong>{Math.round(result.retrieval_confidence * 100)}%</strong>
            </span>
            <span>
              <strong>{result.latency_ms.toFixed(1)}</strong> ms
            </span>
            <span>
              as of <strong>{result.as_of.slice(0, 10)}</strong>
            </span>
          </div>

          <ol className="result-list">
            {result.results.map((item, index) => {
              const meta = statusMeta[item.status] ?? statusMeta.active;
              return (
                <li className="result-item" key={item.memory_id}>
                  <span className="result-rank">{String(index + 1).padStart(2, "0")}</span>
                  <div className="result-body">
                    <div className="result-head">
                      <p>{item.content}</p>
                      <span className={`status-pill tone-${meta.tone}`}>
                        <span className="status-dot" aria-hidden="true" />
                        {meta.label}
                      </span>
                    </div>
                    <div className="result-why">
                      <span>score {(item.score * 100).toFixed(0)}%</span>
                      <span>relevance {(item.relevance * 100).toFixed(0)}%</span>
                      <span>confidence {(item.confidence * 100).toFixed(0)}%</span>
                      <span>trust {(item.provenance.source_trust * 100).toFixed(0)}%</span>
                      <span>
                        {formatDate(item.valid_from)} → {item.valid_until ? formatDate(item.valid_until) : "open"}
                      </span>
                    </div>
                    <p className="result-source">{item.provenance.source}</p>
                  </div>
                </li>
              );
            })}
            {result.results.length === 0 ? (
              <li className="panel-empty">No memory passed the scope, status, relevance, and budget guards.</li>
            ) : null}
          </ol>

          {result.excluded.length > 0 ? (
            <details className="exclusion-trace">
              <summary>
                Why {result.excluded.length} memories were left out
              </summary>
              <ul>
                {result.excluded.map((item) => (
                  <li key={`${item.id}-${item.reason}`}>
                    <code>{item.id}</code>
                    <span className="exclusion-reason">{item.reason.replaceAll("_", " ")}</span>
                    <span>{item.content}</span>
                  </li>
                ))}
              </ul>
            </details>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
