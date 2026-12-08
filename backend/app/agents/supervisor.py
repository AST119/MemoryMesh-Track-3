"""Supervisor agent.

The supervisor owns the run, applies the locked policy, and is the only
component allowed to mutate the graph.
"""

from __future__ import annotations

import time
from typing import Any

from ..clock import iso, now
from ..policy import decide_policy
from ..repository import Repository
from ..schemas import MemoryIn
from .base import Handoff
from .contradiction import ContradictionWorker
from .ingest import IngestWorker
from .judge import JudgeWorker
from .provenance import ProvenanceWorker
from .retrieval_worker import RetrievalWorker
from .temporal_worker import TemporalWorker


class Supervisor:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.ingest_worker = IngestWorker()
        self.contradiction_worker = ContradictionWorker(repo)
        self.temporal_worker = TemporalWorker()
        self.provenance_worker = ProvenanceWorker()
        self.judge_worker = JudgeWorker()
        self.retrieval_worker = RetrievalWorker(repo)

    def ingest(self, request: dict[str, Any] | MemoryIn, mode: str = "api") -> dict[str, Any]:
        started = now()
        input_plain = request.model_dump(mode="json") if isinstance(request, MemoryIn) else dict(request)
        run_id = self.repo.create_agent_run(mode, input_plain, started)
        seq = 0
        handoffs: list[dict[str, Any]] = []

        def record(handoff: Handoff) -> None:
            nonlocal seq
            self.repo.add_agent_step(
                run_id=run_id,
                seq=seq,
                worker=handoff.worker,
                status=handoff.status,
                context=handoff.context,
                output=handoff.persisted_output(),
                evidence=handoff.evidence,
                context_tokens=handoff.context_tokens,
                latency_ms=handoff.latency_ms,
            )
            handoffs.append(
                {
                    "seq": seq,
                    "worker": handoff.worker,
                    "to": handoff.to,
                    "status": handoff.status,
                    "summary": handoff.summary,
                    "latency_ms": handoff.latency_ms,
                    "context_tokens": handoff.context_tokens,
                    "evidence": handoff.evidence,
                }
            )
            seq += 1

        ingest_handoff = self.ingest_worker.run(request)
        record(ingest_handoff)
        if ingest_handoff.status != "complete" or not ingest_handoff.data:
            summary = ingest_handoff.summary
            self.repo.finish_agent_run(run_id, "ERROR", "error", summary, started)
            return {
                "run_id": run_id,
                "decision": "ERROR",
                "status": "error",
                "summary": summary,
                "memory": None,
                "handoffs": handoffs,
            }

        candidate = ingest_handoff.data
        contradiction_handoff = self.contradiction_worker.run(candidate)
        record(contradiction_handoff)
        conflict_report = contradiction_handoff.data

        temporal_handoff = self.temporal_worker.run(candidate, conflict_report["conflicts"])
        record(temporal_handoff)
        temporal_report = temporal_handoff.data

        provenance_handoff = self.provenance_worker.run(candidate)
        record(provenance_handoff)
        provenance_result = provenance_handoff.data

        judge_handoff = self.judge_worker.run(
            candidate,
            conflict_report,
            temporal_report,
            provenance_result,
        )
        record(judge_handoff)
        judge_result = judge_handoff.data

        decision = decide_policy(
            candidate,
            conflict_report,
            temporal_report,
            provenance_result,
            judge_result,
        )

        apply_started = time.perf_counter()
        applied = self._apply(candidate, decision)
        apply_latency = max(1, int((time.perf_counter() - apply_started) * 1000))
        supervisor_handoff = Handoff(
            worker="supervisor",
            to="retrieval",
            status="complete",
            summary=f"Applied {decision['decision']}: {decision['reason']}",
            context={
                "decision": decision["decision"],
                "target_ids": decision["target_ids"],
                "judge_score": judge_result["overall"],
                "policy": decision["reason"],
            },
            output={
                "decision": decision["decision"],
                "memory_id": applied["memory"]["id"] if applied.get("memory") else None,
                "conflict_id": applied["conflict"]["id"] if applied.get("conflict") else None,
                "status": decision["decision"],
                "reason": decision["reason"],
            },
            evidence=decision["target_ids"],
            data=applied,
            context_tokens=0,
            latency_ms=apply_latency,
        )
        record(supervisor_handoff)

        retrieval_handoff = self.retrieval_worker.run(candidate, candidate["content"])
        record(retrieval_handoff)

        run_status = "needs_review" if decision["decision"] == "REVIEW" else "complete"
        summary = f"{decision['decision']}: {decision['reason']}"
        self.repo.finish_agent_run(run_id, decision["decision"], run_status, summary, started)

        return {
            "run_id": run_id,
            "decision": decision["decision"],
            "status": run_status,
            "summary": summary,
            "memory": applied.get("memory"),
            "conflict": applied.get("conflict"),
            "judge": judge_result,
            "temporal": temporal_report,
            "provenance": provenance_result,
            "contradiction": conflict_report,
            "retrieval": retrieval_handoff.data,
            "handoffs": handoffs,
        }

    # ------------------------------------------------------------------
    # Mutation policy application
    # ------------------------------------------------------------------
    def _apply(self, candidate: dict[str, Any], decision: dict[str, Any]) -> dict[str, Any]:
        action = decision["decision"]
        target_ids = decision.get("target_ids", [])
        evidence = {
            "policy": decision["reason"],
            "judge_score": decision.get("judge_score"),
            "targets": target_ids,
        }

        if action == "MERGE":
            target = self.repo.get_memory(target_ids[0])
            if not target:
                return {"memory": None, "conflict": None}
            provenance = dict(target.get("provenance", {}))
            merged = list(provenance.get("merged_sources", []))
            merged.append(candidate.get("provenance", {}))
            provenance["merged_sources"] = merged
            memory = self.repo.update_memory(
                target["id"],
                {
                    "provenance": provenance,
                    "confidence": round(max(float(target["confidence"]), float(candidate["confidence"])), 3),
                    "resolution_note": "Merged duplicate evidence into the existing fact.",
                },
            )
            self.repo.add_edge(target["id"], candidate["id"], "derived_from", {"merged": True})
            return {"memory": memory, "conflict": None}

        if action == "REJECT":
            memory = self.repo.insert_memory(
                {
                    **candidate,
                    "status": "rejected",
                    "resolution_note": decision["reason"],
                }
            )
            for target_id in target_ids:
                self.repo.add_edge(memory["id"], target_id, "contradicts", {"resolved": True, "rejected": True})
            conflict = None
            if target_ids:
                conflict = self.repo.insert_conflict(
                    [memory["id"], *target_ids],
                    decision="REJECT",
                    status="resolved",
                    explanation=decision["reason"],
                    context_key=f"{candidate['entity']}:{candidate['attribute']}",
                    evidence=evidence,
                    resolution="Candidate retained as rejected evidence for audit.",
                )
            return {"memory": memory, "conflict": conflict}

        if action in {"REPLACE", "MODIFY"}:
            memory = self.repo.insert_memory(
                {
                    **candidate,
                    "status": decision.get("new_status", "active"),
                    "supersedes": target_ids,
                    "resolution_note": decision["reason"],
                }
            )
            for target_id in target_ids:
                target = self.repo.get_memory(target_id)
                if not target:
                    continue
                updates: dict[str, Any] = {
                    "status": decision.get("old_status") or "historical",
                    "superseded_by": memory["id"],
                    "resolution_note": (
                        f"Superseded by {memory['id']} via {decision['decision']}: "
                        f"{decision['reason']}"
                    ),
                }
                if decision.get("infer_valid_until") and not target.get("valid_until"):
                    updates["valid_until"] = candidate["valid_from"]
                self.repo.update_memory(target_id, updates)
                self.repo.add_edge(memory["id"], target_id, "supersedes", {"confidence": memory["confidence"]})
                self.repo.add_edge(target_id, memory["id"], "superseded_by", {"confidence": memory["confidence"]})
                self.repo.add_edge(target_id, memory["id"], "contradicts", {"resolved": True})
                if decision.get("infer_valid_until") or action == "MODIFY":
                    self.repo.add_edge(
                        target_id,
                        memory["id"],
                        "temporal_next",
                        {"boundary": candidate["valid_from"]},
                    )
            conflict = self.repo.insert_conflict(
                [memory["id"], *target_ids],
                decision=decision["decision"],
                status="resolved",
                explanation=decision["reason"],
                context_key=f"{candidate['entity']}:{candidate['attribute']}",
                evidence=evidence,
                resolution=(
                    f"New fact active; {len(target_ids)} prior fact(s) marked "
                    f"{decision.get('old_status') or 'historical'}."
                ),
            )
            return {"memory": memory, "conflict": conflict}

        if action == "COEXIST":
            memory = self.repo.insert_memory(
                {
                    **candidate,
                    "status": decision.get("new_status", "active"),
                    "resolution_note": decision["reason"],
                }
            )
            for target_id in target_ids:
                self.repo.add_edge(target_id, memory["id"], "same_entity", {"coexist": True})
            conflict = None
            if target_ids:
                conflict = self.repo.insert_conflict(
                    [memory["id"], *target_ids],
                    decision="COEXIST",
                    status="resolved",
                    explanation=decision["reason"],
                    context_key=f"{candidate['entity']}:{candidate['attribute']}",
                    evidence=evidence,
                    resolution="Facts retained as independently valid in different scopes.",
                )
            return {"memory": memory, "conflict": conflict}

        if action == "REVIEW":
            memory = self.repo.insert_memory(
                {
                    **candidate,
                    "status": "needs_review",
                    "resolution_note": decision["reason"],
                }
            )
            for target_id in target_ids:
                target = self.repo.get_memory(target_id)
                self.repo.update_memory(target_id, {"status": "needs_review"})
                self.repo.add_edge(target_id, memory["id"], "contradicts", {"resolved": False})
            severity = "high" if candidate.get("criticality") == "high" or any(
                (self.repo.get_memory(target_id) or {}).get("criticality") == "high"
                for target_id in target_ids
            ) else "normal"
            conflict = self.repo.insert_conflict(
                [memory["id"], *target_ids],
                decision="REVIEW",
                status="needs_review",
                explanation=decision["reason"],
                severity=severity,
                context_key=f"{candidate['entity']}:{candidate['attribute']}",
                evidence=evidence,
            )
            return {"memory": memory, "conflict": conflict}

        # CREATE
        memory = self.repo.insert_memory(
            {
                **candidate,
                "status": decision.get("new_status", "active"),
                "resolution_note": decision["reason"],
            }
        )
        return {"memory": memory, "conflict": None}
