"""Contradiction worker: find same-scope conflicting facts."""

from __future__ import annotations

from typing import Any

from ..contradiction import find_conflicts
from ..repository import Repository
from .base import Handoff, TimedWorker


class ContradictionWorker(TimedWorker):
    name = "contradiction"
    next_worker = "temporal"

    def __init__(self, repo: Repository):
        self.repo = repo

    def run(self, candidate: dict[str, Any]) -> Handoff:
        context = {
            "candidate": {
                "id": candidate["id"],
                "entity": candidate["entity"],
                "attribute": candidate["attribute"],
                "value": candidate["value"],
                "scope": candidate.get("scope", {}),
            }
        }
        return self.timed(context, lambda: self._run(candidate))

    def _run(self, candidate: dict[str, Any]) -> Handoff:
        report = find_conflicts(self.repo, candidate)
        conflicts = report["conflicts"]
        summary = (
            f"Found {len(conflicts)} same-scope conflicting memory item(s)."
            if conflicts
            else "No same-scope conflicting memory found."
        )
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=summary,
            context={"candidate": candidate["id"]},
            output={
                "has_conflict": report["has_conflict"],
                "conflicting_ids": [item["id"] for item in conflicts],
                "duplicate_ids": [item["id"] for item in report["duplicates"]],
                "context_key": report["context_key"],
            },
            data=report,
            evidence=[item["id"] for item in conflicts],
        )
