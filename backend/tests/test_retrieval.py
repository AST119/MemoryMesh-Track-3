from __future__ import annotations

from datetime import datetime, timezone

from app.retrieval import retrieve
from app.seed import seed_demo


ANCHOR = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)


def test_current_production_returns_python_312(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "What Python version should the Atlas backend use in production?",
        context={"project": "atlas", "environment": "production"},
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert "mem_py312_atlas" in ids
    assert "mem_py310_atlas" not in ids
    assert any(item["id"] == "mem_py310_atlas" and item["reason"] == "not_current" for item in result["excluded"])


def test_as_of_returns_historical_python(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "What Python version did the Atlas backend use?",
        context={"project": "atlas", "environment": "production"},
        as_of=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert ids == ["mem_py310_atlas"]
    assert result["context"]["project"] == "atlas"


def test_staging_retrieval_is_scoped(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "What Python version runs in staging?",
        context={"project": "atlas", "environment": "staging"},
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert "mem_py310_staging" in ids
    assert "mem_py312_atlas" not in ids


def test_rejected_is_excluded(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "Python 3.8 anonymous blog",
        context={"project": "atlas", "environment": "production"},
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert "mem_py38_blog" not in ids
    assert any(item["id"] == "mem_py38_blog" and item["reason"] == "rejected" for item in result["excluded"])


def test_open_conflict_is_excluded(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "How long are production logs retained?",
        context={"project": "atlas", "environment": "production"},
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert "mem_retention_30" not in ids
    assert "mem_retention_90" not in ids
    reasons = {item["id"]: item["reason"] for item in result["excluded"]}
    assert reasons["mem_retention_30"] == "needs_review"


def test_include_historical(repo):
    seed_demo(repo, anchor=ANCHOR)
    result = retrieve(
        repo,
        "Python version Atlas",
        context={"project": "atlas", "environment": "production"},
        include_historical=True,
    )
    ids = [item["memory_id"] for item in result["results"]]
    assert "mem_py310_atlas" in ids
    assert "mem_py312_atlas" in ids
