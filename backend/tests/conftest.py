from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.repository import Repository  # noqa: E402


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "memorymesh-test.db")


@pytest.fixture
def fixed_now():
    return datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)


def sample_memory(memory_id: str = "mem_1", **overrides):
    base = {
        "id": memory_id,
        "content": "Project Atlas backend runs Python 3.10 in production.",
        "entity": "project.atlas.backend",
        "attribute": "python_version",
        "value": "3.10",
        "scope": {
            "project": "atlas",
            "environment": "production",
            "domain": "engineering",
            "team": "platform",
        },
        "observed_at": "2024-01-15T00:00:00Z",
        "valid_from": "2024-01-15T00:00:00Z",
        "valid_until": None,
        "status": "active",
        "confidence": 0.9,
        "provenance": {
            "source": "Handbook",
            "source_type": "document",
            "author": "Platform Team",
            "collection_method": "manual_entry",
            "source_uri": "internal://handbook",
            "retrieved_at": "2024-01-15T00:00:00Z",
            "source_trust": 0.9,
        },
        "tags": ["python"],
    }
    base.update(overrides)
    return base
