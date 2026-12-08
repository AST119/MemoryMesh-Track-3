"""Canonical demo requests and metadata finalization."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .repository import Repository


def python_upgrade_request(boundary: datetime) -> dict[str, Any]:
    stamp = boundary.strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "memory_id": "mem_py312_atlas",
        "content": "Atlas moved its production backend to Python 3.12 in the June release.",
        "assertion": {
            "entity": "project.atlas.backend",
            "attribute": "python_version",
            "value": "3.12",
            "polarity": "affirm",
            "transition": True,
        },
        "scope": {
            "project": "atlas",
            "environment": "production",
            "domain": "engineering",
            "team": "platform",
            "criticality": "normal",
        },
        "provenance": {
            "source": "Atlas 2026.06 release notes",
            "source_type": "release_note",
            "author": "Release Engineering",
            "collection_method": "release_note_parse",
            "source_uri": "internal://releases/atlas/2026.06",
            "retrieved_at": stamp,
            "source_trust": 0.96,
        },
        "observed_at": stamp,
        "valid_from": stamp,
        "confidence": 0.97,
        "tags": ["python", "runtime", "upgrade"],
    }


def finalize_python_meta(repo: Repository) -> None:
    repo.set_meta("with_python_312", True)
    # The pre-upgrade seed records the anonymous Python 3.8 claim against 3.10.
    # Once 3.12 exists, that claim also contradicts the current fact, so extend
    # the audit conflict rather than rewriting history.
    for conflict in repo.list_conflicts():
        if "mem_py38_blog" in conflict["memory_ids"] and "mem_py312_atlas" not in conflict["memory_ids"]:
            repo.update_conflict(
                conflict["id"],
                {
                    "memory_ids": [
                        "mem_py38_blog" if memory_id == "mem_py38_blog" else "mem_py312_atlas"
                        for memory_id in conflict["memory_ids"]
                    ]
                },
            )
    for edge_type in ("contradicts",):
        repo.add_edge(
            "mem_py38_blog",
            "mem_py312_atlas",
            edge_type,
            {"resolved": True, "rejected": True},
        )
    repo.set_meta(
        "temporal_expectations",
        {
            "mem_py310_atlas": "historical",
            "mem_py312_atlas": "active",
            "mem_pg15_atlas": "historical",
            "mem_pg16_atlas": "active",
        },
    )
    repo.set_meta(
        "known_conflict_pairs",
        [
            ["mem_py310_atlas", "mem_py312_atlas"],
            ["mem_pg15_atlas", "mem_pg16_atlas"],
            ["mem_retention_30", "mem_retention_90"],
            ["mem_py38_blog", "mem_py312_atlas"],
        ],
    )
    repo.set_meta("expected_conflict_count", 4)
