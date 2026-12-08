# MemoryMesh

**Conflict-aware long-term AI memory.** Hackathon submission for **SNH-AI-03**.

MemoryMesh treats memory as a *claim with a lifetime and a receipt*, not a row of text with a
delete button. Every fact carries a temporal validity window, a source with trust, and a conflict
history. When new evidence arrives, a supervisor runs a fixed pipeline — **ingest → contradiction
→ temporal → provenance → judge → retrieval** — applies a locked resolution policy, and either
updates the graph or routes the decision to a human.

The dashboard is a live memory observatory: the graph, the conflict ledger, the provenance audit,
the agent handoffs, the retrieval console, and the evaluation scorecard are all reading the same
running API.

---

## The seeded story

**Project Atlas ran Python 3.10 until the June release. Then 3.12 shipped.**

| Fact | Source | Trust | Confidence | Window | Outcome |
|---|---|---|---|---|---|
| `python_version = 3.10` | Atlas engineering handbook | 0.90 | 0.92 | 2024-06-21 → 2026-06-11 | **historical** |
| `python_version = 3.12` | Atlas 2026.06 release notes | 0.96 | 0.97 | 2026-06-11 → open | **active** |
| `python_version = 3.8` | Anonymous engineering blog | 0.18 | 0.42 | 2026-11-28 → open | **rejected** |
| `python_version = 3.10` (staging) | Atlas staging runbook | 0.84 | 0.86 | 2024-12-13 → open | **active, scoped** |
| `postgres_major_version = 15` | Architecture decision 014 | 0.91 | 0.90 | 2024-12-18 → 2026-09-09 | **historical** |
| `postgres_major_version = 16` | 2026 database migration record | 0.94 | 0.95 | 2026-09-09 → open | **active** |
| `retention_days = 30` | Atlas security policy v3 | 0.91 | 0.91 | 2025-12-08 → open | **needs review** |
| `retention_days = 90` | Atlas compliance guidance 2026 | 0.90 | 0.90 | 2025-12-10 → open | **needs review** |

The canonical Python upgrade auto-resolves to `REPLACE`: the windows are disjoint and the release
note is authoritative. The retention conflict has two credible, current sources with almost
identical trust and no temporal winner, so it correctly waits for a person. The anonymous 3.8 claim
is rejected by the locked thresholds but kept as audit evidence.

Seed dates are anchored relative to boot time, so the demo is always "today". The evaluation suite
uses a frozen internal anchor so the quality gate is deterministic forever.

---

## Verified state

| Check | Result |
|---|---|
| Backend test suite | **38 passed** (`pytest -q`) |
| Locked evaluation | **15 / 15 checks, 100 %** |
| Frontend production build | **passes** (`tsc -b && vite build`) |
| Browser verification | all six views, replay, human resolution, retrieval, evaluation |
| Conflict detection rate | **100 %** (4 / 4 seeded pairs) |
| Temporal precision | **100 %** (4 / 4 canonical fixtures) |
| Graph consistency | **100** (10 nodes, 15 edges, no dangling edges or cycles) |
| Provenance coverage | **90 %** (9 / 10 — the anonymous blog is intentionally missing an author) |
| Retrieval latency | **p95 ≈ 30 ms** locally, offline |

Numbers are measured, not projected. Retrieval latency varies with hardware.

---

## Quick start

### Prerequisites

- Python **3.10+** (the venv in this workspace runs 3.13.2)
- Node **20+** (this workspace runs 20.18.0; the frontend is pinned to Vite 6 for that reason)

### 1. Backend — FastAPI + SQLite

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

macOS / Linux:

```bash
python3 -m venv .venv
./.venv/bin/pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --reload --port 8000
```

The database is created and seeded on first boot at `backend/data/memorymesh.db`. Delete that file
to start from scratch (or press **Replay** in the UI, which reseeds the demo graph).

API docs: <http://127.0.0.1:8000/docs> · health: <http://127.0.0.1:8000/api/health>

