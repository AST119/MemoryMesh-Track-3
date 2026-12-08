"""Computed metrics for the backend and the live dashboard."""

from __future__ import annotations

import math
from collections import Counter
from datetime import datetime
from typing import Any

from .clock import iso, now, parse_dt
from .llm_judge import status as llm_status
from .repository import Repository
from .temporal import classify_memory


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1)
    return round(ordered[index], 2)


def _p50(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return round(ordered[middle], 2)
    return round((ordered[middle - 1] + ordered[middle]) / 2, 2)


def graph_consistency(repo: Repository) -> dict[str, Any]:
    memories = {memory["id"]: memory for memory in repo.list_memories()}
    edges = repo.list_edges()
    issues: list[str] = []

    for edge in edges:
        if edge["source"] not in memories:
            issues.append(f"dangling edge source {edge['source']}")
        if edge["target"] not in memories:
            issues.append(f"dangling edge target {edge['target']}")
        if edge["source"] == edge["target"]:
            issues.append(f"self edge {edge['source']} ({edge['type']})")

    # Supersession cycle detection.
    adjacency: dict[str, list[str]] = {}
    for edge in edges:
        if edge["type"] == "supersedes":
            adjacency.setdefault(edge["source"], []).append(edge["target"])
    visiting: set[str] = set()
    visited: set[str] = set()

    def has_cycle(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for neighbor in adjacency.get(node, []):
            if has_cycle(neighbor):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    for node in adjacency:
        if has_cycle(node):
            issues.append(f"supersession cycle at {node}")
            break

    # More than one active fact for the same entity/attribute/scope is invalid,
    # unless a human explicitly approved coexistence for exactly those facts.
    approved_coexistence = [
        set(conflict["memory_ids"])
        for conflict in repo.list_conflicts(status="resolved")
        if conflict.get("decision") == "COEXIST"
    ]
    active_groups: dict[tuple[str, str, str, str], list[str]] = {}
    for memory in memories.values():
        if memory["status"] != "active":
            continue
        scope = memory.get("scope", {})
        key = (
            memory["entity"],
            memory["attribute"],
            str(scope.get("project", "")),
            str(scope.get("environment", "")),
        )
        active_groups.setdefault(key, []).append(memory["id"])
    for key, ids in active_groups.items():
        if len(ids) > 1 and not any(set(ids) <= approved for approved in approved_coexistence):
            issues.append(f"multiple active facts for {'/'.join(key)}: {', '.join(ids)}")

    score = max(0, 100 - 12 * len(issues))
    return {"score": score, "issues": issues, "edges": len(edges), "nodes": len(memories)}


def temporal_precision(repo: Repository) -> dict[str, Any]:
    expectations = repo.get_meta("temporal_expectations", {})
    at = now()
    correct = 0
    checks = []
    for memory_id, expected in expectations.items():
        memory = repo.get_memory(memory_id)
        actual = classify_memory(memory, at) if memory else "missing"
        passed = actual == expected
        correct += int(passed)
        checks.append({"id": memory_id, "expected": expected, "actual": actual, "passed": passed})
    total = len(expectations)
    return {
        "score": round((correct / total) * 100, 1) if total else 0.0,
        "correct": correct,
        "total": total,
        "checks": checks,
    }


def contradiction_detection(repo: Repository) -> dict[str, Any]:
    pairs = repo.get_meta("known_conflict_pairs", [])
    conflicts = repo.list_conflicts()
    detected = []
    for pair in pairs:
        wanted = set(pair)
        match = next((item for item in conflicts if wanted.issubset(set(item["memory_ids"]))), None)
        detected.append(
            {
                "pair": pair,
                "detected": bool(match),
                "conflict_id": match["id"] if match else None,
                "decision": match["decision"] if match else None,
            }
        )
    hits = sum(1 for item in detected if item["detected"])
    return {
        "score": round((hits / len(pairs)) * 100, 1) if pairs else 0.0,
        "detected": hits,
        "expected": len(pairs),
        "pairs": detected,
    }


def provenance_audit(repo: Repository) -> dict[str, Any]:
    memories = repo.list_memories()
    rows = []
    complete = 0
    sources = Counter()
    for memory in memories:
        provenance = memory.get("provenance", {})
        missing = []
        for field in ("source", "author", "collection_method"):
            if not provenance.get(field):
                missing.append(field)
        if float(provenance.get("source_trust", 0) or 0) <= 0:
            missing.append("source_trust")
        is_complete = not missing
        complete += int(is_complete)
        sources[provenance.get("source", "unknown")] += 1
        rows.append(
            {
                "memory_id": memory["id"],
                "content": memory["content"],
                "source": provenance.get("source"),
                "author": provenance.get("author"),
                "collection_method": provenance.get("collection_method"),
                "source_trust": provenance.get("source_trust"),
                "confidence": memory["confidence"],
                "complete": is_complete,
                "missing": missing,
            }
        )
    coverage = round((complete / len(memories)) * 100, 1) if memories else 0.0
    return {
        "coverage": coverage,
        "complete": complete,
        "total": len(memories),
        "rows": rows,
        "sources": [{"source": key, "count": value} for key, value in sources.most_common()],
    }


def compute_metrics(repo: Repository) -> dict[str, Any]:
    memories = repo.list_memories()
    conflicts = repo.list_conflicts()
    status_counts = Counter(memory["status"] for memory in memories)
    decision_counts = Counter(conflict["decision"] for conflict in conflicts)
    logs = repo.list_retrieval_logs(limit=200)
    latencies = [float(log["latency_ms"]) for log in logs]
    confidences = [float(log["confidence"]) for log in logs]
    temporal = temporal_precision(repo)
    detection = contradiction_detection(repo)
    consistency = graph_consistency(repo)
    provenance = provenance_audit(repo)

    runs = repo.list_agent_runs(limit=50)
    steps = []
    for run in runs:
        detail = repo.get_agent_run(run["id"])
        steps.extend(detail["steps"] if detail else [])
    completed_steps = sum(1 for step in steps if step["status"] == "complete")
    handoff_success = round((completed_steps / len(steps)) * 100, 1) if steps else 100.0

    avg_confidence = round(sum(memory["confidence"] for memory in memories) / len(memories), 3) if memories else 0.0
    retrieval_confidence = round(sum(confidences) / len(confidences), 3) if confidences else 0.0
    active = status_counts.get("active", 0)
    archived = len(memories) - active

    metrics = {
        "generated_at": iso(now()),
        "total_memories": len(memories),
        "active_memories": active,
        "archived_memories": archived,
        "status_counts": dict(status_counts),
        "conflict_count": len(conflicts),
        "open_conflicts": sum(1 for conflict in conflicts if conflict["status"] != "resolved"),
        "conflict_detection_rate": detection["score"],
        "conflict_detection": detection,
        "temporal_precision": temporal["score"],
        "temporal_checks": temporal["checks"],
        "graph_consistency": consistency["score"],
        "graph_issues": consistency["issues"],
        "graph_nodes": consistency["nodes"],
        "graph_edges": consistency["edges"],
        "provenance_coverage": provenance["coverage"],
        "provenance_complete": provenance["complete"],
        "avg_memory_confidence": avg_confidence,
        "retrieval_latency_ms": _p95(latencies),
        "retrieval_latency": {
            "p50": _p50(latencies),
            "p95": _p95(latencies),
            "samples": len(latencies),
        },
        "retrieval_confidence": retrieval_confidence,
        "agent_handoff_success_rate": handoff_success,
        "agent_step_count": len(steps),
        "decision_distribution": dict(decision_counts),
        "llm_judge": llm_status(),
    }
    latest = repo.latest_eval()
    metrics["evaluation"] = (
        {
            "passed": latest.get("passed"),
            "pass_rate": latest.get("pass_rate"),
            "passed_checks": latest.get("passed_checks"),
            "total_checks": latest.get("total_checks"),
            "created_at": latest.get("created_at"),
        }
        if latest
        else None
    )
    return metrics
