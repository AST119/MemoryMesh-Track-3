from __future__ import annotations

from datetime import datetime, timezone

from app.agents import Supervisor
from app.retrieval import retrieve
from app.seed import seed_demo


ANCHOR = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)


def python_upgrade_request():
    return {
        "content": "Atlas moved its production backend to Python 3.12 in the June 2026 release.",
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
            "retrieved_at": "2026-06-11T12:00:00Z",
            "source_trust": 0.96,
        },
        "observed_at": "2026-06-11T12:00:00Z",
        "valid_from": "2026-06-11T12:00:00Z",
        "confidence": 0.97,
        "tags": ["python", "runtime", "upgrade"],
    }


def test_supervisor_replaces_python_with_handoffs(repo):
    seed_demo(repo, anchor=ANCHOR, with_python_312=False)
    supervisor = Supervisor(repo)
    result = supervisor.ingest(python_upgrade_request(), mode="test")

    assert result["decision"] == "REPLACE"
    assert result["status"] == "complete"
    assert len(result["handoffs"]) == 7
    assert [step["worker"] for step in result["handoffs"]] == [
        "ingest", "contradiction", "temporal", "provenance", "judge", "supervisor", "retrieval"
    ]
    old = repo.get_memory("mem_py310_atlas")
    new = repo.get_memory(result["memory"]["id"])
    assert old["status"] == "historical"
    assert old["valid_until"] == "2026-06-11T12:00:00Z"
    assert new["status"] == "active"
    assert new["value"] == "3.12"

    run = repo.get_agent_run(result["run_id"])
    assert run["decision"] == "REPLACE"
    assert len(run["steps"]) == 7
    assert all(step["status"] == "complete" for step in run["steps"])

    current = retrieve(
        repo,
        "What Python version does the Atlas backend use?",
        context={"project": "atlas", "environment": "production"},
    )
    assert current["results"][0]["memory_id"] == new["id"]
    assert all(item["memory_id"] != "mem_py310_atlas" for item in current["results"])


def test_supervisor_merges_duplicate(repo):
    seed_demo(repo, anchor=ANCHOR)
    before = repo.count_memories()
    supervisor = Supervisor(repo)
    request = python_upgrade_request()
    request["provenance"]["source_trust"] = 0.95
    request["provenance"]["source"] = "Atlas deployment dashboard"
    request["valid_from"] = "2026-06-11T12:00:00Z"
    result = supervisor.ingest(request)
    assert result["decision"] == "MERGE"
    assert repo.count_memories() == before
    merged = repo.get_memory(result["memory"]["id"])
    assert merged["id"] == "mem_py312_atlas"
    assert merged["provenance"]["merged_sources"]


def test_supervisor_rejects_low_trust_claim(repo):
    seed_demo(repo, anchor=ANCHOR)
    supervisor = Supervisor(repo)
    result = supervisor.ingest(
        {
            "content": "An anonymous blog says Atlas runs Python 3.8.",
            "assertion": {
                "entity": "project.atlas.backend",
                "attribute": "python_version",
                "value": "3.8",
                "polarity": "affirm",
                "transition": False,
            },
            "scope": {"project": "atlas", "environment": "production", "domain": "engineering"},
            "provenance": {
                "source": "Anonymous blog",
                "source_type": "blog",
                "author": None,
                "collection_method": "web_scrape",
                "source_trust": 0.18,
            },
            "confidence": 0.42,
            "valid_from": "2026-12-01T12:00:00Z",
        }
    )
    assert result["decision"] == "REJECT"
    assert result["memory"]["status"] == "rejected"
    assert repo.get_memory("mem_py312_atlas")["status"] == "active"


def test_supervisor_reviews_equal_trust_conflict(repo):
    seed_demo(repo, anchor=ANCHOR)
    supervisor = Supervisor(repo)
    result = supervisor.ingest(
        {
            "content": "Atlas production logs should be retained for 60 days.",
            "assertion": {
                "entity": "project.atlas.logs",
                "attribute": "retention_days",
                "value": "60",
                "polarity": "affirm",
                "transition": False,
            },
            "scope": {
                "project": "atlas",
                "environment": "production",
                "domain": "compliance",
                "team": "security",
                "criticality": "high",
            },
            "provenance": {
                "source": "Compliance memo",
                "source_type": "policy",
                "author": "Compliance Team",
                "collection_method": "policy_document",
                "source_trust": 0.91,
            },
            "confidence": 0.90,
            "valid_from": "2026-12-01T12:00:00Z",
        }
    )
    assert result["decision"] == "REVIEW"
    assert result["status"] == "needs_review"
    assert result["conflict"]["status"] == "needs_review"
    assert result["memory"]["status"] == "needs_review"
    assert repo.get_memory("mem_retention_30")["status"] == "needs_review"