### 2. Frontend — React + Vite (a separate service)

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The Vite dev server proxies `/api` to `http://127.0.0.1:8000`, so
the two services stay independent; only the JSON contract connects them.

### 3. Production preview (optional)

```powershell
cd frontend
npm run build
npm run preview
```

Open <http://127.0.0.1:4173>. The preview server also proxies `/api` to the backend. To deploy the
frontend on another host, set `VITE_API_BASE` at build time (e.g. `VITE_API_BASE=https://api.example.com`).

### Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

The suite covers the repository/schema, temporal reasoning, seed expectations, resolution policy,
retrieval, agent handoffs, the evaluation suite, and the full HTTP API contract.

---

## Five-minute demo script

1. **Observatory.** The hero reads *"Two truths, separated by a date."* The metric strip shows
   1 open conflict, 5 active / 10 total memories, 90 % provenance coverage, and 100 % temporal
   precision. The graph shows 3.10 as `Historical` flowing into 3.12 as `Active`.

2. **Replay.** Click **Replay 3.10 → 3.12** in the left rail. The backend reseeds the pre-upgrade
   graph, the supervisor ingests the release note, and the banner reports the decision (`REPLACE`),
   the 7 handoffs, before/after conflict counts, and 15/15 evaluation checks.

3. **Inspect.** Click the 3.12 node. The inspector shows the half-open window
   (`Jun 11, 2026 → open`), assertion confidence 97 %, source trust 96 %, the release-note
   provenance, the historical predecessor, and the policy sentence that moved the boundary.

4. **Resolve a human decision.** Open **Conflict ledger**. The PostgreSQL and anonymous-blog
   conflicts are already resolved with receipts. The retention conflict is open and marked
   *high stakes*. Add a note such as "Legal confirmed both retention classes apply", then click
   **Both apply**. Open conflicts drops 1 → 0; both facts stay active; the card becomes a resolved
   receipt; graph consistency stays 100 because the coexistence was explicitly approved.

5. **Ask the graph.** In the overview's retrieval console, ask *"What Python version should the
   Atlas backend use in production?"* The top result is 3.12. Expand **Why 5 memories were left
   out** to see per-memory exclusion reasons: `not current` for the old facts, `scope mismatch`
   for staging, `rejected` for the blog, `low relevance` for MFA. Try **Before the upgrade** to
   see the same question answered as of 2025, with the historical fact returned.

6. **Agents & retrieval.** The handoff chain shows every worker with its context-token count and
   evidence ids. Expand **Context handed to this worker** to see the isolated envelope. Only the
   supervisor mutates the graph.

7. **Evaluation.** The seal shows 15/15 with per-category bars. **Re-run suite** executes all
   checks against a fresh temporary database, so dashboard actions cannot flatter the score.

8. **Provenance.** The audit highlights the one incomplete memory (the anonymous blog has no
   recorded author) and lists every source with its share of the graph.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│  React 19 + Vite 6 dashboard  (frontend/, :5173)                     │
│  Observatory · Conflict ledger · Provenance · Agents · Evaluation    │
│  Polls GET /api/dashboard every 5 s; all actions are REST calls      │
└───────────────────────────────┬──────────────────────────────────────┘
                                │ JSON over HTTP (proxy in dev/preview)
