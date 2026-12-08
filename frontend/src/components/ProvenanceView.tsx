import { AlertTriangle, Check, Fingerprint } from "lucide-react";
import type { ProvenanceAudit } from "../types";

interface Props {
  audit: ProvenanceAudit;
}

export function ProvenanceView({ audit }: Props) {
  const incomplete = audit.rows.filter((row) => !row.complete);
  return (
    <div className="view">
      <header className="view-head">
        <div>
          <p className="eyebrow">Provenance audit</p>
          <h1>A fact without a source is a rumor</h1>
          <p className="view-lede">
            Coverage is computed from the stored provenance fields, not asserted. Every memory should
            name its source, author, collection method, and source trust.
          </p>
        </div>
        <div className="view-stat">
          <span className="view-stat-value">{audit.coverage.toFixed(0)}%</span>
          <span className="view-stat-label">
            {audit.complete} of {audit.total} memories complete
          </span>
        </div>
      </header>

      <section className="coverage-ledger">
        <div className="coverage-track">
          <span style={{ width: `${audit.coverage}%` }} />
        </div>
        <div className="coverage-gaps">
          <Fingerprint size={16} aria-hidden="true" />
          {incomplete.length === 0 ? (
            <span>Every memory has the full provenance set.</span>
          ) : (
            <span>
              {incomplete.length} memor{incomplete.length === 1 ? "y is" : "ies are"} missing at least one
              provenance field.
            </span>
          )}
        </div>
      </section>

      <div className="provenance-layout">
        <section className="table-panel">
          <h2 className="section-heading">Evidence register</h2>
          <div className="table-scroll">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Memory</th>
                  <th>Source</th>
                  <th>Author</th>
                  <th>Method</th>
                  <th className="num">Trust</th>
                  <th className="num">Conf.</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {audit.rows.map((row) => (
                  <tr key={row.memory_id}>
                    <td>
                      <span className="table-primary">{row.content}</span>
                      <code className="table-id">{row.memory_id}</code>
                    </td>
                    <td>{row.source}</td>
                    <td className={row.author ? undefined : "cell-missing"}>
                      {row.author ?? "not recorded"}
                    </td>
                    <td>{row.collection_method}</td>
                    <td className="num">{Math.round(row.source_trust * 100)}%</td>
                    <td className="num">{Math.round(row.confidence * 100)}%</td>
                    <td>
                      {row.complete ? (
                        <span className="table-complete">
                          <Check size={13} aria-hidden="true" /> complete
                        </span>
                      ) : (
                        <span className="table-incomplete">
                          <AlertTriangle size={13} aria-hidden="true" /> {row.missing.join(", ")}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <aside className="source-panel">
          <h2 className="section-heading">Sources in the graph</h2>
          <ul className="source-list">
            {audit.sources.map((source) => (
              <li key={source.source}>
                <span className="source-name">{source.source}</span>
                <span className="source-count">{source.count}</span>
                <span className="source-bar" aria-hidden="true">
                  <span
                    style={{
                      width: `${Math.round((source.count / Math.max(1, audit.total)) * 100)}%`,
                    }}
                  />
                </span>
              </li>
            ))}
          </ul>
          <p className="source-note">
            The rejected anonymous blog is still stored so the audit can show what was refused and why.
          </p>
        </aside>
      </div>
    </div>
  );
}
