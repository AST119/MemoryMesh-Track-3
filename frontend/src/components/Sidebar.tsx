import {
  BadgeCheck,
  Fingerprint,
  FlaskConical,
  GitCompareArrows,
  RotateCcw,
  Telescope,
  Workflow,
} from "lucide-react";

export type View = "overview" | "conflicts" | "provenance" | "agents" | "evaluation" | "custom";

const navItems: Array<{ id: View; label: string; icon: typeof Telescope }> = [
  { id: "overview", label: "Observatory", icon: Telescope },
  { id: "conflicts", label: "Conflict ledger", icon: GitCompareArrows },
  { id: "provenance", label: "Provenance", icon: Fingerprint },
  { id: "agents", label: "Agents & retrieval", icon: Workflow },
  { id: "evaluation", label: "Evaluation", icon: BadgeCheck },
  { id: "custom", label: "Custom memory", icon: FlaskConical },
];

interface Props {
  view: View;
  onViewChange: (view: View) => void;
  online: boolean;
  judgeEnabled: boolean;
  evalPassed: boolean | null;
  replaying: boolean;
  onReplay: () => void;
}

export function Sidebar({
  view,
  onViewChange,
  online,
  judgeEnabled,
  evalPassed,
  replaying,
  onReplay,
}: Props) {
  return (
    <aside className="rail">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <div>
          <p className="brand-name">MemoryMesh</p>
          <p className="brand-sub">Conflict-aware memory</p>
        </div>
      </div>

      <nav className="rail-nav" aria-label="Dashboard sections">
        {navItems.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`rail-link${view === id ? " is-active" : ""}`}
            onClick={() => onViewChange(id)}
            aria-current={view === id ? "page" : undefined}
          >
            <Icon size={17} strokeWidth={1.7} aria-hidden="true" />
            <span>{label}</span>
            {id === "evaluation" && evalPassed !== null ? (
              <span className={`rail-dot ${evalPassed ? "tone-moss" : "tone-vermilion"}`} aria-hidden="true" />
            ) : null}
          </button>
        ))}
      </nav>

      <div className="rail-foot">
        <div className="rail-status">
          <span className={`live-dot${online ? "" : " is-offline"}`} aria-hidden="true" />
          <div>
            <p>{online ? "Backend live" : "Backend unreachable"}</p>
            <p className="rail-status-sub">
              {judgeEnabled ? "LLM judge advisory" : "Deterministic mode"}
            </p>
          </div>
        </div>
        <button type="button" className="replay-button" onClick={onReplay} disabled={replaying}>
          <RotateCcw size={15} aria-hidden="true" className={replaying ? "spin" : undefined} />
          {replaying ? "Replaying conflict…" : "Replay 3.10 → 3.12"}
        </button>
        <p className="rail-note">
          Replaying reseeds the demo graph and lets the supervisor resolve the Python upgrade again.
        </p>
      </div>
    </aside>
  );
}
