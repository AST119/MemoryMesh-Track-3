import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  Database,
  FlaskConical,
  MessageSquare,
  Plus,
  Send,
  Sparkles,
  XCircle,
} from "lucide-react";
import { api } from "../api";
import type { ExplainFact, ExplainResponse, IngestResponse, MemoryInPayload } from "../types";
import { decisionMeta, errorMessage, formatDate, statusMeta } from "../lib";

interface MemoryForm {
  content: string;
  entity: string;
  attribute: string;
  value: string;
  project: string;
  environment: string;
  domain: string;
  team: string;
  criticality: "normal" | "high";
  source: string;
  sourceType: string;
  author: string;
  collectionMethod: string;
  sourceUri: string;
  sourceTrust: string;
  confidence: string;
  validFrom: string;
  validUntil: string;
  transition: boolean;
}

const initialForm: MemoryForm = {
  content: "Project Atlas cache tier runs Redis 7.4 in production.",
  entity: "project.atlas.cache",
  attribute: "redis_version",
  value: "7.4",
  project: "atlas",
  environment: "production",
  domain: "engineering",
  team: "",
  criticality: "normal",
  source: "Atlas cache runbook",
  sourceType: "runbook",
  author: "Platform Team",
  collectionMethod: "manual_entry",
  sourceUri: "internal://runbook/atlas/cache",
  sourceTrust: "0.93",
  confidence: "0.94",
  validFrom: "",
  validUntil: "",
  transition: false,
};

const formPresets: Array<{ label: string; patch: Partial<MemoryForm> }> = [
  {
    label: "New fact",
    patch: initialForm,
  },
  {
    label: "Temporal successor",
    patch: {
      content: "Atlas upgraded its production backend to Python 3.13 in the January release.",
      entity: "project.atlas.backend",
      attribute: "python_version",
      value: "3.13",
      source: "Atlas 2027.01 release notes",
      sourceType: "release_note",
      author: "Release Engineering",
      collectionMethod: "release_note_parse",
      sourceUri: "internal://releases/atlas/2027.01",
      sourceTrust: "0.98",
      confidence: "0.97",
      transition: true,
    },
  },
  {
    label: "Low-trust claim",
    patch: {
      content: "An anonymous forum post claims the Atlas backend still runs Python 3.8.",
      entity: "project.atlas.backend",
      attribute: "python_version",
      value: "3.8",
      source: "Anonymous forum post",
      sourceType: "forum",
      author: "",
      collectionMethod: "scrape",
      sourceUri: "https://example.invalid/forum/atlas-python",
      sourceTrust: "0.16",
      confidence: "0.38",
      transition: false,
    },
  },
];

interface ChatForm {
  query: string;
  project: string;
  environment: string;
  asOf: string;
}

const initialChat: ChatForm = {
  query: "What Python version should the Atlas backend use in production?",
  project: "atlas",
  environment: "production",
  asOf: "",
};

const chatPresets: Array<{ label: string; patch: Partial<ChatForm> }> = [
  {
    label: "Current runtime",
    patch: { query: initialChat.query, environment: "production", asOf: "" },
  },
  {
    label: "Before the upgrade",
    patch: { query: "What Python version did the Atlas backend use?", environment: "production", asOf: "2025-01-01" },
  },
  {
    label: "Staging scope",
    patch: { query: "What Python version runs in staging?", environment: "staging", asOf: "" },
  },
  {
    label: "Retention policy",
    patch: { query: "How long are Atlas logs retained?", environment: "production", asOf: "" },
  },
];

const groupOrder = [
  { key: "active", label: "Active / current" },
  { key: "historical", label: "Historical / superseded" },
  { key: "needs_review", label: "Needs human review" },
  { key: "rejected", label: "Rejected" },
  { key: "future", label: "Future-dated" },
] as const;

