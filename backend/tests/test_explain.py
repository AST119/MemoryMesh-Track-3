from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.repository import Repository


def _client(tmp_path: Path) -> TestClient:
    repo = Repository(tmp_path / "memorymesh-explain.db")
    app = create_app(repo)
    return TestClient(app)


def test_explain_separates_current_and_historical(tmp_path):
    with _client(tmp_path) as client:
        response = client.post(
            "/api/explain",
            json={
                "query": "What Python version should the Atlas backend use in production?",
                "project": "atlas",
                "environment": "production",
            },
        )
        assert response.status_code == 200
        body = response.json()
        active_ids = {item["id"] for item in body["groups"]["active"]}
        historical_ids = {item["id"] for item in body["groups"]["historical"]}
        assert "mem_py312_atlas" in active_ids
        assert "mem_py310_atlas" in historical_ids
        assert "3.12" in body["answer"]
        assert body["narration"]["mode"] == "deterministic"
        assert body["narration"]["text"]


def test_explain_as_of_moves_the_current_fact(tmp_path):
    with _client(tmp_path) as client:
        body = client.post(
            "/api/explain",
            json={
                "query": "What Python version did the Atlas backend use?",
                "project": "atlas",
                "environment": "production",
                "as_of": "2025-01-01T12:00:00Z",
            },
        ).json()
        active_ids = {item["id"] for item in body["groups"]["active"]}
        future_ids = {item["id"] for item in body["groups"]["future"]}
        assert "mem_py310_atlas" in active_ids
        assert "mem_py312_atlas" in future_ids
        assert "3.10" in body["answer"]


def test_explain_surfaces_review_and_rejected(tmp_path):
    with _client(tmp_path) as client:
        body = client.post(
            "/api/explain",
            json={
                "query": "What is the Atlas log retention policy?",
                "project": "atlas",
            },
        ).json()
        review_ids = {item["id"] for item in body["groups"]["needs_review"]}
        assert {"mem_retention_30", "mem_retention_90"} <= review_ids
        assert body["groups"]["rejected"] == []
        assert "review" in body["answer"].lower()

        rejected = client.post(
            "/api/explain",
            json={"query": "What Python version does the anonymous blog claim?"},
        ).json()
        assert any(item["id"] == "mem_py38_blog" for item in rejected["groups"]["rejected"])


def test_custom_memory_is_ingested_and_explained(tmp_path):
    with _client(tmp_path) as client:
        before = client.get("/api/health").json()["memory_count"]
        payload = {
            "content": "Project Atlas cache tier runs Redis 7.4 in production.",
            "assertion": {
                "entity": "project.atlas.cache",
                "attribute": "redis_version",
                "value": "7.4",
                "polarity": "affirm",
                "transition": False,
            },
            "scope": {"project": "atlas", "environment": "production", "domain": "engineering"},
            "provenance": {
                "source": "Atlas cache runbook",
                "source_type": "runbook",
                "author": "Platform Team",
                "collection_method": "manual_entry",
                "source_trust": 0.93,
            },
            "confidence": 0.94,
            "valid_from": "2026-12-08T00:00:00Z",
        }
        created = client.post("/api/memories", json=payload)
        assert created.status_code == 200
        result = created.json()
        assert result["decision"] in {"CREATE", "MERGE", "REPLACE"}
        assert result["memory"]["value"] == "7.4"
        assert client.get("/api/health").json()["memory_count"] == before + 1

        explained = client.post(
            "/api/explain",
            json={
                "query": "What Redis version does the Atlas cache use?",
                "project": "atlas",
                "environment": "production",
            },
        ).json()
        active = explained["groups"]["active"]
        assert any(item["value"] == "7.4" for item in active)
        assert "7.4" in explained["answer"]


def test_explain_without_matches_is_clean(tmp_path):
    with _client(tmp_path) as client:
        body = client.post(
            "/api/explain",
            json={"query": "What is the office coffee budget?"},
        ).json()
        assert body["groups"]["active"] == []
        assert body["groups"]["historical"] == []
        assert body["answer"]
