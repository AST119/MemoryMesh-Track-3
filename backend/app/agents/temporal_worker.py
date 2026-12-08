"""Temporal worker: classify candidate/conflict validity relationships."""

from __future__ import annotations

from typing import Any

from ..temporal import build_temporal_report
from .base import Handoff, TimedWorker


class TemporalWorker(TimedWorker):
    name = "temporal"
    next_worker = "provenance"

    def run(self, candidate: dict[str, Any], conflicts: list[dict[str, Any]]) -> Handoff:
        context = {
            "candidate_window": {
                "valid_from": candidate.get("valid_from"),
                "valid_until": candidate.get("valid_until"),
            },
            "conflict_windows": [
                {
                    "id": item["id"],
                    "valid_from": item.get("valid_from"),
                    "valid_until": item.get("valid_until"),
                }
                for item in conflicts
            ],
        }
        return self.timed(context, lambda: self._run(candidate, conflicts))

    def _run(self, candidate: dict[str, Any], conflicts: list[dict[str, Any]]) -> Handoff:
        report = build_temporal_report(candidate, conflicts)
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=f"Temporal relation: {report['summary']}.",
            context={"candidate": candidate["id"]},
            output={
                "summary": report["summary"],
                "candidate_status": report["candidate_status"],
                "historical_ids": report["historical_ids"],
                "relations": report["relations"],
            },
            data=report,
            evidence=report["historical_ids"],
        )