┌───────────────────────────────▼──────────────────────────────────────┐
│  FastAPI service  (backend/, :8000)                                  │
│                                                                      │
│  Supervisor ──► ingest ─► contradiction ─► temporal ─► provenance    │
│       │              └──────────► judge ──────────┘                  │
│       │                              └─► retrieval                   │
│       │  applies the locked policy; workers only return evidence     │
│       ▼                                                              │
│  Repository (the only writer) ──► SQLite  backend/data/memorymesh.db │
│  memories · edges · conflicts · agent_runs · agent_steps ·           │
│  retrieval_logs · metric_snapshots · evaluations · meta              │
└──────────────────────────────────────────────────────────────────────┘
```

**Why SQLite?** Zero external services, a single inspectable file, and deterministic tests. The
repository layer is the only module that writes, so swapping in Postgres or a graph store would
not change the agents or the API.

**Why a supervisor and workers?** The pipeline mirrors how a careful engineering team handles a
claim: extract it, look for disagreement, check time, check the source, score it, then retrieve.
Each worker receives a narrow envelope and returns structured evidence; context isolation is
visible in the UI.

**Why polling?** A five-second dashboard poll is simpler and more robust than SSE for a demo, and
it exercises the same public API a real client would use.

---

## Core components

### 1. Memory graph — `backend/app/repository.py`, `seed.py`, `api.py:build_graph`

Memories are typed claims: `entity`, `attribute`, `value`, `polarity`, `scope`
(`project`/`environment`/`domain`/`team`/`criticality`), `observed_at`, a half-open validity window,
`status`, `confidence`, `provenance`, `tags`, and supersession links. Edges are typed:
`supersedes`, `superseded_by`, `contradicts`, `temporal_next`, `depends_on`, `same_entity`.

Memory statuses: `active`, `historical`, `needs_review`, `rejected`, plus transient `future` and
`merged` outcomes from the policy.

### 2. Contradiction engine — `backend/app/contradiction.py`

A candidate conflicts with an existing claim when they share `entity` + `attribute`, claim a
different value (or opposite polarity), and their scopes overlap on the context axes. Exact
restatements are treated as duplicates and merge evidence instead of reopening history. Rejected
rows are excluded from new decisions but retained for the audit trail. Detection deliberately stops
at *finding* conflicts; temporal and provenance reports supply the evidence for resolution.

### 3. Temporal reasoning — `backend/app/temporal.py`

Windows are half-open `[valid_from, valid_until)`, UTC, with a missing end meaning open-ended. The
temporal worker classifies the candidate as `future`, `historical`, or `active`, and describes its
relation to each existing fact: `successor`, `assumed_successor`, `simultaneous`, `disjoint`, or
`future`. `assumed_successor` handles change events ("moved", "migrated", "upgraded") that establish
the previous fact's effective end date. Retrieval accepts an `as_of` date and re-evaluates windows
at that instant.

An injectable clock (`MEMORYMESH_NOW`, `backend/app/clock.py`) makes screenshots and tests
reproducible.

### 4. Provenance tracker — `backend/app/policy.py:provenance_report`, `metrics.py:provenance_audit`

Every memory records source, source type, author, collection method, source URI, retrieval time, and
source trust. The provenance worker computes coverage and trust, and recommends rejection when
confidence or trust is below the locked floor. The audit view shows one row per memory, flags
missing fields, and aggregates sources so a viewer can see concentration.

### 5. Context-aware retrieval — `backend/app/retrieval.py`

Retrieval scores candidates with:

```
score = 0.55 * relevance + 0.25 * confidence + 0.12 * source_trust + 0.08 * scope_match
```

It applies the context filters (project, environment, domain, team), the `as_of` date, the
historical toggle, a `max_results` cap, and a token budget. Anything excluded is returned with a
reason — `low_relevance`, `scope_mismatch`, `not_current`, `not_valid_at_as_of`, `rejected`,
`needs_review` — which the console renders as an explicit exclusion trace instead of silently
dropping rows.

### 6. Supervisor + workers — `backend/app/agents/`

The supervisor owns the write path. Workers are **ingest**, **contradiction**, **temporal**,
**provenance**, **judge**, and **retrieval** (six types; more than the required three). Each
handoff is persisted with the worker name, sequence, summary, latency, context-token count,
truncated input, truncated output, and evidence ids. The supervisor persists the run, applies the
policy, marks the predecessor historical when required, adds edges, records the conflict, and
returns the finished run.

---

## Resolution policy (locked)

The thresholds are constants in `backend/app/policy.py` and are covered by tests:

| Constant | Value | Meaning |
|---|---|---|
| `REJECT_CONFIDENCE` | 0.50 | Below this a candidate cannot become active memory |
| `REJECT_TRUST` | 0.45 | Below this the source is not credible enough |
| `REPLACE_TRUST_DELTA` | 0.15 | Required trust advantage for a non-temporal replacement |
| `REPLACE_CONFIDENCE_DELTA` | 0.10 | Required confidence advantage alongside the trust delta |
| `REVIEW_DELTA` | 0.10 | Documentary threshold used in evidence summaries |

Evaluation order:

1. **MERGE** — the candidate restates an existing active fact (same scope and time).
2. **REJECT** — confidence < 0.50 **or** source trust < 0.45.
3. **CREATE** — no same-scope conflict.
4. **REPLACE** — the candidate is a temporally later, authoritative successor. The old fact keeps
   its history; `valid_until` is inferred at the boundary.
5. **COEXIST** — disjoint windows/scopes or a future-dated claim.
6. **MODIFY** — a precision refinement such as `3.12` → `3.12.4`.
7. **REPLACE** — trust Δ ≥ 0.15 **and** confidence Δ ≥ 0.10.
8. **REVIEW** — two credible, overlapping, current facts with no decisive advantage. Both become
   `needs_review`, are excluded from normal retrieval, and wait for a human.

Human resolutions (`POST /api/conflicts/{id}/resolve`) accept `REPLACE`, `COEXIST`, `REJECT`, or
`MODIFY` with an optional preferred memory and a note. The decision, note, timestamp, and edges are
persisted as the receipt shown in the ledger.

---

## Metrics shown on the dashboard

| Metric | Definition |
|---|---|
| **Open conflicts** | Conflicts whose status is not `resolved`, with the recorded total and detection rate |
| **Active memories** | Count of `active` memories; the sub-line shows total and all non-active memories |
| **Provenance coverage** | Memories with every required provenance field / all memories |
| **Retrieval confidence** | Mean confidence of returned results across recent retrieval logs |
| **Temporal precision** | Canonical memories whose classification matches the frozen expectations |
| **Graph consistency** | `100 − 12 × issues`; issues are dangling/self edges, supersession cycles, or duplicate active truths without an approved coexistence |
| **Conflict detection rate** | Known seeded pairs detected by the engine |
| **Handoff success** | Completed agent steps / persisted steps |
| **Decision mix** | Distribution of outcomes across recorded conflicts (`REPLACE`, `REJECT`, `REVIEW`, `COEXIST`, `MODIFY`) |

`GET /api/metrics/history` exposes the snapshots the dashboard writes, for a future time-series view.

---

## Evaluation — a repository artifact, not a victory lap

`POST /api/eval/run` builds a **temporary** database, seeds the same scenarios with a frozen anchor,
and runs 15 deterministic checks:

- **schema (1)** — every memory has the required fields.
- **graph (1)** — no dangling edges, cycles, or unapproved duplicate active truths.
- **conflict (2)** — all seeded pairs detected; the equal-trust retention conflict requires review.
- **temporal (4)** — 3.10 historically valid; 3.12 currently valid; 3.10 valid as of 2025; perfect
  classification on canonical fixtures.
- **retrieval (4)** — current production returns 3.12 and excludes 3.10; staging stays scoped;
  rejected low-trust memory is excluded.
- **provenance (2)** — coverage above threshold; low-trust evidence rejected by policy.
- **judge (1)** — the deterministic rubric produces a high-confidence `REPLACE` recommendation.

Because it runs on a fresh temporary database, dashboard actions can never change the score. The
optional LLM judge is **advisory**; policy safety and the evaluation score never depend on a network
call.

---

## API reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Liveness and version |
| `GET` | `/api/dashboard` | One payload with graph, conflicts, provenance, metrics, timeline, runs, evaluation, judge status |
| `GET` | `/api/meta` | Seed metadata and expectations |
| `GET` | `/api/memories` | List memories (`status`, `project`, `environment`, `domain`, `team`, `q` filters) |
| `GET` | `/api/memories/{id}` | Detail with edges and conflicts |
| `POST` | `/api/memories` | Ingest a claim through the supervisor |
| `GET` | `/api/graph` | Nodes and typed edges |
| `GET` | `/api/conflicts?status=` | Conflict ledger |
| `POST` | `/api/conflicts/{id}/resolve` | Human resolution |
| `GET` | `/api/timeline` | Memory and conflict events |
| `GET` | `/api/provenance/audit` | Per-memory coverage and sources |
| `GET` | `/api/retrieve` | Context-aware retrieval with exclusion trace |
| `GET` | `/api/retrieval/log` | Recent retrieval calls |
| `GET` | `/api/metrics` | Current computed metrics |
| `GET` | `/api/metrics/history` | Stored metric snapshots |
| `GET` | `/api/agents/runs` | Recent supervisor runs |
| `GET` | `/api/agents/runs/{id}` | Run detail with handoff steps |
| `POST` | `/api/demo/replay` | Reset the demo and replay the Python upgrade |
| `POST` | `/api/eval/run` | Run the locked evaluation on a fresh database |
| `GET` | `/api/eval/latest` | Latest stored evaluation report |
| `GET` | `/api/judge` | Deterministic vs advisory judge status |

Example — resolve the retention conflict:

```bash
curl -X POST http://127.0.0.1:8000/api/conflicts/<conflict_id>/resolve \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "COEXIST",
    "note": "Legal confirmed both retention classes apply. Approved by A. Rao."
  }'
