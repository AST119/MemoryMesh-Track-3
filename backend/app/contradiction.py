"""Contradiction detection.

This module finds candidate conflicts. It deliberately does not decide the
resolution; temporal and provenance reports provide the evidence the policy
needs.
"""

from __future__ import annotations

from typing import Any

from .repository import Repository
from .temporal import windows_overlap

CONTEXT_AXES = ("project", "environment", "domain", "team")


def scope_relationship(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    equality: dict[str, str] = {}
    disjoint_axes: list[str] = []
    for axis in CONTEXT_AXES:
        a_value = a.get(axis)
        b_value = b.get(axis)
        if a_value is None or b_value is None:
            equality[axis] = "unknown"
        elif str(a_value) == str(b_value):
            equality[axis] = "same"
        else:
            equality[axis] = "different"
            disjoint_axes.append(axis)
    return {
        "overlap": not disjoint_axes,
        "disjoint_axes": disjoint_axes,
        "equality": equality,
    }


def statements_conflict(a: dict[str, Any], b: dict[str, Any]) -> bool:
    same_subject = a.get("entity") == b.get("entity") and a.get("attribute") == b.get("attribute")
    if not same_subject:
        return False
    different_value = str(a.get("value", "")).strip().lower() != str(b.get("value", "")).strip().lower()
    different_polarity = a.get("polarity", "affirm") != b.get("polarity", "affirm")
    return different_value or different_polarity


def normalized_key(memory: dict[str, Any]) -> str:
    scope = memory.get("scope", {})
    return ":".join(
        [
            str(memory.get("entity", "")),
            str(memory.get("attribute", "")),
            str(scope.get("project", "")),
            str(scope.get("environment", "")),
        ]
    )


def find_conflicts(repo: Repository, candidate: dict[str, Any]) -> dict[str, Any]:
    neighbors = repo.find_by_assertion(candidate["entity"], candidate["attribute"])
    conflicts: list[dict[str, Any]] = []
    duplicates: list[dict[str, Any]] = []
    for existing in neighbors:
        if existing["id"] == candidate.get("id"):
            continue
        relation = scope_relationship(candidate.get("scope", {}), existing.get("scope", {}))
        if not relation["overlap"]:
            continue
        if not statements_conflict(candidate, existing):
            if windows_overlap(candidate, existing):
                duplicates.append(existing)
            continue
        if existing["status"] == "rejected":
            # Keep rejected evidence in the audit trail but do not let it
            # influence a new decision.
            continue
        conflicts.append(
            {
                **existing,
                "scope_relation": relation,
                "same_scope": relation["overlap"],
                "conflict_reason": "same entity and attribute, different claimed value",
            }
        )
    # If the candidate exactly restates an active fact, merge evidence rather
    # than re-litigating older historical rows with the same attribute.
    if any(item.get("status") == "active" for item in duplicates):
        conflicts = []

    return {
        "has_conflict": bool(conflicts),
        "conflicts": conflicts,
        "duplicates": duplicates,
        "context_key": normalized_key(candidate),
        "checked_entity": candidate["entity"],
        "checked_attribute": candidate["attribute"],
        "candidate_scope": candidate.get("scope", {}),
    }
