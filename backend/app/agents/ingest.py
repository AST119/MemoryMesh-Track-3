"""Ingest worker: turn a request into a validated structured candidate."""

from __future__ import annotations

import re
import uuid
from typing import Any

from ..clock import iso, now, parse_dt
from ..schemas import MemoryIn
from .base import Handoff, TimedWorker


VERSION_RE = re.compile(r"\b(\d+\.\d+(?:\.\d+)?)\b")
RETENTION_RE = re.compile(r"\b(\d+)\s*days?\b", re.IGNORECASE)
TRANSITION_WORDS = ("moved", "migrated", "upgraded", "replaced", "switched", "changed")


def _infer_assertion(content: str, scope: dict[str, Any]) -> dict[str, Any]:
    lowered = content.lower()
    entity = "project.atlas.backend" if "atlas" in lowered else "project.unknown"
    if "postgres" in lowered or "database" in lowered:
        entity = "project.atlas.database"
        attribute = "postgres_major_version"
        value = VERSION_RE.search(content).group(1) if VERSION_RE.search(content) else "unknown"
    elif "retention" in lowered or "retain" in lowered:
        entity = "project.atlas.logs"
        attribute = "retention_days"
        value = RETENTION_RE.search(content).group(1) if RETENTION_RE.search(content) else "unknown"
    elif "python" in lowered:
        attribute = "python_version"
        value = VERSION_RE.search(content).group(1) if VERSION_RE.search(content) else "unknown"
    elif "mfa" in lowered or "multi-factor" in lowered:
        entity = "project.atlas.access"
        attribute = "mfa_required"
        value = "true"
    else:
        attribute = "statement"
        value = content.strip()
    transitions = [word for word in TRANSITION_WORDS if word in lowered]
    return {
        "entity": entity,
        "attribute": attribute,
        "value": value,
        "polarity": "affirm",
        "transition": bool(transitions),
    }


def _to_plain(request: dict[str, Any]) -> dict[str, Any]:
    if isinstance(request, MemoryIn):
        return request.model_dump(mode="json")
    return dict(request)


class IngestWorker(TimedWorker):
    name = "ingest"
    next_worker = "contradiction"

    def run(self, request: dict[str, Any] | MemoryIn) -> Handoff:
        plain = _to_plain(request)
        return self.timed(
            {
                "content": str(plain.get("content", ""))[:240],
                "has_assertion": bool(plain.get("assertion")),
                "scope": plain.get("scope", {}),
            },
            lambda: self._run(plain),
        )

    def _run(self, plain: dict[str, Any]) -> Handoff:
        content = str(plain.get("content", "")).strip()
        scope = dict(plain.get("scope") or {})
        scope.setdefault("project", "atlas")
        scope.setdefault("environment", "production")
        scope.setdefault("domain", "engineering")
        criticality = scope.get("criticality", "normal")
        assertion_input = plain.get("assertion") or {}
        if isinstance(assertion_input, dict) and assertion_input:
            assertion = {
                "entity": str(assertion_input.get("entity", "")).strip(),
                "attribute": str(assertion_input.get("attribute", "")).strip(),
                "value": str(assertion_input.get("value", "")).strip(),
                "polarity": assertion_input.get("polarity", "affirm"),
                "transition": bool(assertion_input.get("transition", False)),
            }
        else:
            assertion = _infer_assertion(content, scope)

        observed = parse_dt(plain.get("observed_at")) or now()
        valid_from = parse_dt(plain.get("valid_from")) or observed
        valid_until = parse_dt(plain.get("valid_until"))
        provenance = dict(plain.get("provenance") or {})
        provenance["retrieved_at"] = iso(provenance.get("retrieved_at") or observed)
        confidence = float(plain.get("confidence", 0.8))

        errors = []
        if not content:
            errors.append("content is required")
        if not assertion.get("entity"):
            errors.append("assertion.entity is required")
        if not assertion.get("attribute"):
            errors.append("assertion.attribute is required")
        if not assertion.get("value"):
            errors.append("assertion.value is required")
        if not provenance.get("source"):
            errors.append("provenance.source is required")
        if valid_until and valid_until <= valid_from:
            errors.append("valid_until must be after valid_from")

        if errors:
            return Handoff(
                worker=self.name,
                to="supervisor",
                status="error",
                summary="Candidate validation failed.",
                context={"errors": errors},
                output={"errors": errors},
            )

        candidate = {
            "id": str(plain.get("memory_id") or plain.get("id") or f"mem_{uuid.uuid4().hex[:12]}"),
            "content": content,
            "entity": assertion["entity"],
            "attribute": assertion["attribute"],
            "value": assertion["value"],
            "polarity": assertion["polarity"],
            "transition": assertion["transition"],
            "assertion": assertion,
            "scope": scope,
            "observed_at": iso(observed),
            "valid_from": iso(valid_from),
            "valid_until": iso(valid_until),
            "status": "active",
            "confidence": confidence,
            "provenance": provenance,
            "tags": list(plain.get("tags") or []),
            "criticality": criticality,
            "supersedes": [],
            "superseded_by": None,
            "resolution_note": None,
        }
        return Handoff(
            worker=self.name,
            to=self.next_worker,
            status="complete",
            summary=f"Parsed {candidate['entity']}.{candidate['attribute']} = {candidate['value']}.",
            context={"content": content[:240], "scope": scope},
            output={
                "candidate": candidate,
                "normalized": f"{candidate['entity']}.{candidate['attribute']}={candidate['value']}",
            },
            data=candidate,
            evidence=[],
        )
