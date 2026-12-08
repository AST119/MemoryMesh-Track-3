export type Status =
  | "active"
  | "historical"
  | "superseded"
  | "disputed"
  | "rejected"
  | "future"
  | "needs_review"
  | "merged";

export interface Provenance {
  source: string;
  source_type?: string;
  author?: string | null;
  collection_method?: string;
  source_uri?: string | null;
  retrieved_at?: string;
  source_trust: number;
  merged_sources?: Provenance[];
}

export interface Scope {
  project?: string;
  environment?: string;
  domain?: string;
  team?: string | null;
  criticality?: "normal" | "high";
}

export interface Memory {
  id: string;
  content: string;
  entity: string;
  attribute: string;
  value: string;
  polarity?: string;
  scope: Scope;
  observed_at: string;
  valid_from: string;
  valid_until: string | null;
  status: Status;
  confidence: number;
  provenance: Provenance;
  tags: string[];
  criticality: "normal" | "high";
  supersedes: string[];
  superseded_by: string | null;
  resolution_note: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface Edge {
  id?: number;
  source: string;
  target: string;
  type: string;
  metadata?: Record<string, unknown>;
  created_at?: string;
}

export interface Conflict {
  id: string;
  memory_ids: string[];
  status: string;
  decision: string;
  severity: "normal" | "high";
  context_key: string;
  explanation: string;
  evidence: Record<string, unknown>;
  created_at: string;
  resolved_at: string | null;
  resolution: string | null;
  memories: Memory[];
}

export interface GraphNode {
  id: string;
  label: string;
  short: string;
  status: Status;
  confidence: number;
  scope: Scope;
  valid_from: string;
  valid_until: string | null;
  entity: string;
  attribute: string;
  value: string;
  criticality: "normal" | "high";
  source: string | null;
}

export interface Graph {
  nodes: GraphNode[];
  edges: Edge[];
}

export interface Metrics {
  generated_at: string;
  total_memories: number;
  active_memories: number;
  archived_memories: number;
  status_counts: Record<string, number>;
  conflict_count: number;
  open_conflicts: number;
  conflict_detection_rate: number;
  conflict_detection: {
    score: number;
    detected: number;
    expected: number;
    pairs: Array<{ pair: string[]; detected: boolean; conflict_id: string | null; decision: string | null }>;
  };
  temporal_precision: number;
  temporal_checks: Array<{ id: string; expected: string; actual: string; passed: boolean }>;
  graph_consistency: number;
  graph_issues: string[];
  graph_nodes: number;
  graph_edges: number;
  provenance_coverage: number;
  provenance_complete: number;
  avg_memory_confidence: number;
  retrieval_latency_ms: number;
  retrieval_latency: { p50: number; p95: number; samples: number };
  retrieval_confidence: number;
  agent_handoff_success_rate: number;
  agent_step_count: number;
  decision_distribution: Record<string, number>;
  llm_judge: { enabled: boolean; mode: string; model: string | null; note: string };
  evaluation: null | {
    passed: boolean;
    pass_rate: number;
    passed_checks: number;
    total_checks: number;
    created_at: string;
  };
}

export interface TimelineEvent {
  type: "memory" | "conflict";
  date: string;
  end_date?: string | null;
  memory_id: string;
  title: string;
  status: string;
  label: string;
  severity?: string;
}

export interface RunStep {
  seq: number;
  worker: string;
  status: string;
  context: Record<string, unknown>;
  output: Record<string, unknown>;
  evidence: string[];
  context_tokens: number;
  latency_ms: number;
  created_at: string;
}

export interface Run {
  id: string;
  mode: string;
  input: Record<string, unknown>;
  decision: string;
  status: string;
  summary: string;
  started_at: string;
  finished_at: string;
  total_ms: number;
  steps?: RunStep[];
}

export interface RetrievalResult {
  memory_id: string;
  content: string;
  status: Status;
  value: string;
  confidence: number;
  score: number;
  relevance: number;
  scope_match: number;
  valid_from: string;
  valid_until: string | null;
  provenance: Provenance;
  why: { relevance: number; confidence: number; source_trust: number; scope_match: number };
}

export interface RetrievalResponse {
  query: string;
  context: Record<string, string>;
  as_of: string;
  include_historical: boolean;
  results: RetrievalResult[];
  excluded: Array<{ id: string; content: string; reason: string; relevance?: number }>;
  retrieval_confidence: number;
  latency_ms: number;
  tokens: number;
  candidate_count: number;
  result_count: number;
}

export interface Dashboard {
  server_time: string;
  metrics: Metrics;
  graph: Graph;
  conflicts: Conflict[];
  provenance: ProvenanceAudit;
  timeline: TimelineEvent[];
  runs: Run[];
  latest_run: Run | null;
  retrieval_logs: Array<Record<string, unknown>>;
  evaluation: EvalReport | null;
  judge: { enabled: boolean; mode: string; model: string | null; note: string };
  meta: {
    seed_anchor: string | null;
    python_boundary: string | null;
    with_python_312: boolean | null;
    expected_conflict_count: number | null;
  };
}

export interface ProvenanceRow {
  memory_id: string;
  content: string;
  source: string;
  author: string | null;
  collection_method: string;
  source_trust: number;
  confidence: number;
  complete: boolean;
  missing: string[];
}

export interface ProvenanceAudit {
  coverage: number;
  complete: number;
  total: number;
  rows: ProvenanceRow[];
  sources: Array<{ source: string; count: number }>;
}

export interface EvalCheck {
  category: string;
  name: string;
  passed: boolean;
  expected: unknown;
  actual: unknown;
  detail: string | null;
}

export interface EvalReport {
  suite: string;
  generated_at: string;
  anchor: string;
  passed: boolean;
  pass_rate: number;
  total_checks: number;
  passed_checks: number;
  categories: Record<string, { passed: number; total: number }>;
  checks: EvalCheck[];
  locked: boolean;
  eval_id?: string;
}

export interface MemoryDetail {
  memory: Memory;
  edges: Edge[];
  related: Memory[];
  conflict: Conflict | null;
}

export interface ReplayResponse {
  before: Dashboard;
  after: Dashboard;
  result: {
    run_id: string;
    decision: string;
    status: string;
    summary: string;
    memory: Memory;
    handoffs: Array<{ seq: number; worker: string; to: string; status: string; summary: string; latency_ms: number; context_tokens: number }>;
  };
  evaluation: EvalReport;
  message: string;
}

export interface MemoryInPayload {
  content: string;
  assertion?: {
    entity: string;
    attribute: string;
    value: string;
    polarity?: "affirm" | "deny";
    transition?: boolean;
  };
  scope?: Scope;
  provenance: {
    source: string;
    source_type?: string;
    author?: string | null;
    collection_method?: string;
    source_uri?: string | null;
    source_trust?: number;
  };
  observed_at?: string;
  valid_from?: string;
  valid_until?: string;
  confidence?: number;
  tags?: string[];
}

export interface IngestResponse {
  run_id: string;
  decision: string;
  status: string;
  summary: string;
  memory: Memory | null;
  conflict: Conflict | null;
  handoffs: Array<{
    seq: number;
    worker: string;
    to: string;
    status: string;
    summary: string;
    latency_ms: number;
    context_tokens: number;
    evidence?: string[];
  }>;
  temporal?: Record<string, unknown>;
  provenance?: Record<string, unknown>;
  contradiction?: Record<string, unknown>;
  retrieval?: Record<string, unknown>;
}

export interface ExplainFact {
  id: string;
  content: string;
  entity: string;
  attribute: string;
  value: string;
  status: Status;
  stored_status: Status;
  confidence: number;
  valid_from: string;
  valid_until: string | null;
  scope: Scope;
  provenance: Provenance;
  resolution_note: string | null;
  relevance: number;
}

export interface ExplainResponse {
  query: string;
  context: Record<string, string>;
  as_of: string;
  answer: string;
  groups: {
    active: ExplainFact[];
    historical: ExplainFact[];
    needs_review: ExplainFact[];
    rejected: ExplainFact[];
    future: ExplainFact[];
  };
  excluded: Array<{ id: string; content: string; reason: string; relevance?: number }>;
  retrieval: {
    result_count: number;
    retrieval_confidence: number;
    latency_ms: number;
    tokens: number;
  };
  narration: {
    enabled: boolean;
    mode: "deterministic" | "llm";
    text: string;
    error?: string;
    note?: string;
  };
}
