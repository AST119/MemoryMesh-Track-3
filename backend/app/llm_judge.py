"""Optional advisory LLM judge.

The judge is deliberately outside the write path. It can add a second opinion
when an OpenAI-compatible endpoint is configured, but MemoryMesh policy still
owns the actual decision.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import llm_settings


def status() -> dict[str, Any]:
    settings = llm_settings()
    return {
        "enabled": settings.enabled,
        "provider": "openai-compatible" if settings.enabled else None,
        "model": settings.model if settings.enabled else None,
        "mode": "advisory",
        "note": (
            "The LLM judge is advisory; deterministic policy and human approval remain authoritative."
            if settings.enabled
            else "No LLM key configured. The deterministic rubric is the judge."
        ),
    }


def narrate(query: str, groups: dict[str, list[dict[str, Any]]], deterministic: str) -> dict[str, Any]:
    """Add an advisory narrative over classified facts, or return the deterministic answer."""
    settings = llm_settings()
    if not settings.enabled:
        return {"enabled": False, "mode": "deterministic", "text": deterministic}

    facts = {
        group: [
            {
                "id": item.get("id"),
                "attribute": item.get("attribute"),
                "value": item.get("value"),
                "state": item.get("status"),
                "confidence": item.get("confidence"),
                "source": (item.get("provenance") or {}).get("source"),
                "valid_from": item.get("valid_from"),
                "valid_until": item.get("valid_until"),
                "resolution_note": item.get("resolution_note"),
            }
            for item in items[:12]
        ]
        for group, items in groups.items()
        if items
    }
    prompt = {
        "role": "Explanation layer for a conflict-aware long-term memory system.",
        "task": (
            "Answer the question in 3-5 short sentences using ONLY the classified facts. "
            "State what is current, what is historical, and what needs review or was rejected. "
            "Do not invent values, dates, sources, or decisions. If a group is empty, do not mention it."
        ),
        "question": query,
        "classified_facts": facts,
    }
    body = {
        "model": settings.model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You explain a deterministic memory graph. Never claim access to facts that "
                    "are not in classified_facts. Do not change the status labels."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, separators=(",", ":"))},
        ],
    }
    request = urllib.request.Request(
        f"{settings.base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        text = str(payload["choices"][0]["message"]["content"]).strip()
        if not text:
            raise ValueError("empty narration")
        return {"enabled": True, "mode": "llm", "text": text[:1200]}
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError, TimeoutError) as exc:
        return {
            "enabled": True,
            "mode": "deterministic",
            "text": deterministic,
            "error": str(exc)[:240],
            "note": "Advisory narration unavailable; showing the deterministic explanation.",
        }


def assess(
    candidate: dict[str, Any],
    conflict_report: dict[str, Any],
    temporal_report: dict[str, Any],
    provenance: dict[str, Any],
    deterministic: dict[str, Any],
) -> dict[str, Any]:
    settings = llm_settings()
    if not settings.enabled:
        return {"enabled": False, "status": "disabled"}

    prompt = {
        "role": "Conflict resolution judge for a long-term AI memory system.",
        "task": "Assess whether the candidate should replace, coexist with, modify, or be rejected.",
        "candidate": {
            "content": candidate.get("content"),
            "entity": candidate.get("entity"),
            "attribute": candidate.get("attribute"),
            "value": candidate.get("value"),
            "scope": candidate.get("scope"),
            "valid_from": candidate.get("valid_from"),
            "valid_until": candidate.get("valid_until"),
            "confidence": candidate.get("confidence"),
        },
        "conflicting_memory_ids": [item["id"] for item in conflict_report.get("conflicts", [])],
        "temporal_summary": temporal_report.get("summary"),
        "provenance": provenance,
        "deterministic_rubric": deterministic.get("scores"),
        "allowed_actions": ["REPLACE", "MODIFY", "COEXIST", "REJECT", "REVIEW", "CREATE", "MERGE"],
        "output_schema": {
            "recommended_action": "one allowed action",
            "overall": "number 0..1",
            "explanation": "two sentences grounded in the supplied evidence",
        },
    }
    body = {
        "model": settings.model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Return only JSON matching the requested schema. You are an advisory judge. "
                    "Never claim access to facts not supplied."
                ),
            },
            {"role": "user", "content": json.dumps(prompt, separators=(",", ":"))},
        ],
    }
    request = urllib.request.Request(
        f"{settings.base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        action = str(parsed.get("recommended_action", "")).upper()
        if action not in set(prompt["allowed_actions"]):
            raise ValueError(f"unsupported action {action!r}")
        return {
            "enabled": True,
            "status": "ok",
            "recommended_action": action,
            "overall": float(parsed.get("overall", 0.0)),
            "explanation": str(parsed.get("explanation", ""))[:600],
        }
    except (urllib.error.URLError, KeyError, ValueError, json.JSONDecodeError, TimeoutError) as exc:
        return {
            "enabled": True,
            "status": "error",
            "error": str(exc)[:240],
            "note": "Deterministic rubric used instead.",
        }
