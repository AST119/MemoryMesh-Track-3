"""Retrieval worker: verify the post-resolution memory view."""

from __future__ import annotations

from typing import Any

from ..repository import Repository
from ..retrieval import retrieve
from .base import Handoff, TimedWorker


class RetrievalWorker(TimedWorker):
    name = "retrieval"
    next_worker = "supervisor"

    def __init__(self, repo: Repository):
        self.repo = repo

    def run(self, candidate: dict[str, Any], query: str | None = None) -> Handoff:
        query = query or candidate.get("content", "")
        scope = candidate.get("scope", {})
        context = {
            "query": query[:240],
            "scope": {
                "project": scope.get("project"),
                "environment": scope.get("environment"),
                "domain": scope.get("domain"),
            },
            "token_budget": 500,
        }
        return self.timed(context, lambda: self._run(query, scope))

    def _run(self, query: str, scope: dict[str, Any]) -> Handoff:
        result = retrieve(
            self.repo,
            query=query,
            context={
                "project": scope.get("project"),
                "environment": scope.get("environment"),
                "domain": scope.get("domain"),
            },
            max_results=6,
            token_budget=500,
        )
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=(
                f"Retrieved {result['result_count']} memory item(s); "
                f"confidence {result['retrieval_confidence']:.2f}; "
                f"{len(result['excluded'])} excluded."
            ),
            context={"query": query[:160], "scope": scope},
            output={
                "result_ids": [item["memory_id"] for item in result["results"]],
                "confidence": result["retrieval_confidence"],
                "latency_ms": result["latency_ms"],
                "excluded_count": len(result["excluded"]),
            },
            data=result,
            evidence=[item["memory_id"] for item in result["results"]],
        )
