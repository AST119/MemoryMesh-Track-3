"""Seed the demo memory graph.

The seed is intentionally small, readable, and conflict-rich. Timestamps are
anchored at seed time so the Python 3.10/3.12 story remains true whenever the
project is run. Tests can pass a fixed anchor.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .clock import iso, now
from .repository import Repository


def _provenance(
    source: str,
    author: str | None,
    method: str,
    trust: float,
    source_type: str = "document",
    source_uri: str | None = None,
    retrieved_at: datetime | None = None,
) -> dict[str, Any]:
    return {
        "source": source,
        "source_type": source_type,
        "author": author,
        "collection_method": method,
        "source_uri": source_uri,
        "retrieved_at": iso(retrieved_at or now()),
        "source_trust": trust,
    }


def _memory(
    memory_id: str,
    content: str,
    entity: str,
    attribute: str,
    value: str,
    scope: dict[str, Any],
    valid_from: datetime,
    valid_until: datetime | None,
    status: str,
    confidence: float,
    provenance: dict[str, Any],
    tags: list[str],
    *,
    polarity: str = "affirm",
    criticality: str = "normal",
    supersedes: list[str] | None = None,
    superseded_by: str | None = None,
    resolution_note: str | None = None,
    observed_at: datetime | None = None,
) -> dict[str, Any]:
    return {
        "id": memory_id,
        "content": content,
        "entity": entity,
        "attribute": attribute,
        "value": value,
        "polarity": polarity,
        "scope": {**scope, "criticality": criticality},
        "observed_at": iso(observed_at or valid_from),
        "valid_from": iso(valid_from),
        "valid_until": iso(valid_until),
        "status": status,
        "confidence": confidence,
        "provenance": provenance,
        "tags": tags,
        "criticality": criticality,
        "supersedes": supersedes or [],
        "superseded_by": superseded_by,
        "resolution_note": resolution_note,
    }


def seed_demo(repo: Repository, anchor: datetime | None = None, with_python_312: bool = True) -> dict[str, Any]:
    anchor = anchor or now()
    anchor = anchor.replace(microsecond=0)
    repo.reset()

    boundary = anchor - timedelta(days=180)
    python_start = anchor - timedelta(days=900)
    staging_start = anchor - timedelta(days=360)
    pg_boundary = anchor - timedelta(days=90)
    pg_start = anchor - timedelta(days=720)
    policy_start = anchor - timedelta(days=365)
    mfa_start = anchor - timedelta(days=240)
    owner_start = anchor - timedelta(days=300)
    rejected_start = anchor - timedelta(days=10)

    prod = {"project": "atlas", "environment": "production", "domain": "engineering", "team": "platform"}
    staging = {"project": "atlas", "environment": "staging", "domain": "engineering", "team": "platform"}
    compliance = {"project": "atlas", "environment": "production", "domain": "compliance", "team": "security"}
    release = {"project": "atlas", "environment": "production", "domain": "engineering", "team": "sre"}

    if with_python_312:
        py310_valid_until = boundary
        py310_status = "historical"
    else:
        py310_valid_until = None
        py310_status = "active"

    py310 = _memory(
        "mem_py310_atlas",
        "Project Atlas backend runs Python 3.10 in production.",
        "project.atlas.backend",
        "python_version",
        "3.10",
        prod,
        python_start,
        py310_valid_until,
        py310_status,
        0.92,
        _provenance(
            "Atlas engineering handbook",
            "Platform Team",
            "manual_entry",
            0.90,
            source_uri="internal://handbook/atlas/runtime",
            retrieved_at=python_start,
        ),
        ["python", "runtime", "production"],
        superseded_by="mem_py312_atlas" if with_python_312 else None,
        resolution_note=(
            "Superseded by the June 2025 release note establishing Python 3.12 as current."
            if with_python_312
            else None
        ),
        observed_at=python_start,
    )
    repo.insert_memory(py310)

    python_upgrade = None
    if with_python_312:
        py312 = _memory(
            "mem_py312_atlas",
            "Project Atlas backend runs Python 3.12 in production.",
            "project.atlas.backend",
            "python_version",
            "3.12",
            prod,
            boundary,
            None,
            "active",
            0.97,
            _provenance(
                "Atlas 2025.06 release notes",
                "Release Engineering",
                "release_note_parse",
                0.96,
                source_type="release_note",
                source_uri="internal://releases/atlas/2025.06",
                retrieved_at=boundary,
            ),
            ["python", "runtime", "production", "upgrade"],
            supersedes=["mem_py310_atlas"],
            resolution_note="Established as the current production runtime in June 2025.",
            observed_at=boundary,
        )
        repo.insert_memory(py312)
        repo.add_edge("mem_py312_atlas", "mem_py310_atlas", "supersedes", {"confidence": 0.97})
        repo.add_edge("mem_py310_atlas", "mem_py312_atlas", "superseded_by", {"confidence": 0.97})
        repo.add_edge("mem_py310_atlas", "mem_py312_atlas", "contradicts", {"resolved": True})
        repo.add_edge("mem_py310_atlas", "mem_py312_atlas", "temporal_next", {"boundary": iso(boundary)})
        python_upgrade = repo.insert_conflict(
            ["mem_py310_atlas", "mem_py312_atlas"],
            decision="REPLACE",
            status="resolved",
            explanation=(
                "Python 3.12 is an authoritative, temporally later successor to Python 3.10. "
                "The old fact is historically valid; the new fact is currently valid."
            ),
            context_key="atlas:production:python_version",
            evidence={
                "temporal": "disjoint successor",
                "provenance": "release note trust 0.96 vs handbook trust 0.90",
                "judge": 0.97,
            },
            resolution="3.10 marked historical and superseded; 3.12 activated.",
        )

    staging_py = _memory(
        "mem_py310_staging",
        "Project Atlas staging environment runs Python 3.10.",
        "project.atlas.backend",
        "python_version",
        "3.10",
        staging,
        staging_start,
        None,
        "active",
        0.86,
        _provenance(
            "Atlas staging runbook",
            "Platform Team",
            "manual_entry",
            0.84,
            source_uri="internal://runbooks/atlas/staging",
            retrieved_at=staging_start,
        ),
        ["python", "runtime", "staging"],
        observed_at=staging_start,
    )
    repo.insert_memory(staging_py)
    if with_python_312:
        repo.add_edge("mem_py310_staging", "mem_py312_atlas", "same_entity", {"scope": "environment"})
    else:
        repo.add_edge("mem_py310_staging", "mem_py310_atlas", "same_entity", {"scope": "environment"})

    pg15 = _memory(
        "mem_pg15_atlas",
        "Project Atlas uses PostgreSQL 15 for its primary database.",
        "project.atlas.database",
        "postgres_major_version",
        "15",
        prod,
        pg_start,
        pg_boundary,
        "historical",
        0.90,
        _provenance(
            "Atlas platform architecture decision record 014",
            "Data Platform",
            "architecture_record",
            0.91,
            source_uri="internal://adr/014",
            retrieved_at=pg_start,
        ),
        ["postgres", "database", "production"],
        superseded_by="mem_pg16_atlas",
        resolution_note="Superseded by the PostgreSQL 16 migration.",
        observed_at=pg_start,
    )
    pg16 = _memory(
        "mem_pg16_atlas",
        "Project Atlas migrated to PostgreSQL 16 for its primary database.",
        "project.atlas.database",
        "postgres_major_version",
        "16",
        prod,
        pg_boundary,
        None,
        "active",
        0.95,
        _provenance(
            "Atlas 2026 database migration record",
            "Data Platform",
            "migration_record",
            0.94,
            source_type="change_record",
            source_uri="internal://migrations/atlas/pg16",
            retrieved_at=pg_boundary,
        ),
        ["postgres", "database", "production", "migration"],
        supersedes=["mem_pg15_atlas"],
        resolution_note="PostgreSQL 15 is historical; PostgreSQL 16 is current.",
        observed_at=pg_boundary,
    )
    repo.insert_memory(pg15)
    repo.insert_memory(pg16)
    repo.add_edge("mem_pg16_atlas", "mem_pg15_atlas", "supersedes", {"confidence": 0.95})
    repo.add_edge("mem_pg15_atlas", "mem_pg16_atlas", "superseded_by", {"confidence": 0.95})
    repo.add_edge("mem_pg15_atlas", "mem_pg16_atlas", "contradicts", {"resolved": True})
    repo.add_edge("mem_pg15_atlas", "mem_pg16_atlas", "temporal_next", {"boundary": iso(pg_boundary)})
    repo.add_edge("mem_py312_atlas" if with_python_312 else "mem_py310_atlas", "mem_pg16_atlas", "depends_on", {"reason": "runtime/database compatibility"})
    repo.insert_conflict(
        ["mem_pg15_atlas", "mem_pg16_atlas"],
        decision="REPLACE",
        status="resolved",
        explanation=(
            "The PostgreSQL 16 migration record is a later, higher-trust change record. "
            "PostgreSQL 15 remains historically valid."
        ),
        context_key="atlas:production:postgres_major_version",
        evidence={"temporal": "disjoint successor", "provenance": "migration record trust 0.94"},
        resolution="PostgreSQL 15 marked historical; PostgreSQL 16 activated.",
    )

    retention_30 = _memory(
        "mem_retention_30",
        "Atlas production logs are retained for 30 days.",
        "project.atlas.logs",
        "retention_days",
        "30",
        compliance,
        policy_start,
        None,
        "needs_review",
        0.91,
        _provenance(
            "Atlas security policy v3",
            "Security Office",
            "policy_document",
            0.91,
            source_type="policy",
            source_uri="internal://security/policy-v3",
            retrieved_at=policy_start,
        ),
        ["retention", "logs", "compliance", "policy"],
        criticality="high",
        observed_at=policy_start,
    )
    retention_90 = _memory(
        "mem_retention_90",
        "Atlas production logs are retained for 90 days.",
        "project.atlas.logs",
        "retention_days",
        "90",
        compliance,
        policy_start + timedelta(days=2),
        None,
        "needs_review",
        0.90,
        _provenance(
            "Atlas compliance guidance 2026",
            "Compliance Team",
            "policy_document",
            0.90,
            source_type="policy",
            source_uri="internal://compliance/guidance-2026",
            retrieved_at=policy_start + timedelta(days=2),
        ),
        ["retention", "logs", "compliance", "policy"],
        criticality="high",
        observed_at=policy_start + timedelta(days=2),
    )
    repo.insert_memory(retention_30)
    repo.insert_memory(retention_90)
    repo.add_edge("mem_retention_30", "mem_retention_90", "contradicts", {"resolved": False})
    repo.insert_conflict(
        ["mem_retention_30", "mem_retention_90"],
        decision="REVIEW",
        status="needs_review",
        explanation=(
            "Two credible compliance sources disagree on production log retention. "
            "Both are current, scopes overlap, and neither has a decisive trust advantage. "
            "This requires human approval."
        ),
        severity="high",
        context_key="atlas:production:retention_days",
        evidence={"temporal": "simultaneous", "provenance": "trust 0.91 vs 0.90", "criticality": "high"},
    )

    rejected = _memory(
        "mem_py38_blog",
        "An anonymous blog claims Project Atlas still runs Python 3.8.",
        "project.atlas.backend",
        "python_version",
        "3.8",
        prod,
        rejected_start,
        None,
        "rejected",
        0.42,
        _provenance(
            "Anonymous engineering blog",
            None,
            "web_scrape",
            0.18,
            source_type="blog",
            source_uri="https://example.invalid/anonymous-atlas-post",
            retrieved_at=rejected_start,
        ),
        ["python", "runtime", "unverified"],
        observed_at=rejected_start,
    )
    repo.insert_memory(rejected)
    repo.add_edge(
        "mem_py38_blog",
        "mem_py312_atlas" if with_python_312 else "mem_py310_atlas",
        "contradicts",
        {"resolved": True, "rejected": True},
    )
    repo.insert_conflict(
        ["mem_py38_blog", "mem_py312_atlas" if with_python_312 else "mem_py310_atlas"],
        decision="REJECT",
        status="resolved",
        explanation=(
            "The anonymous claim has confidence 0.42 and source trust 0.18, below the "
            "locked reject thresholds. It cannot displace the trusted production fact."
        ),
        context_key="atlas:production:python_version",
        evidence={"confidence": 0.42, "source_trust": 0.18},
        resolution="Anonymous claim retained as rejected evidence for audit.",
    )

    mfa = _memory(
        "mem_mfa_required",
        "Production access requires multi-factor authentication.",
        "project.atlas.access",
        "mfa_required",
        "true",
        prod,
        mfa_start,
        None,
        "active",
        0.98,
        _provenance(
            "Atlas security standard 2026",
            "Security Office",
            "security_control",
            0.98,
            source_type="policy",
            source_uri="internal://security/standard-2026",
            retrieved_at=mfa_start,
        ),
        ["security", "access", "production"],
        observed_at=mfa_start,
    )
    owner = _memory(
        "mem_backend_owner",
        "The Atlas platform team owns the backend service.",
        "project.atlas.backend",
        "owner_team",
        "platform",
        prod,
        owner_start,
        None,
        "active",
        0.88,
        _provenance(
            "Atlas service catalog",
            "Engineering Operations",
            "catalog_sync",
            0.87,
            source_type="catalog",
            source_uri="internal://catalog/atlas",
            retrieved_at=owner_start,
        ),
        ["ownership", "team", "backend"],
        observed_at=owner_start,
    )
    repo.insert_memory(mfa)
    repo.insert_memory(owner)
    repo.add_edge("mem_backend_owner", "mem_py312_atlas" if with_python_312 else "mem_py310_atlas", "same_entity", {"scope": "service"})
    repo.add_edge("mem_mfa_required", "mem_py312_atlas" if with_python_312 else "mem_py310_atlas", "depends_on", {"reason": "production access policy"})

    repo.set_meta("seed_anchor", iso(anchor))
    repo.set_meta("python_boundary", iso(boundary))
    repo.set_meta("with_python_312", with_python_312)
    expectations = {
        "mem_py310_atlas": "historical" if with_python_312 else "active",
        "mem_pg15_atlas": "historical",
        "mem_pg16_atlas": "active",
    }
    pairs = [
        ["mem_pg15_atlas", "mem_pg16_atlas"],
        ["mem_retention_30", "mem_retention_90"],
        ["mem_py38_blog", "mem_py312_atlas" if with_python_312 else "mem_py310_atlas"],
    ]
    if with_python_312:
        expectations["mem_py312_atlas"] = "active"
        pairs.insert(0, ["mem_py310_atlas", "mem_py312_atlas"])
    repo.set_meta("temporal_expectations", expectations)
    repo.set_meta("known_conflict_pairs", pairs)
    repo.set_meta("expected_conflict_count", len(pairs))

    return {
        "anchor": iso(anchor),
        "boundary": iso(boundary),
        "with_python_312": with_python_312,
        "python_conflict": python_upgrade,
        "memory_count": repo.count_memories(),
        "conflict_count": len(repo.list_conflicts()),
    }