```

Example — ingest a claim through the agent pipeline:

```bash
curl -X POST http://127.0.0.1:8000/api/memories \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Atlas moved its production backend to Python 3.12 in the June release.",
    "assertion": {
      "entity": "project.atlas.backend",
      "attribute": "python_version",
      "value": "3.12",
      "transition": true
    },
    "scope": {"project": "atlas", "environment": "production", "domain": "engineering"},
    "provenance": {
      "source": "Atlas 2026.06 release notes",
      "source_type": "release_note",
      "author": "Release Engineering",
      "collection_method": "release_note_parse",
      "source_trust": 0.96
    },
    "confidence": 0.97
  }'
```

The response includes the resulting memory, the decision, and the `run_id` whose steps are visible
at `GET /api/agents/runs/{run_id}`.

---

## Configuration

All configuration is environment-based; nothing is required for the demo.

| Variable | Default | Purpose |
|---|---|---|
| `MEMORYMESH_DB` | `backend/data/memorymesh.db` | SQLite path override (tests use temp files) |
| `MEMORYMESH_NOW` | real UTC | Freeze the clock for deterministic screenshots/tests |
| `MEMORYMESH_LLM_API_KEY` | unset | Enables the optional advisory judge |
| `MEMORYMESH_LLM_BASE_URL` | `https://api.openai.com/v1` | OpenAI-compatible endpoint |
| `MEMORYMESH_LLM_MODEL` | unset | Judge model id |
| `VITE_API_BASE` | empty (relative `/api`) | Frontend API origin for split deployment |

