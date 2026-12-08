"""Temporal validity helpers.

Windows are half-open: [valid_from, valid_until). A missing valid_until is
open-ended. All comparisons are UTC.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .clock import now, parse_dt


def _memory_window(memory: dict[str, Any]) -> tuple[datetime, datetime | None]:
    start = parse_dt(memory.get("valid_from")) or now()
    end = parse_dt(memory.get("valid_until"))
    return start, end


def window_contains(memory: dict[str, Any], at: datetime | None = None) -> bool:
    point = at or now()
    start, end = _memory_window(memory)
    return start <= point and (end is None or point < end)


def windows_overlap(a: dict[str, Any], b: dict[str, Any]) -> bool:
    a_start, a_end = _memory_window(a)
    b_start, b_end = _memory_window(b)
    a_before_b = b_end is not None and a_start >= b_end
    b_before_a = a_end is not None and b_start >= a_end
    return not (a_before_b or b_before_a)


def classify_memory(memory: dict[str, Any], at: datetime | None = None) -> str:
    point = at or now()
    start, end = _memory_window(memory)
    if start > point:
        return "future"
    if end is not None and point >= end:
        return "historical"
    return "active"


def window_label(memory: dict[str, Any]) -> str:
    start, end = _memory_window(memory)
    start_text = start.strftime("%b %d, %Y")
    end_text = end.strftime("%b %d, %Y") if end else "present"
    return f"{start_text} → {end_text}"


def temporal_relation(
    candidate: dict[str, Any],
    existing: dict[str, Any],
    at: datetime | None = None,
) -> dict[str, Any]:
    """Describe how a candidate relates to one existing memory in time."""
    point = at or now()
    c_start, c_end = _memory_window(candidate)
    e_start, e_end = _memory_window(existing)

    if c_start > point:
        relation = "future"
        reason = "The candidate does not become valid until a future date."
    elif e_end is not None and c_start >= e_end:
        relation = "successor"
        reason = "The existing validity window closes before the candidate begins."
    elif candidate.get("transition") and c_start > e_start:
        relation = "assumed_successor"
        reason = (
            "The candidate is a change event that starts after the existing fact; "
            "it establishes the existing fact's effective end date."
        )
    elif windows_overlap(candidate, existing):
        relation = "simultaneous"
        reason = "The candidate and existing fact claim overlapping validity windows."
    else:
        relation = "disjoint"
        reason = "The validity windows do not overlap."

    return {
        "existing_id": existing["id"],
        "relation": relation,
        "reason": reason,
        "existing_window": {
            "valid_from": existing.get("valid_from"),
            "valid_until": existing.get("valid_until"),
        },
        "candidate_window": {
            "valid_from": candidate.get("valid_from"),
            "valid_until": candidate.get("valid_until"),
        },
        "inferred_end": (
            candidate.get("valid_from")
            if relation in {"successor", "assumed_successor"}
            else existing.get("valid_until")
        ),
        "existing_status_at_now": classify_memory(existing, point),
        "candidate_status_at_now": classify_memory(candidate, point),
    }


def build_temporal_report(
    candidate: dict[str, Any],
    conflicts: list[dict[str, Any]],
    at: datetime | None = None,
) -> dict[str, Any]:
    relations = [temporal_relation(candidate, existing, at) for existing in conflicts]
    if not conflicts:
        summary = "no_conflict"
    elif any(rel["relation"] in {"successor", "assumed_successor"} for rel in relations):
        summary = "temporal_successor"
    elif all(rel["relation"] == "disjoint" for rel in relations):
        summary = "disjoint"
    elif all(rel["relation"] == "future" for rel in relations):
        summary = "future"
    else:
        summary = "simultaneous"

    return {
        "summary": summary,
        "relations": relations,
        "candidate_status": classify_memory(candidate, at),
        "historical_ids": [
            rel["existing_id"]
            for rel in relations
            if rel["relation"] in {"successor", "assumed_successor"}
        ],
    }
