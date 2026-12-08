# Task Plan: MemoryMesh — Conflict-Aware Long-Term AI Memory

Use this file as the durable roadmap for the task. Create it before complex work and keep it current as phases change.

## Goal

Deliver a hackathon-ready MemoryMesh demo: a FastAPI/SQLite memory engine with contradiction, temporal, provenance, retrieval, and supervisor/worker agents, plus a separate live React dashboard and reproducible conflict demo.

## Next Step

Deliver: summarize the verified demo, remaining limitations, and run instructions in README.md.

## Current Phase

Phase 6

## Phases

Break the task into three to seven verifiable phases. Use only `pending`, `in_progress`, or `complete` for each status and update the value when work advances.

Check each item after verifying its result. Keep the phase open while any item is unchecked. Record skipped or deferred steps in a note with the reason and any follow-up.

### Phase 1: Requirements & Discovery

- [x] Understand user intent
- [x] Identify constraints and requirements
- [x] Document findings in findings.md
- **Status:** complete

### Phase 2: Planning & Structure

- [x] Define technical approach
- [x] Write design doc and implementation plan
- [x] Create isolated project plan
- **Status:** complete

### Phase 3: Backend Implementation

- [x] Backend foundation and SQLite repository
- [x] Seed data and temporal model
- [x] Contradiction, policy, provenance, and retrieval engines
- [x] Supervisor/worker agent runtime with handoff logs
- [x] Metrics, evaluation, and API endpoints
- **Status:** complete

### Phase 4: Frontend Implementation

- [x] Scaffold separate React/Vite codebase
- [x] Build graph, conflict, provenance, retrieval, agent, and metrics views
- [x] Wire live polling and demo replay
- **Status:** complete

### Phase 5: Testing & Verification

- [x] Backend unit/API tests pass
- [x] Frontend TypeScript build passes
- [x] End-to-end browser verification and screenshots
- [x] Fix issues found
- **Status:** complete

### Phase 6: Delivery

- [x] Thorough README and run instructions
- [x] Acceptance criteria verified
- [x] Deliver final project
- **Status:** complete

### Phase 7: Custom Memory Test View

- [ ] Backend explain endpoint with active/historical/review/rejected classification
- [ ] Optional advisory LLM narration with deterministic fallback
- [ ] Backend contract tests for custom ingest and explanation
- [ ] Frontend custom-memory view with composer and grounded chat
- [ ] Browser verification on new chats and README update
- **Status:** in_progress

## Key Questions

Record important questions and replace them with answers as they are resolved.

1. Agent keys? — No key required; hybrid deterministic workers with optional advisory LLM judge.
2. Ground truth? — Authored and frozen as repository fixtures; no external grader.
3. Canonical conflict? — Auto-REPLACE because temporal windows are disjoint and the release note is authoritative.
4. High-stakes approval? — A separate equal-trust retention conflict uses `needs_review`.
5. Time anchoring? — Injectable clock; seed timestamps anchored relative to seed time.

## Decisions Made

Record significant choices and the reason for each one.

| Decision | Rationale |
|----------|-----------|
| FastAPI + SQLite backend | Zero external infrastructure; deterministic and inspectable. |
| Separate React/Vite frontend | Required service separation and better demo quality. |
| Deterministic workers + optional LLM judge | Reliable demo with an honest model-backed extension. |
| React Flow graph | Interactive graph with low custom-layout risk. |
| Polling instead of SSE | Simpler, sufficient for a live dashboard. |

## Errors Encountered

Record each distinct error, the attempt number, and the resolution. Change the approach before retrying a failed action.

| Error | Attempt | Resolution |
|-------|---------|------------|
| `tsc` rejected `EvalReport.created_at` | 1 | Use `generated_at` from the API contract |
| Browser `click` on stale refs failed with `DOM.getNodeForLocation` | 1 | Scroll the target into view and click through `browser.evaluate` |
| Graph nodes clipped after layout resize | 1 | Added `ResizeObserver` + `fitView` in `GraphView` |
| Graph consistency fell to 88 after approved coexistence | 1 | Treat human-approved COEXIST as consistent in `metrics.graph_consistency`; added API assertion |

## Notes

- Update phase status as work progresses: `pending` to `in_progress` to `complete`.
- Re-read the goal and next step before major decisions.
- Log errors promptly so failed approaches are not repeated.