`.env.example` in `backend/` documents the same values. The app runs fully offline: built-in fonts,
no CDN, no telemetry, and the deterministic judge is the default.

---

## Repository layout

```
hackathon-3/
├── backend/
│   ├── app/
│   │   ├── agents/            # supervisor + ingest/contradiction/temporal/provenance/judge/retrieval
│   │   ├── api.py             # REST endpoints and dashboard payload
│   │   ├── clock.py           # injectable UTC clock
│   │   ├── config.py          # env + LLM settings
│   │   ├── contradiction.py   # conflict detection
│   │   ├── db.py              # SQLite schema/connection helpers
│   │   ├── demo.py            # canonical replay request and metadata
│   │   ├── evaluation.py      # 15 locked deterministic checks
│   │   ├── llm_judge.py       # optional advisory model call
│   │   ├── main.py            # app factory + startup seeding
│   │   ├── metrics.py         # detection, temporal, graph, provenance, retrieval metrics
│   │   ├── policy.py          # locked resolution policy + judge rubric
│   │   ├── repository.py      # the only writer
│   │   ├── retrieval.py       # scoring, filters, exclusion traces
│   │   ├── schemas.py         # request/response models
│   │   ├── seed.py            # scenarios and expectations
│   │   └── temporal.py        # windows, classification, relations
│   ├── tests/                 # 38 tests
│   ├── data/                  # SQLite database (gitignored)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/        # Sidebar, MetricStrip, GraphView, Inspector, Timeline,
│   │   │                      # ConflictsView, ProvenanceView, RetrievalConsole,
│   │   │                      # AgentsView, EvaluationView
│   │   ├── api.ts             # typed API client
│   │   ├── types.ts           # API contracts
│   │   ├── lib.ts             # status/decision metadata and formatters
│   │   ├── App.tsx            # shell, polling, replay, view switching
│   │   └── index.css          # warm-paper observatory design system
│   ├── public/favicon.svg
│   ├── index.html
│   ├── vite.config.ts         # /api proxy for dev and preview
│   └── package.json
├── docs/superpowers/
│   ├── specs/2026-12-08-memorymesh-design.md
│   └── plans/2026-12-08-memorymesh.md
└── README.md
```

