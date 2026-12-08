from __future__ import annotations

from conftest import sample_memory


def test_insert_and_fetch_memory(repo):
    repo.insert_memory(sample_memory("mem_1"))
    memory = repo.get_memory("mem_1")
    assert memory is not None
    assert memory["content"] == "Project Atlas backend runs Python 3.10 in production."
    assert memory["scope"]["environment"] == "production"
    assert memory["tags"] == ["python"]


def test_update_and_filter(repo):
    repo.insert_memory(sample_memory("mem_1"))
    repo.update_memory("mem_1", {"status": "historical", "valid_until": "2025-06-01T00:00:00Z"})
    assert repo.get_memory("mem_1")["status"] == "historical"
    assert repo.list_memories(status="historical")[0]["id"] == "mem_1"
    assert repo.list_memories(environment="staging") == []


def test_edges_are_unique_and_typed(repo):
    repo.insert_memory(sample_memory("mem_1"))
    repo.insert_memory(sample_memory("mem_2", value="3.12"))
    repo.add_edge("mem_2", "mem_1", "supersedes")
    repo.add_edge("mem_2", "mem_1", "supersedes")
    edges = repo.list_edges()
    assert len(edges) == 1
    assert edges[0]["type"] == "supersedes"


def test_conflict_lifecycle(repo):
    repo.insert_memory(sample_memory("mem_1"))
    repo.insert_memory(sample_memory("mem_2", value="3.12"))
    conflict = repo.insert_conflict(
        ["mem_1", "mem_2"],
        decision="REPLACE",
        status="resolved",
        explanation="temporal successor",
    )
    assert repo.get_conflict(conflict["id"])["memory_ids"] == ["mem_1", "mem_2"]
    assert repo.find_open_conflict_for("mem_1") is None


def test_agent_run_and_steps(repo):
    run_id = repo.create_agent_run("api", {"content": "test"})
    repo.add_agent_step(run_id, 1, "ingest", "complete", {"x": 1}, {"ok": True}, ["mem_1"], 10, 3)
    repo.finish_agent_run(run_id, "REPLACE", "complete", "done", repo.list_agent_runs()[0]["started_at"])
    run = repo.get_agent_run(run_id)
    assert run["decision"] == "REPLACE"
    assert len(run["steps"]) == 1
    assert run["steps"][0]["worker"] == "ingest"


def test_meta_and_reset(repo):
    repo.set_meta("seed_anchor", "2026-12-08T00:00:00Z")
    assert repo.get_meta("seed_anchor") == "2026-12-08T00:00:00Z"
    repo.insert_memory(sample_memory("mem_1"))
    repo.reset()
    assert repo.count_memories() == 0
    assert repo.get_meta("seed_anchor") is None