function isoDate(value: string): string | undefined {
  return value ? `${value}T12:00:00Z` : undefined;
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function FactCard({ fact }: { fact: ExplainFact }) {
  const meta = statusMeta[fact.status] ?? statusMeta.active;
  return (
    <article className={`explain-fact tone-${meta.tone}`}>
      <div className="explain-fact-head">
        <code className="explain-fact-value">{fact.value}</code>
        <span className="explain-fact-attr">{fact.attribute}</span>
        <span className={`status-pill tone-${meta.tone}`}>
          <span className="status-dot" aria-hidden="true" />
          {meta.label}
        </span>
      </div>
      <p className="explain-fact-content">{fact.content}</p>
      <div className="explain-fact-meta">
        <span>{percent(fact.confidence)} confidence</span>
        <span>{fact.provenance.source}</span>
        <span>
          {formatDate(fact.valid_from)} → {fact.valid_until ? formatDate(fact.valid_until) : "open"}
        </span>
        <span>{fact.scope.environment ?? "any scope"}</span>
      </div>
      {fact.resolution_note ? <p className="explain-fact-note">{fact.resolution_note}</p> : null}
    </article>
  );
}

interface Props {
  onChanged: () => Promise<void> | void;
}

export function CustomMemoryView({ onChanged }: Props) {
  const [form, setForm] = useState<MemoryForm>(initialForm);
  const [created, setCreated] = useState<IngestResponse | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [storing, setStoring] = useState(false);

  const [chat, setChat] = useState<ChatForm>(initialChat);
  const [explanation, setExplanation] = useState<ExplainResponse | null>(null);
  const [chatError, setChatError] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  const askedOnce = useRef(false);

  function updateForm<K extends keyof MemoryForm>(key: K, value: MemoryForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function updateChat<K extends keyof ChatForm>(key: K, value: ChatForm[K]) {
    setChat((current) => ({ ...current, [key]: value }));
  }

  async function storeMemory(event: FormEvent) {
    event.preventDefault();
    if (!form.content.trim() || !form.entity.trim() || !form.attribute.trim() || !form.value.trim()) {
      setFormError("Content, entity, attribute, and value are required.");
      return;
    }
    if (!form.source.trim()) {
      setFormError("A source is required so the claim has provenance.");
      return;
    }
    const payload: MemoryInPayload = {
      content: form.content.trim(),
      assertion: {
        entity: form.entity.trim(),
        attribute: form.attribute.trim(),
        value: form.value.trim(),
        polarity: "affirm",
        transition: form.transition,
      },
      scope: {
        project: form.project.trim() || "atlas",
        environment: form.environment,
        domain: form.domain,
        team: form.team.trim() || null,
        criticality: form.criticality,
      },
      provenance: {
        source: form.source.trim(),
        source_type: form.sourceType,
        author: form.author.trim() || null,
        collection_method: form.collectionMethod,
        source_uri: form.sourceUri.trim() || null,
        source_trust: Number(form.sourceTrust),
      },
      confidence: Number(form.confidence),
    };
    const validFrom = isoDate(form.validFrom);
    const validUntil = isoDate(form.validUntil);
    if (validFrom) payload.valid_from = validFrom;
    if (validUntil) payload.valid_until = validUntil;

    setStoring(true);
    setFormError(null);
    try {
      const result = await api.createMemory(payload);
      setCreated(result);
      await onChanged();
    } catch (error) {
      setFormError(errorMessage(error));
    } finally {
      setStoring(false);
    }
  }

  async function ask(overrides?: Partial<ChatForm>) {
    const active = { ...chat, ...overrides };
    if (!active.query.trim()) {
      setChatError("Ask a question about the stored memories.");
      return;
    }
    setAsking(true);
    setChatError(null);
    try {
      const result = await api.explain({
        query: active.query.trim(),
        project: active.project.trim() || undefined,
        environment: active.environment || undefined,
        as_of: isoDate(active.asOf),
        include_historical: true,
      });
      setExplanation(result);
    } catch (error) {
      setChatError(errorMessage(error));
    } finally {
      setAsking(false);
    }
  }

  useEffect(() => {
    if (askedOnce.current) return;
    askedOnce.current = true;
    void ask();
    // The initial question is intentionally asked once on first open.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const groups = explanation?.groups;
  const hasFacts = groups ? groupOrder.some(({ key }) => groups[key].length > 0) : false;
  const createMeta = created ? decisionMeta[created.decision] ?? decisionMeta.CREATE : null;

  return (
    <div className="view custom-view">
      <header className="view-head">
        <div>
          <p className="eyebrow">Custom memory test</p>
          <h1>Write a claim. Ask what the graph believes.</h1>
          <p className="view-lede">
            The composer runs the real supervisor pipeline — ingest, contradiction, temporal, provenance,
            judge — and stores the result. The chat is read-only: it classifies the matching memories and
            explains what is current, historical, under review, or rejected.
          </p>
        </div>
        <div className="view-stat">
          <span className="view-stat-value">0</span>
          <span className="view-stat-label">fabricated answers</span>
        </div>
      </header>

      <div className="custom-grid">
        <section className="panel custom-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Composer</p>
              <h2>Create a memory</h2>
            </div>
            <FlaskConical size={18} className="muted-icon" aria-hidden="true" />
          </div>
          <p className="custom-hint">
            Submit a structured claim. It is processed by the supervisor and persisted; dashboard counts
            update on the next poll. Replay resets the demo if you want a clean slate.
          </p>

          <div className="preset-row">
            {formPresets.map((preset) => (
              <button
                key={preset.label}
                type="button"
                className="preset"
                onClick={() => setForm((current) => ({ ...current, ...preset.patch }))}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <form className="custom-form" onSubmit={storeMemory}>
            <label className="custom-field custom-field-wide">
              <span>Content</span>
              <textarea
                rows={2}
                value={form.content}
                onChange={(event) => updateForm("content", event.target.value)}
                placeholder="Project Atlas cache tier runs Redis 7.4 in production."
              />
            </label>

            <label className="custom-field">
              <span>Entity</span>
              <input value={form.entity} onChange={(event) => updateForm("entity", event.target.value)} />
            </label>
            <label className="custom-field">
              <span>Attribute</span>
              <input value={form.attribute} onChange={(event) => updateForm("attribute", event.target.value)} />
            </label>
            <label className="custom-field">
              <span>Value</span>
              <input value={form.value} onChange={(event) => updateForm("value", event.target.value)} />
            </label>
            <label className="custom-field checkbox-field">
              <input
                type="checkbox"
                checked={form.transition}
                onChange={(event) => updateForm("transition", event.target.checked)}
              />
              <span>Change event</span>
            </label>

            <label className="custom-field">
              <span>Project</span>
              <input value={form.project} onChange={(event) => updateForm("project", event.target.value)} />
            </label>
            <label className="custom-field">
              <span>Environment</span>
              <select
                value={form.environment}
                onChange={(event) => updateForm("environment", event.target.value)}
              >
                <option value="production">production</option>
                <option value="staging">staging</option>
                <option value="development">development</option>
              </select>
            </label>
            <label className="custom-field">
              <span>Domain</span>
              <select value={form.domain} onChange={(event) => updateForm("domain", event.target.value)}>
                <option value="engineering">engineering</option>
                <option value="compliance">compliance</option>
                <option value="operations">operations</option>
              </select>
            </label>
            <label className="custom-field">
              <span>Team</span>
              <input value={form.team} onChange={(event) => updateForm("team", event.target.value)} />
            </label>

            <label className="custom-field">
              <span>Source</span>
              <input value={form.source} onChange={(event) => updateForm("source", event.target.value)} />
            </label>
            <label className="custom-field">
              <span>Source type</span>
              <input
                value={form.sourceType}
                onChange={(event) => updateForm("sourceType", event.target.value)}
              />
            </label>
            <label className="custom-field">
              <span>Author</span>
              <input value={form.author} onChange={(event) => updateForm("author", event.target.value)} />
            </label>
            <label className="custom-field">
              <span>Collection method</span>
              <input
                value={form.collectionMethod}
                onChange={(event) => updateForm("collectionMethod", event.target.value)}
              />
            </label>

            <label className="custom-field custom-field-wide">
              <span>Source URI</span>
              <input value={form.sourceUri} onChange={(event) => updateForm("sourceUri", event.target.value)} />
            </label>

            <label className="custom-field">
              <span>Source trust</span>
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={form.sourceTrust}
                onChange={(event) => updateForm("sourceTrust", event.target.value)}
              />
            </label>
            <label className="custom-field">
              <span>Confidence</span>
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={form.confidence}
                onChange={(event) => updateForm("confidence", event.target.value)}
              />
            </label>
            <label className="custom-field">
              <span>Valid from</span>
              <input
                type="date"
                value={form.validFrom}
                onChange={(event) => updateForm("validFrom", event.target.value)}
              />
            </label>
            <label className="custom-field">
              <span>Valid until</span>
              <input
                type="date"
                value={form.validUntil}
                onChange={(event) => updateForm("validUntil", event.target.value)}
              />
            </label>

            <div className="custom-actions custom-field-wide">
              <button type="submit" className="btn btn-primary" disabled={storing}>
                <Plus size={14} aria-hidden="true" />
                {storing ? "Processing…" : "Process through supervisor"}
              </button>
              <span className="custom-action-note">
                Seven handoffs: ingest → contradiction → temporal → provenance → judge → supervisor → retrieval.
              </span>
            </div>
          </form>

          {formError ? <p className="form-error">{formError}</p> : null}

          {created && createMeta ? (
            <div className={`composer-result tone-${createMeta.tone}`}>
              <div className="composer-result-head">
                <span className={`status-pill tone-${createMeta.tone}`}>
                  <span className="status-dot" aria-hidden="true" />
                  {createMeta.label}
                </span>
                <code>{created.run_id}</code>
              </div>
              <p className="composer-result-summary">{created.summary}</p>
              {created.memory ? (
                <div className="composer-memory">
                  <code>{created.memory.value}</code>
                  <div>
                    <p>{created.memory.content}</p>
                    <span>
                      stored as <strong>{created.memory.status}</strong> · {created.handoffs.length} handoffs
                      {created.conflict ? " · conflict recorded" : ""}
                    </span>
                  </div>
                </div>
              ) : null}
            </div>
          ) : null}
        </section>

        <section className="panel custom-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Grounded chat</p>
              <h2>Ask the graph</h2>
            </div>
            <MessageSquare size={18} className="muted-icon" aria-hidden="true" />
          </div>
          <p className="custom-hint">
            The answer is computed from stored memories, then optionally narrated. <strong>Active</strong>{" "}
            is current, <strong>historical</strong> is kept for audit, <strong>needs review</strong> is
            blocked pending a human, and <strong>rejected</strong> failed the trust gate.
          </p>

          <div className="preset-row">
            {chatPresets.map((preset) => (
              <button
                key={preset.label}
                type="button"
                className="preset"
                onClick={() => {
                  setChat((current) => ({ ...current, ...preset.patch }));
                  void ask(preset.patch);
                }}
              >
                {preset.label}
              </button>
            ))}
          </div>

          <form
            className="chat-form"
            onSubmit={(event) => {
              event.preventDefault();
              void ask();
            }}
          >
            <label className="search-field">
              <MessageSquare size={16} aria-hidden="true" />
              <input
                value={chat.query}
                onChange={(event) => updateChat("query", event.target.value)}
                placeholder="What Python version should the Atlas backend use?"
                aria-label="Question for the memory graph"
              />
            </label>
            <div className="chat-scope">
              <label>
                <span>Project</span>
                <input value={chat.project} onChange={(event) => updateChat("project", event.target.value)} />
              </label>
              <label>
                <span>Environment</span>
                <select
                  value={chat.environment}
                  onChange={(event) => updateChat("environment", event.target.value)}
                >
                  <option value="">Any</option>
                  <option value="production">production</option>
                  <option value="staging">staging</option>
                </select>
              </label>
              <label>
                <span>As of</span>
                <input
                  type="date"
                  value={chat.asOf}
                  onChange={(event) => updateChat("asOf", event.target.value)}
                />
              </label>
              <button type="submit" className="btn btn-primary" disabled={asking}>
                <Send size={14} aria-hidden="true" />
                {asking ? "Thinking…" : "Ask"}
              </button>
            </div>
          </form>

          {chatError ? <p className="form-error">{chatError}</p> : null}

          {explanation ? (
            <div className="explain-output">
              <div className={`explain-answer ${explanation.narration.mode === "llm" ? "is-llm" : ""}`}>
                <div className="explain-answer-head">
                  {explanation.narration.mode === "llm" ? (
                    <Sparkles size={14} aria-hidden="true" />
                  ) : (
                    <Database size={14} aria-hidden="true" />
                  )}
                  <span>
                    {explanation.narration.mode === "llm"
                      ? "Advisory narration · model over grounded facts"
                      : "Deterministic explanation"}
                  </span>
                </div>
                <p className="explain-answer-text">{explanation.narration.text}</p>
                {explanation.narration.error ? (
                  <p className="explain-fact-note">Narration fallback: {explanation.narration.error}</p>
                ) : null}
              </div>

              <div className="retrieval-summary">
                <span>
                  <strong>{explanation.retrieval.result_count}</strong> retrieved
                </span>
                <span>
                  confidence <strong>{percent(explanation.retrieval.retrieval_confidence)}</strong>
                </span>
                <span>
                  <strong>{explanation.retrieval.latency_ms.toFixed(1)}</strong> ms
                </span>
                <span>
                  as of <strong>{explanation.as_of.slice(0, 10)}</strong>
                </span>
              </div>

              {hasFacts ? (
                <div className="explain-groups">
                  {groupOrder.map(({ key, label }) => {
                    const items = explanation.groups[key];
                    if (items.length === 0) return null;
                    const meta = statusMeta[key] ?? statusMeta.active;
                    const Icon =
                      key === "active"
                        ? CheckCircle2
                        : key === "historical"
                          ? Archive
                          : key === "rejected"
                            ? XCircle
                            : key === "future"
                              ? Database
                              : AlertTriangle;
                    return (
                      <section className={`explain-group tone-${meta.tone}`} key={key}>
                        <header className="explain-group-head">
                          <span className={`status-pill tone-${meta.tone}`}>
                            <Icon size={12} aria-hidden="true" />
                            {label}
                          </span>
                          <span className="explain-group-count">{items.length}</span>
                        </header>
                        <div className="explain-facts">
                          {items.map((fact) => (
                            <FactCard key={fact.id} fact={fact} />
                          ))}
                        </div>
                      </section>
                    );
                  })}
                </div>
              ) : (
                <p className="panel-empty">
                  No stored memory matches this question. Add one with the composer, then ask again.
                </p>
              )}

              {explanation.excluded.some((item) => item.reason !== "low_relevance") ? (
                <details className="exclusion-trace">
                  <summary>
                    Why{" "}
                    {explanation.excluded.filter((item) => item.reason !== "low_relevance").length} other
                    memories were left out
                  </summary>
                  <ul>
                    {explanation.excluded
                      .filter((item) => item.reason !== "low_relevance")
                      .map((item) => (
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
      </div>
    </div>
  );
}
