from __future__ import annotations

from datetime import datetime, timezone

from app.seed import seed_demo


def test_seed_contains_python_replacement(repo):
    anchor = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
    seed_demo(repo, anchor=anchor, with_python_312=True)

    old = repo.get_memory("mem_py310_atlas")
    new = repo.get_memory("mem_py312_atlas")

    assert old["status"] == "historical"
    assert old["superseded_by"] == "mem_py312_atlas"
    assert old["valid_until"] == "2026-06-11T12:00:00Z"
    assert new["status"] == "active"
    assert new["value"] == "3.12"
    assert new["supersedes"] == ["mem_py310_atlas"]


def test_seed_contains_review_and_reject(repo):
    seed_demo(repo, anchor=datetime(2026, 12, 8, tzinfo=timezone.utc))
    review = [c for c in repo.list_conflicts() if c["decision"] == "REVIEW"]
    reject = [c for c in repo.list_conflicts() if c["decision"] == "REJECT"]
    assert len(review) == 1
    assert review[0]["status"] == "needs_review"
    assert len(reject) == 1
    assert repo.get_memory("mem_py38_blog")["status"] == "rejected"


def test_seed_graph_edges(repo):
    seed_demo(repo, anchor=datetime(2026, 12, 8, tzinfo=timezone.utc))
    edge_types = {edge["type"] for edge in repo.list_edges()}
    assert {"contradicts", "supersedes", "superseded_by", "temporal_next", "depends_on"} <= edge_types


def test_seed_before_state(repo):
    seed_demo(repo, anchor=datetime(2026, 12, 8, tzinfo=timezone.utc), with_python_312=False)
    old = repo.get_memory("mem_py310_atlas")
    assert old["status"] == "active"
    assert old["valid_until"] is None
    assert repo.get_memory("mem_py312_atlas") is None