---

## Design decisions and trade-offs

- **Deterministic workers first, LLM second.** The demo must never hinge on a key, rate limit, or
  network. The optional judge is an extension, clearly labelled advisory, and every safety decision
  is made by locked policy.
- **A single writer.** Only the repository mutates state, and only the supervisor calls the
  repository during ingest. That makes the handoff log trustworthy.
- **Half-open windows.** `[start, end)` avoids ambiguity at boundaries: a fact ending 2026-06-11 and
  its successor starting that day do not overlap by a microsecond.
- **Conflicts are data, not exceptions.** A `needs_review` memory is stored, shown, excluded from
  retrieval, and resolved with a receipt — it is never silently deleted.
- **The evaluation is part of the repo.** The checks, fixtures, thresholds, and frozen anchor live
  in code, so anyone can rerun the same gate.
- **Warm-paper observatory UI.** The visual language is deliberately editorial rather than
  "AI dashboard": serif headlines, monospace metadata, a deep-ink graph surface, and semantic color
  (vermilion for attention, cobalt for links, moss for healthy, amber for caution).

## Limitations and next steps

- **SQLite, single process.** Fine for a demo; a production deployment would need a server database
  and a migration path.
- **Lexical retrieval, not embeddings.** Relevance is token overlap with stopword removal. A vector
  or hybrid retriever would improve paraphrase recall without changing the contract.
- **The judge is one model, one rubric.** It is advisory and not calibrated across providers.
- **No authentication or tenancy.** The API is local-only; authorization and per-tenant scopes are
  future work.
- **Polling, not push.** The dashboard polls every 5 seconds; SSE or WebSockets would reduce latency
  for large installations.

---

## Acceptance checklist

| Requirement | Where |
|---|---|
| Memory graph with temporal validity | `repository.py`, `temporal.py`, graph view |
| Contradiction engine | `contradiction.py`, conflict ledger |
| Temporal reasoning | `temporal.py`, inspector windows, as-of retrieval |
| Provenance tracker | `policy.py`, provenance audit, coverage metric |
| Context-aware retrieval | `retrieval.py`, retrieval console, exclusion trace |
| Conflict demo | replay + human review flow |
| Supervisor + ≥ 3 worker types | `agents/` (6 workers), handoff trace view |
| Separate backend and frontend | `backend/`, `frontend/`, JSON API |
| Live dashboard metrics | metric strip, 5-second polling |
| Python 3.10 → 3.12 scenario | seed + replay |
| Offline, no key required | local fonts, deterministic judge, SQLite |
| Tests and evaluation | 38 tests, 15/15 locked checks |
| Thorough README | this file |

---

*Built for SNH-AI-03. The quality gate is a repository artifact, the conflicts have receipts, and
the graph knows what year it is.*
