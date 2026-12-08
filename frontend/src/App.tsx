import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, ArrowUpRight, BadgeCheck, Clock3, Sparkles, X } from "lucide-react";
import { api } from "./api";
import type { Dashboard, ReplayResponse } from "./types";
import { decisionMeta, errorMessage, formatDateTime, formatTime, statusMeta } from "./lib";
import { Sidebar, type View } from "./components/Sidebar";
import { MetricStrip } from "./components/MetricStrip";
import { GraphView } from "./components/GraphView";
import { Inspector } from "./components/Inspector";
import { Timeline } from "./components/Timeline";
import { ConflictsView } from "./components/ConflictsView";
import { ProvenanceView } from "./components/ProvenanceView";
import { AgentsView } from "./components/AgentsView";
import { EvaluationView } from "./components/EvaluationView";
import { CustomMemoryView } from "./components/CustomMemoryView";
import { RetrievalConsole } from "./components/RetrievalConsole";

const POLL_MS = 5000;

export default function App() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [view, setView] = useState<View>("overview");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [replaySummary, setReplaySummary] = useState<ReplayResponse | null>(null);
  const [replaying, setReplaying] = useState(false);
  const [evalPending, setEvalPending] = useState(false);
  const [evalError, setEvalError] = useState<string | null>(null);
  const inFlight = useRef(false);

  const load = useCallback(async (silent = false) => {
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      const data = await api.dashboard();
      setDashboard(data);
      setOffline(false);
      setSelectedId((current) => {
        if (current && data.graph.nodes.some((node) => node.id === current)) return current;
        return (
          data.graph.nodes.find((node) => node.id === "mem_py312_atlas")?.id ??
          data.graph.nodes.find((node) => node.status === "active")?.id ??
          data.graph.nodes[0]?.id ??
          null
        );
      });
    } catch (error) {
      if (!silent) setOffline(true);
      else setOffline(true);
    } finally {
      inFlight.current = false;
    }
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") void load(true);
    }, POLL_MS);
    return () => window.clearInterval(timer);
  }, [load]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 6500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  async function handleReplay() {
    setReplaying(true);
    setEvalError(null);
    try {
      const result = await api.replay();
      setReplaySummary(result);
      setDashboard(result.after);
      setSelectedId(result.result.memory?.id ?? null);
      setView("overview");
      setToast(result.message);
    } catch (error) {
      setToast(`Replay failed: ${errorMessage(error)}`);
    } finally {
      setReplaying(false);
    }
  }

  async function handleEvalRun() {
    setEvalPending(true);
    setEvalError(null);
    try {
      await api.runEvaluation();
      await load();
      setToast("Evaluation suite re-ran against a fresh seeded database.");
    } catch (error) {
      setEvalError(errorMessage(error));
    } finally {
      setEvalPending(false);
    }
  }

  async function handleResolved(message: string) {
    setToast(message);
    await load();
  }

  async function handleMemoryChanged() {
    await load();
    setToast("Custom memory processed through the supervisor.");
  }

  function openConflicts() {
    setView("conflicts");
  }

  const metrics = dashboard?.metrics ?? null;
  const latestEval = dashboard?.evaluation ?? null;
  const activeFact = dashboard?.graph.nodes.find((node) => node.id === "mem_py312_atlas");
  const oldFact = dashboard?.graph.nodes.find((node) => node.id === "mem_py310_atlas");

  return (
    <div className="shell">
      <Sidebar
        view={view}
        onViewChange={setView}
        online={!offline}
        judgeEnabled={Boolean(dashboard?.judge.enabled)}
        evalPassed={latestEval ? latestEval.passed : null}
        replaying={replaying}
        onReplay={handleReplay}
      />

      <main className="main">
        <header className="topbar">
          <div className="topbar-context">
            <span className="topbar-kicker">SNH-AI-03</span>
            <span className="topbar-title">Memory observatory</span>
            <span className="topbar-sep" aria-hidden="true" />
            <span className="topbar-seed">
              Anchor {dashboard?.meta.seed_anchor ? formatDateTime(dashboard.meta.seed_anchor) : "loading"}
            </span>
          </div>
          <div className="topbar-live">
            <span className={`live-dot${offline ? " is-offline" : ""}`} aria-hidden="true" />
            <span>{offline ? "Reconnecting" : "Live"}</span>
            <span className="topbar-clock">
              <Clock3 size={13} aria-hidden="true" />
              {dashboard ? formatTime(dashboard.server_time) : "--:--:--"} UTC
            </span>
            <span className="topbar-poll">polling {POLL_MS / 1000}s</span>
          </div>
        </header>

        {offline ? (
          <div className="offline-banner" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <span>
              The dashboard cannot reach the backend. Start it with{" "}
              <code>uvicorn app.main:app --reload</code> from <code>backend/</code>.
            </span>
          </div>
        ) : null}

        {replaySummary ? (
          <div className="replay-banner" role="status">
            <Sparkles size={16} aria-hidden="true" />
            <p>
              Replay complete: <strong>{replaySummary.result.decision}</strong> applied in{" "}
              {replaySummary.result.handoffs.length} handoffs. Before:{" "}
              {replaySummary.before.metrics.active_memories} active /{" "}
              {replaySummary.before.metrics.open_conflicts} open conflicts. After:{" "}
              {replaySummary.after.metrics.active_memories} active /{" "}
              {replaySummary.after.metrics.open_conflicts} open conflicts. Evaluation{" "}
              {replaySummary.evaluation.passed_checks}/{replaySummary.evaluation.total_checks} passed.
            </p>
            <button type="button" aria-label="Dismiss replay summary" onClick={() => setReplaySummary(null)}>
              <X size={15} aria-hidden="true" />
            </button>
          </div>
        ) : null}

        <MetricStrip metrics={metrics} />

        {view === "overview" ? (
          <div className="view overview">
            <header className="view-head observatory-head">
              <div>
                <p className="eyebrow">Memory observatory</p>
                <h1>Two truths, separated by a date</h1>
                <p className="view-lede">
                  Project Atlas ran Python 3.10 until the June release. The graph keeps 3.10 as history,
                  returns 3.12 as current, and shows exactly which source moved the boundary.
                </p>
              </div>
              <div className="truth-pair" aria-label="Canonical temporal conflict">
                <div className="truth-cell">
                  <span className="truth-label">Then</span>
                  <code>{oldFact?.value ?? "3.10"}</code>
                  <span className="truth-window">{oldFact ? statusMeta[oldFact.status]?.label : "historical"}</span>
                </div>
                <span className="truth-arrow" aria-hidden="true">
                  →
                </span>
                <div className="truth-cell is-current">
                  <span className="truth-label">Now</span>
                  <code>{activeFact?.value ?? "3.12"}</code>
                  <span className="truth-window">{activeFact ? statusMeta[activeFact.status]?.label : "active"}</span>
                </div>
              </div>
            </header>

            <div className="overview-grid">
              {dashboard ? (
                <GraphView graph={dashboard.graph} selectedId={selectedId} onSelect={setSelectedId} />
              ) : (
                <div className="graph-panel">
                  <div className="panel-heading">
                    <div>
                      <p className="eyebrow">Memory graph</p>
                      <h2>Loading the graph…</h2>
                    </div>
                  </div>
                  <div className="graph-canvas graph-loading">
                    <span className="skeleton skeleton-graph" />
                  </div>
                </div>
              )}
              <Inspector
                selectedId={selectedId}
                onSelect={setSelectedId}
                onOpenConflicts={openConflicts}
              />
            </div>

            <div className="lower-grid">
              <section className="panel timeline-panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">Conflict timeline</p>
                    <h2>What changed, and what refused to</h2>
                  </div>
                </div>
                <Timeline events={dashboard?.timeline ?? []} onSelectMemory={setSelectedId} compact />
              </section>

              <section className="panel eval-snapshot">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">Quality gate</p>
                    <h2>Evaluation snapshot</h2>
                  </div>
                  <button type="button" className="link-button" onClick={() => setView("evaluation")}>
                    Full scorecard <ArrowUpRight size={13} aria-hidden="true" />
                  </button>
                </div>
                {latestEval ? (
                  <>
                    <div className="snapshot-score">
                      <span className={`snapshot-number tone-${latestEval.passed ? "moss" : "vermilion"}`}>
                        {latestEval.passed_checks}/{latestEval.total_checks}
                      </span>
                      <div>
                        <p className="snapshot-verdict">
                          {latestEval.passed ? "All deterministic checks pass" : "Checks need attention"}
                        </p>
                        <p className="snapshot-time">
                          <BadgeCheck size={13} aria-hidden="true" /> Locked suite ·{" "}
                          {formatDateTime(latestEval.generated_at)}
                        </p>
                      </div>
                    </div>
                    <dl className="snapshot-facts">
                      <div>
                        <dt>Conflict detection</dt>
                        <dd>{metrics ? `${metrics.conflict_detection_rate.toFixed(0)}%` : "—"}</dd>
                      </div>
                      <div>
                        <dt>Handoff success</dt>
                        <dd>{metrics ? `${metrics.agent_handoff_success_rate.toFixed(0)}%` : "—"}</dd>
                      </div>
                      <div>
                        <dt>Judge</dt>
                        <dd>{dashboard?.judge.enabled ? dashboard.judge.model ?? "advisory" : "deterministic"}</dd>
                      </div>
                    </dl>
                    <div className="decision-mix">
                      {Object.entries(metrics?.decision_distribution ?? {}).map(([decision, count]) => (
                        <span key={decision} className={`decision-chip tone-${decisionMeta[decision]?.tone ?? "ink"}`}>
                          {decisionMeta[decision]?.label ?? decision} {count}
                        </span>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="panel-empty">No evaluation recorded yet. Run the locked suite from the Evaluation view.</p>
                )}
              </section>
            </div>

            <RetrievalConsole />
          </div>
        ) : null}

        {view === "conflicts" && dashboard ? (
          <ConflictsView conflicts={dashboard.conflicts} onResolved={handleResolved} />
        ) : null}

        {view === "provenance" && dashboard ? <ProvenanceView audit={dashboard.provenance} /> : null}

        {view === "agents" && dashboard ? (
          <AgentsView latestRun={dashboard.latest_run} runs={dashboard.runs} onSelectMemory={setSelectedId} />
        ) : null}

        {view === "evaluation" ? (
          <EvaluationView
            report={latestEval}
            onRun={handleEvalRun}
            pending={evalPending}
            error={evalError}
          />
        ) : null}

        {view === "custom" ? <CustomMemoryView onChanged={handleMemoryChanged} /> : null}

        {!dashboard && !offline ? <p className="boot-note">Opening the memory observatory…</p> : null}
      </main>

      {toast ? (
        <div className="toast" role="status">
          <span>{toast}</span>
          <button type="button" aria-label="Dismiss message" onClick={() => setToast(null)}>
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      ) : null}
    </div>
  );
}
