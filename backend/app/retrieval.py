"""Context-aware retrieval with temporal, status, and contradiction guards."""

from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any

from .clock import iso, now
from .repository import Repository
from .temporal import window_contains

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "of", "to", "in",
    "for", "on", "at", "with", "and", "or", "what", "which", "who", "does", "do",
    "did", "should", "would", "could", "can", "i", "we", "you", "our", "it", "its",
    "currently", "current", "use", "using", "used", "about", "tell", "me",
}

SCOPE_FIELDS = ("project", "environment", "domain", "team")
MIN_RELEVANCE = 0.30


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    return [
        token
        for token in re.findall(r"[a-z0-9][a-z0-9._-]*", text.lower())
        if token not in STOPWORDS and len(token) > 1
    ]


def approximate_tokens(text: str) -> int:
    return max(1, int(len(text.split()) * 1.3))


def scope_match(memory: dict[str, Any], filters: dict[str, Any]) -> float:
    active = {key: value for key, value in filters.items() if value}
    if not active:
        return 1.0
    scope = memory.get("scope", {})
    matches = sum(1 for key, value in active.items() if str(scope.get(key, "")) == str(value))
    return matches / len(active)


def relevance_score(query: str, memory: dict[str, Any]) -> float:
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return 0.5
    content_tokens = set(tokenize(memory.get("content", "")))
    content_tokens.update(tokenize(memory.get("entity", "")))
    content_tokens.update(tokenize(memory.get("attribute", "")))
    content_tokens.update(tokenize(memory.get("value", "")))
    for tag in memory.get("tags", []):
        content_tokens.update(tokenize(tag))
    overlap = query_tokens & content_tokens
    base = len(overlap) / max(1, len(query_tokens))
    phrase = query.lower().strip()
    if phrase and phrase in memory.get("content", "").lower():
        base = min(1.0, base + 0.2)
    return round(base, 3)


def _status_reason(memory: dict[str, Any], as_of: datetime | None, include_historical: bool) -> str | None:
    status = memory.get("status")
    if status in {"rejected", "needs_review", "disputed"}:
        return status
    if as_of is not None:
        if not window_contains(memory, as_of):
            return "not_valid_at_as_of"
        return None
    if status == "future":
        return "future"
    if status in {"historical", "superseded"} and include_historical:
        return None
    if not window_contains(memory):
        return "not_current"
    if status in {"historical", "superseded"} and not include_historical:
        return status
    if status not in {"active", "historical", "superseded"}:
        return status
    return None


def retrieve(
    repo: Repository,
    query: str,
    context: dict[str, Any] | None = None,
    as_of: datetime | None = None,
    max_results: int = 6,
    token_budget: int = 500,
    include_historical: bool = False,
) -> dict[str, Any]:
    started = time.perf_counter()
    context = {key: value for key, value in (context or {}).items() if value}
    at = as_of or now()
    memories = repo.list_memories()
    candidates: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []

    for memory in memories:
        reason = _status_reason(memory, as_of, include_historical)
        if reason:
            excluded.append({"id": memory["id"], "content": memory["content"], "reason": reason})
            continue

        scoped = scope_match(memory, context)
        if scoped < 1.0:
            excluded.append(
                {
                    "id": memory["id"],
                    "content": memory["content"],
                    "reason": "scope_mismatch",
                    "detail": {key: memory.get("scope", {}).get(key) for key in context},
                }
            )
            continue

        open_conflict = repo.find_open_conflict_for(memory["id"])
        if open_conflict:
            excluded.append(
                {
                    "id": memory["id"],
                    "content": memory["content"],
                    "reason": "open_conflict",
                    "conflict_id": open_conflict["id"],
                }
            )
            continue

        relevance = relevance_score(query, memory)
        if relevance < MIN_RELEVANCE:
            excluded.append(
                {
                    "id": memory["id"],
                    "content": memory["content"],
                    "reason": "low_relevance",
                    "relevance": relevance,
                }
            )
            continue
        trust = float(memory.get("provenance", {}).get("source_trust", 0))
        confidence = float(memory.get("confidence", 0))
        score = 0.55 * relevance + 0.25 * confidence + 0.12 * trust + 0.08 * scoped
        candidates.append(
            {
                "memory": memory,
                "score": round(score, 4),
                "relevance": relevance,
                "scope_match": round(scoped, 2),
                "confidence": confidence,
                "source_trust": trust,
            }
        )

    candidates.sort(key=lambda item: (item["score"], item["memory"].get("valid_from", "")), reverse=True)

    results: list[dict[str, Any]] = []
    tokens_used = 0
    for item in candidates:
        if len(results) >= max_results:
            excluded.append({"id": item["memory"]["id"], "content": item["memory"]["content"], "reason": "max_results"})
            continue
        estimated = approximate_tokens(item["memory"]["content"])
        if tokens_used + estimated > token_budget:
            excluded.append({"id": item["memory"]["id"], "content": item["memory"]["content"], "reason": "token_budget"})
            continue
        tokens_used += estimated
        memory = item["memory"]
        results.append(
            {
                "memory_id": memory["id"],
                "content": memory["content"],
                "status": memory["status"],
                "value": memory["value"],
                "confidence": item["confidence"],
                "score": item["score"],
                "relevance": item["relevance"],
                "scope_match": item["scope_match"],
                "valid_from": memory["valid_from"],
                "valid_until": memory["valid_until"],
                "provenance": memory.get("provenance", {}),
                "why": {
                    "relevance": item["relevance"],
                    "confidence": item["confidence"],
                    "source_trust": item["source_trust"],
                    "scope_match": item["scope_match"],
                },
            }
        )

    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    retrieval_confidence = (
        round(sum(item["score"] for item in results) / len(results), 3) if results else 0.0
    )
    payload = {
        "query": query,
        "context": context,
        "as_of": iso(at),
        "include_historical": include_historical,
        "results": results,
        "excluded": excluded,
        "retrieval_confidence": retrieval_confidence,
        "latency_ms": latency_ms,
        "tokens": tokens_used,
        "candidate_count": len(candidates),
        "result_count": len(results),
    }
    repo.log_retrieval(
        query=query,
        context={**context, "as_of": iso(at), "include_historical": include_historical},
        result_ids=[item["memory_id"] for item in results],
        excluded=excluded,
        confidence=retrieval_confidence,
        latency_ms=latency_ms,
        tokens=tokens_used,
    )
    return payload
