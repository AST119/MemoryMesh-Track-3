from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import Repository


def _client(tmp_path: Path) -> TestClient:
    repo = Repository(tmp_path / "memorymesh-api.db")
    app = create_app(repo)
    return TestClient(app)


def test_health_and_dashboard_start_seeded(tmp_path):
    with _client(tmp_path) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "ok"
        assert health["seeded"] is True
        assert health["memory_count"] >= 7

        dashboard = client.get("/api/dashboard").json()
        metrics = dashboard["metrics"]
        assert metrics["conflict_count"] >= 4
        assert metrics["open_conflicts"] >= 1
        assert metrics["conflict_detection_rate"] == 100.0
        assert metrics["temporal_precision"] == 100.0
        assert metrics["graph_consistency"] == 100
        assert metrics["provenance_coverage"] >= 85.0
        assert any(node["id"] == "mem_py312_atlas" for node in dashboard["graph"]["nodes"])
        assert any(item["decision"] == "REVIEW" for item in dashboard["conflicts"])


def test_current_retrieval_and_history_retrieval(tmp_path):
    with _client(tmp_path) as client:
        current = client.get(
            "/api/retrieve",
            params={
                "q": "What Python version does the Atlas backend use in production?",
                "project": "atlas",
                "environment": "production",
            },
        ).json()
        ids = [item["memory_id"] for item in current["results"]]
        assert "mem_py312_atlas" in ids
        assert "mem_py310_atlas" not in ids
        assert current["retrieval_confidence"] > 0

        historical = client.get(
            "/api/retrieve",
            params={
                "q": "What Python version did the Atlas backend use?",
                "project": "atlas",
                "environment": "production",
                "as_of": "2025-01-01T12:00:00Z",
            },
        ).json()
        assert historical["results"][0]["memory_id"] == "mem_py310_atlas"


def test_memory_detail_and_graph(tmp_path):
    with _client(tmp_path) as client:
        detail = client.get("/api/memories/mem_py310_atlas").json()
        assert detail["memory"]["status"] == "historical"
        assert detail["memory"]["superseded_by"] == "mem_py312_atlas"
        assert detail["edges"]

        missing = client.get("/api/memories/nope")
        assert missing.status_code == 404

        graph = client.get("/api/graph").json()
        edge_types = {edge["type"] for edge in graph["edges"]}
        assert {"supersedes", "contradicts", "temporal_next"} <= edge_types


def test_ingest_conflict_via_api_replaces(tmp_path):
    with _client(tmp_path) as client:
        payload = {
            "content": "Atlas upgraded its staging backend to Python 3.12.",
            "assertion": {
                "entity": "project.atlas.backend",
                "attribute": "python_version",
                "value": "3.12",
                "polarity": "affirm",
                "transition": True,
            },
            "scope": {"project": "atlas", "environment": "staging", "domain": "engineering"},
            "provenance": {
                "source": "Atlas staging release note",
                "source_type": "release_note",
                "author": "Release Engineering",
                "collection_method": "release_note_parse",
                "source_trust": 0.97,
            },
            "confidence": 0.96,
            "valid_from": "2026-06-11T12:00:00Z",
        }
        response = client.post("/api/memories", json=payload)
        assert response.status_code == 200
        body = response.json()
        assert body["decision"] == "REPLACE"
        assert body["status"] == "complete"
        assert len(body["handoffs"]) == 7
        assert body["memory"]["status"] == "active"

        detail = client.get(f"/api/memories/{body['memory']['id']}").json()
        assert detail["memory"]["status"] == "active"

        runs = client.get("/api/agents/runs").json()
        assert runs["count"] >= 1
        run = client.get(f"/api/agents/runs/{body['run_id']}").json()
        assert [step["worker"] for step in run["steps"]][0] == "ingest"
        assert run["steps"][-1]["worker"] == "retrieval"


def test_human_review_resolution(tmp_path):
    with _client(tmp_path) as client:
        conflicts = client.get("/api/conflicts", params={"status": "needs_review"}).json()
        assert conflicts["count"] >= 1
        target = conflicts["items"][0]
        assert len(target["memories"]) == 2

        resolved = client.post(
            f"/api/conflicts/{target['id']}/resolve",
            json={
                "decision": "COEXIST",
                "note": "Legal confirmed both retention policies apply to different log classes.",
            },
        )
        assert resolved.status_code == 200
        body = resolved.json()
        assert body["conflict"]["status"] == "resolved"
        assert body["conflict"]["decision"] == "COEXIST"
        assert body["metrics"]["open_conflicts"] == 0
        assert body["metrics"]["graph_consistency"] == 100
        assert body["metrics"]["graph_issues"] == []

        repeat = client.post(
            f"/api/conflicts/{target['id']}/resolve",
            json={"decision": "COEXIST"},
        )
        assert repeat.status_code == 409


def test_demo_replay_and_evaluation(tmp_path):
    with _client(tmp_path) as client:
        replay = client.post("/api/demo/replay")
        assert replay.status_code == 200
        body = replay.json()
        assert body["result"]["decision"] == "REPLACE"
        assert body["evaluation"]["passed"] is True
        assert body["evaluation"]["pass_rate"] == 100.0
        assert body["after"]["metrics"]["temporal_precision"] == 100.0

        latest = client.get("/api/eval/latest").json()
        assert latest["suite"] == "memorymesh-deterministic"
        assert latest["total_checks"] >= 10

        rerun = client.post("/api/eval/run").json()
        assert rerun["passed"] is True
