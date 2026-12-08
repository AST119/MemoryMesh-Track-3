"""Provenance worker: score source quality and completeness."""

from __future__ import annotations

from typing import Any

from ..policy import provenance_report
from .base import Handoff, TimedWorker


class ProvenanceWorker(TimedWorker):
    name = "provenance"
    next_worker = "judge"

    def run(self, candidate: dict[str, Any]) -> Handoff:
        provenance = candidate.get("provenance", {})
        context = {
            "source": provenance.get("source"),
            "source_type": provenance.get("source_type"),
            "author": provenance.get("author"),
            "collection_method": provenance.get("collection_method"),
            "source_trust": provenance.get("source_trust"),
            "confidence": candidate.get("confidence"),
        }
        return self.timed(context, lambda: self._run(candidate))

    def _run(self, candidate: dict[str, Any]) -> Handoff:
        report = provenance_report(candidate)
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=(
                f"Provenance coverage {report['coverage']:.0%}; "
                f"source trust {report['trust_score']:.2f}; "
                f"{'reject recommended' if report['reject_recommended'] else 'eligible for resolution'}."
            ),
            context={"source": candidate.get("provenance", {}).get("source")},
            output=report,
            data=report,
        )
