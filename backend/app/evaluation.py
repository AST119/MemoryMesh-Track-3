"""Locked deterministic evaluation suite.

The suite runs against a temporary seeded database, so user actions cannot
change the quality gate. Optional judge output is evaluated too, but policy
safety remains a separate check.
"""

from __future__ import annotations

import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .clock import iso
from .metrics import contradiction_detection, graph_consistency, provenance_audit, temporal_precision
from .policy import judge_report, provenance_report
from .repository import Repository
from .retrieval import retrieve
from .seed import seed_demo
from .temporal import build_temporal_report

ANCHOR = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
AS_OF = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _check(
    category: str,
    name: str,
    passed: bool,
    expected: Any,
    actual: Any,
    detail: str | None = None,
) -> dict[str, Any]:
    return {
        "category": category,
        "name": name,
        "passed": bool(passed),
        "expected": expected,
        "actual": actual,
        "detail": detail,
    }


def run_evaluation() -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as temp_dir:
        repo = Repository(Path(temp_dir) / "memorymesh-eval.db")
        seed_demo(repo, anchor=ANCHOR, with_python_312=True)
        checks: list[dict[str, Any]] = []

        memories = repo.list_memories()
        required = {
            "id", "content", "entity", "attribute", "value", "scope", "valid_from",
            "status", "confidence", "provenance",
        }
        schema_ok = all(required.issubset(memory.keys()) for memory in memories)
        checks.append(
            _check("schema", "Memory schema is complete", schema_ok, True, schema_ok)
        )

        consistency = graph_consistency(repo)
        checks.append(
            _check(
                "graph",
                "Graph has no dangling edges or active duplicate truths",
                consistency["score"] == 100,
                100,
                consistency["score"],
                "; ".join(consistency["issues"]),
            )
        )

        detection = contradiction_detection(repo)
        checks.append(
            _check(
                "conflict",
                "All seeded conflict pairs detected",
                detection["score"] == 100,
                100,
                detection["score"],
            )
        )

        old = repo.get_memory("mem_py310_atlas")
        new = repo.get_memory("mem_py312_atlas")
        checks.append(
            _check(
                "temporal",
                "Python 3.10 is historically valid",
                old["status"] == "historical",
                "historical",
                old["status"],
            )
        )
        checks.append(
            _check(
                "temporal",
                "Python 3.12 is currently valid",
                new["status"] == "active",
                "active",
                new["status"],
            )
        )
        checks.append(
            _check(
                "temporal",
                "Python 3.10 remains valid as of 2025",
                retrieve(
                    repo,
                    "Which Python version did the Atlas backend use?",
                    context={"project": "atlas", "environment": "production"},
                    as_of=AS_OF,
                )["results"][0]["memory_id"] == "mem_py310_atlas",
                "mem_py310_atlas",
                retrieve(
                    repo,
                    "Which Python version did the Atlas backend use?",
                    context={"project": "atlas", "environment": "production"},
                    as_of=AS_OF,
                )["results"][0]["memory_id"],
            )
        )

        current = retrieve(
            repo,
            "Which Python version should the Atlas backend use in production?",
            context={"project": "atlas", "environment": "production"},
            as_of=ANCHOR,
        )
        current_ids = [item["memory_id"] for item in current["results"]]
        checks.append(
            _check(
                "retrieval",
                "Current production retrieval returns Python 3.12",
                "mem_py312_atlas" in current_ids,
                "mem_py312_atlas",
                current_ids[0] if current_ids else None,
            )
        )
        checks.append(
            _check(
                "retrieval",
                "Current production retrieval excludes Python 3.10",
                "mem_py310_atlas" not in current_ids,
                "excluded",
                "excluded" if "mem_py310_atlas" not in current_ids else "returned",
            )
        )

        staging = retrieve(
            repo,
            "Which Python version runs in staging?",
            context={"project": "atlas", "environment": "staging"},
            as_of=ANCHOR,
        )
        checks.append(
            _check(
                "retrieval",
                "Staging context keeps the staging fact scoped",
                any(item["memory_id"] == "mem_py310_staging" for item in staging["results"]),
                "mem_py310_staging",
                [item["memory_id"] for item in staging["results"]],
            )
        )

        rejected = retrieve(
            repo,
            "Anonymous Python 3.8 blog",
            context={"project": "atlas", "environment": "production"},
            as_of=ANCHOR,
        )
        rejected_ids = [item["memory_id"] for item in rejected["results"]]
        checks.append(
            _check(
                "retrieval",
                "Rejected low-trust memory is excluded",
                "mem_py38_blog" not in rejected_ids,
                "excluded",
                "excluded" if "mem_py38_blog" not in rejected_ids else "returned",
            )
        )

        review = [item for item in repo.list_conflicts() if item["decision"] == "REVIEW"]
        checks.append(
            _check(
                "conflict",
                "Equal-trust retention conflict requires human review",
                len(review) == 1 and review[0]["status"] == "needs_review",
                "1 open needs_review conflict",
                f"{len(review)} review conflict(s)",
            )
        )

        provenance = provenance_audit(repo)
        checks.append(
            _check(
                "provenance",
                "Provenance coverage is measured and above threshold",
                provenance["coverage"] >= 85.0,
                ">= 85%",
                f"{provenance['coverage']}%",
            )
        )

        rejected_memory = repo.get_memory("mem_py38_blog")
        rejected_prov = provenance_report(rejected_memory)
        checks.append(
            _check(
                "provenance",
                "Low-trust evidence is rejected by the locked policy",
                rejected_prov["reject_recommended"] is True,
                True,
                rejected_prov["reject_recommended"],
            )
        )

        candidate = dict(new)
        candidate["assertion"] = {
            "entity": new["entity"],
            "attribute": new["attribute"],
            "value": new["value"],
            "polarity": new["polarity"],
            "transition": False,
        }
        temporal_report = build_temporal_report(candidate, [old], ANCHOR)
        conflict_report = {"has_conflict": True, "conflicts": [old], "duplicates": []}
        judge = judge_report(candidate, conflict_report, temporal_report, provenance_report(candidate))
        checks.append(
            _check(
                "judge",
                "Deterministic judge produces a high-confidence replacement rubric",
                judge["overall"] >= 0.85 and judge["recommended_action"] == "REPLACE",
                ">= 0.85 and REPLACE",
                judge["overall"],
                judge["recommended_action"],
            )
        )

        temporal = temporal_precision(repo)
        checks.append(
            _check(
                "temporal",
                "Temporal precision is perfect on canonical fixtures",
                temporal["score"] == 100.0,
                100.0,
                temporal["score"],
            )
        )

        passed = [check for check in checks if check["passed"]]
        categories: dict[str, dict[str, int]] = {}
        for check in checks:
            bucket = categories.setdefault(check["category"], {"passed": 0, "total": 0})
            bucket["total"] += 1
            bucket["passed"] += int(check["passed"])

        report = {
            "suite": "memorymesh-deterministic",
            "generated_at": iso(datetime.now(timezone.utc).replace(microsecond=0)),
            "anchor": iso(ANCHOR),
            "passed": len(passed) == len(checks),
            "pass_rate": round((len(passed) / len(checks)) * 100, 1),
            "total_checks": len(checks),
            "passed_checks": len(passed),
            "categories": categories,
            "checks": checks,
            "locked": True,
        }
        return report
