import { BadgeCheck, Lock, Play } from "lucide-react";
import type { EvalReport } from "../types";
import { formatDateTime } from "../lib";

interface Props {
  report: EvalReport | null;
  onRun: () => void;
  pending: boolean;
  error: string | null;
}

function renderValue(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function EvaluationView({ report, onRun, pending, error }: Props) {
  if (!report) {
    return (
      <div className="view">
        <header className="view-head">
          <div>
            <p className="eyebrow">Evaluation</p>
            <h1>The quality gate is a repository artifact</h1>
            <p className="view-lede">
              No hidden grader. The locked suite runs against a temporary seeded database and checks
              schema, graph integrity, conflict detection, temporal truth, retrieval guards, provenance,
              and judge behavior.
            </p>
          </div>
        </header>
        <section className="eval-empty">
          <p>No evaluation has been recorded yet.</p>
          <button type="button" className="btn btn-primary" onClick={onRun} disabled={pending}>
            <Play size={15} aria-hidden="true" /> {pending ? "Running…" : "Run evaluation"}
          </button>
          {error ? <p className="form-error">{error}</p> : null}
        </section>
      </div>
    );
  }

  const categories = Object.entries(report.categories);
  return (
    <div className="view">
      <header className="view-head">
        <div>
          <p className="eyebrow">Evaluation</p>
          <h1>The quality gate is a repository artifact</h1>
          <p className="view-lede">
            Deterministic first, judge second. These checks re-run against a fresh temporary database, so
            dashboard actions cannot make the score look better.
          </p>
        </div>
        <button type="button" className="btn" onClick={onRun} disabled={pending}>
          <Play size={15} aria-hidden="true" /> {pending ? "Running…" : "Re-run suite"}
        </button>
      </header>

      <div className="eval-layout">
        <section className="eval-seal-panel">
          <div className={`eval-seal${report.passed ? " is-pass" : " is-fail"}`}>
            <svg viewBox="0 0 120 120" role="img" aria-label={`${report.pass_rate}% pass rate`}>
              <circle cx="60" cy="60" r="52" className="seal-track" />
              <circle
                cx="60"
                cy="60"
                r="52"
                className="seal-progress"
                strokeDasharray={`${(report.pass_rate / 100) * 326.7} 326.7`}
              />
            </svg>
            <div className="seal-center">
              <strong>{report.passed_checks}</strong>
              <span>of {report.total_checks}</span>
            </div>
          </div>
          <p className="seal-verdict">{report.passed ? "All checks pass" : "Checks failing"}</p>
          <p className="seal-sub">
            <Lock size={13} aria-hidden="true" /> Locked suite · {report.suite}
          </p>
          <p className="seal-time">Last run {formatDateTime(report.generated_at)}</p>
          <div className="seal-categories">
            {categories.map(([category, counts]) => (
              <div className="seal-category" key={category}>
                <span>{category}</span>
                <strong>
                  {counts.passed}/{counts.total}
                </strong>
                <span className="seal-bar" aria-hidden="true">
                  <span style={{ width: `${(counts.passed / Math.max(1, counts.total)) * 100}%` }} />
                </span>
              </div>
            ))}
          </div>
        </section>

        <section className="eval-checks">
          <div className="eval-checks-head">
            <h2 className="section-heading">Checks</h2>
            <span className="mono-note">anchor {report.anchor.replace("T", " ").replace("Z", " UTC")}</span>
          </div>
          {categories.map(([category]) => {
            const checks = report.checks.filter((check) => check.category === category);
            return (
              <div className="check-group" key={category}>
                <h3>{category}</h3>
                <ul>
                  {checks.map((check) => (
                    <li className={check.passed ? "is-pass" : "is-fail"} key={check.name}>
                      <span className="check-icon" aria-hidden="true">
                        {check.passed ? <BadgeCheck size={16} /> : <span>!</span>}
                      </span>
                      <div>
                        <p className="check-name">{check.name}</p>
                        {!check.passed || check.detail ? (
                          <p className="check-detail">
                            expected <code>{renderValue(check.expected)}</code> · actual{" "}
                            <code>{renderValue(check.actual)}</code>
                            {check.detail ? ` · ${check.detail}` : ""}
                          </p>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </section>
      </div>
      {error ? <p className="form-error">{error}</p> : null}
    </div>
  );
}
