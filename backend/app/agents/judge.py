"""Resolution judge worker: deterministic rubric plus optional LLM advisory."""

from __future__ import annotations

from typing import Any

from .. import llm_judge
from ..policy import judge_report
from .base import Handoff, TimedWorker


class JudgeWorker(TimedWorker):
    name = "judge"
    next_worker = "supervisor"

    def run(
        self,
        candidate: dict[str, Any],
        conflict_report: dict[str, Any],
        temporal_report: dict[str, Any],
        provenance_report: dict[str, Any],
    ) -> Handoff:
        context = {
            "candidate": candidate["id"],
            "conflict_ids": [item["id"] for item in conflict_report.get("conflicts", [])],
            "temporal": temporal_report.get("summary"),
            "provenance": {
                "trust": provenance_report.get("trust_score"),
                "coverage": provenance_report.get("coverage"),
                "reject": provenance_report.get("reject_recommended"),
            },
        }
        return self.timed(context, lambda: self._run(candidate, conflict_report, temporal_report, provenance_report))

    def _run(
        self,
        candidate: dict[str, Any],
        conflict_report: dict[str, Any],
        temporal_report: dict[str, Any],
        provenance_report: dict[str, Any],
    ) -> Handoff:
        report = judge_report(candidate, conflict_report, temporal_report, provenance_report)
        context = {
            "candidate": candidate["id"],
            "conflict_ids": [item["id"] for item in conflict_report.get("conflicts", [])],
            "temporal": temporal_report.get("summary"),
            "rubric": report["scores"],
        }
        advisory = llm_judge.assess(
            candidate,
            conflict_report,
            temporal_report,
            provenance_report,
            report,
        )
        report["llm_advisory"] = advisory
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=(
                f"Rubric {report['overall']:.2f}; recommends {report['recommended_action']}"
                + ("; optional LLM judge used." if advisory.get("enabled") else ".")
            ),
            context=context,
            output=report,
            data=report,
        )
