"""Grounded explanation for the custom memory test view.

The chat is read-only: it classifies the memories that match a question and
never mutates the graph. A deterministic explanation is always produced. When
an OpenAI-compatible key is configured, an advisory narrative is added over
the same facts; the model never supplies facts of its own.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from . import llm_judge
from .clock import iso, now, parse_dt
from .repository import Repository
from .retrieval import MIN_RELEVANCE, relevance_score, retrieve, scope_match
from .temporal import window_contains

GROUPS = ("active", "historical", "needs_review", "rejected", "future")


def _date(value: str | None) -> str:
    return value[:10] if value else "open"


def _effective_state(memory: dict[str, Any], at: datetime, as_of: datetime | None) -> str:
    status = memory.get("status", "active")
    if status in {"rejected", "needs_review", "disputed"}:
        return "needs_review" if status == "disputed" else status

    start = parse_dt(memory.get("valid_from")) or at
    end = parse_dt(memory.get("valid_until"))
    if start > at:
        return "future"
    if as_of is not None:
        return "active" if window_contains(memory, at) else "historical"
    if end is not None and at >= end:
        return "historical"
    if status in {"historical", "superseded"}:
        return "historical"
    return "active"


def _fact(memory: dict[str, Any], relevance: float, state: str) -> dict[str, Any]:
    return {
        "id": memory["id"],
        "content": memory["content"],
        "entity": memory["entity"],
        "attribute": memory["attribute"],
        "value": memory["value"],
        "status": state,
        "stored_status": memory.get("status"),
        "confidence": memory.get("confidence", 0.0),
        "valid_from": memory.get("valid_from"),
        "valid_until": memory.get("valid_until"),
        "scope": memory.get("scope", {}),
        "provenance": memory.get("provenance", {}),
        "resolution_note": memory.get("resolution_note"),
        "relevance": relevance,
    }


def _phrase(fact: dict[str, Any]) -> str:
    provenance = fact.get("provenance") or {}
    source = provenance.get("source") or "unknown source"
    confidence = float(fact.get("confidence") or 0)
    return (
        f"{fact['attribute']} = {fact['value']} "
        f"({confidence:.0%} confidence; {source}; "
        f"{_date(fact.get('valid_from'))} → {_date(fact.get('valid_until'))})"
    )


def _answer(groups: dict[str, list[dict[str, Any]]]) -> str:
    lines: list[str] = []
    if groups["active"]:
        lines.append("Current: " + "; ".join(_phrase(item) for item in groups["active"]))
    if groups["future"]:
        lines.append("Future-dated: " + "; ".join(_phrase(item) for item in groups["future"]))
    if groups["historical"]:
        lines.append(
            "Historical: "
            + "; ".join(_phrase(item) for item in groups["historical"])
            + " — kept for audit and not returned as the current answer."
        )
    if groups["needs_review"]:
        lines.append(
            "Needs human review: "
            + "; ".join(_phrase(item) for item in groups["needs_review"])
            + " — the system will not treat these as current until a person resolves the conflict."
        )
    if groups["rejected"]:
        lines.append(
            "Rejected: "
            + "; ".join(_phrase(item) for item in groups["rejected"])
            + " — kept as audit evidence and excluded from current retrieval."
        )
    if not lines:
        return (
            "No stored memory matches this request. Create a memory in the composer above, "
            "then ask again."
        )
    return "\n\n".join(lines)


def explain(
    repo: Repository,
    query: str,
    context: dict[str, Any] | None = None,
    as_of: datetime | None = None,
    include_historical: bool = True,
) -> dict[str, Any]:
    at = as_of or now()
    context = {key: value for key, value in (context or {}).items() if value}
    groups: dict[str, list[dict[str, Any]]] = {group: [] for group in GROUPS}
    excluded: list[dict[str, Any]] = []
    scored: list[tuple[float, dict[str, Any]]] = []

    for memory in repo.list_memories():
        if context and scope_match(memory, context) < 1.0:
            excluded.append({"id": memory["id"], "content": memory["content"], "reason": "scope_mismatch"})
            continue
        relevance = relevance_score(query, memory)
        scored.append((relevance, memory))

    # A chat question selects one subject (entity + attribute), then every fact
    # about that subject is classified. This keeps a Python question from
    # surfacing unrelated Postgres or retention facts that merely share the
    # words "Atlas" or "production".
    best = max(scored, key=lambda item: (item[0], item[1].get("confidence", 0)), default=(0.0, {}))
    if scored and best[0] >= MIN_RELEVANCE:
        subject_entity = best[1].get("entity")
        subject_attribute = best[1].get("attribute")
        for relevance, memory in scored:
            if memory.get("entity") != subject_entity or memory.get("attribute") != subject_attribute:
                excluded.append(
                    {
                        "id": memory["id"],
                        "content": memory["content"],
                        "reason": "different_subject",
                        "relevance": relevance,
                    }
                )
                continue
            state = _effective_state(memory, at, as_of)
            groups[state].append(_fact(memory, relevance, state))
    else:
        for relevance, memory in scored:
            excluded.append(
                {
                    "id": memory["id"],
                    "content": memory["content"],
                    "reason": "low_relevance",
                    "relevance": relevance,
                }
            )

    for items in groups.values():
        items.sort(
            key=lambda item: (item["confidence"], item["relevance"], item.get("valid_from") or ""),
            reverse=True,
        )

    answer = _answer(groups)
    retrieval = retrieve(
        repo,
        query,
        context=context,
        as_of=as_of,
        max_results=8,
        token_budget=1600,
        include_historical=include_historical,
    )
    narration = llm_judge.narrate(query, groups, answer)

    return {
        "query": query,
        "context": context,
        "as_of": iso(at),
        "answer": answer,
        "groups": groups,
        "excluded": excluded,
        "retrieval": {
            "result_count": retrieval["result_count"],
            "retrieval_confidence": retrieval["retrieval_confidence"],
            "latency_ms": retrieval["latency_ms"],
            "tokens": retrieval["tokens"],
        },
        "narration": narration,
    }
