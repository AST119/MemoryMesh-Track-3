"""Application configuration for MemoryMesh."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def database_path() -> Path:
    """Return the active SQLite path, allowing tests and demos to override it."""
    configured = os.getenv("MEMORYMESH_DB")
    path = Path(configured) if configured else DATA_DIR / "memorymesh.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@dataclass(frozen=True)
class LLMSettings:
    api_key: str | None
    base_url: str
    model: str | None

    @property
    def enabled(self) -> bool:
        return bool(self.api_key and self.model)


def llm_settings() -> LLMSettings:
    return LLMSettings(
        api_key=os.getenv("MEMORYMESH_LLM_API_KEY"),
        base_url=os.getenv("MEMORYMESH_LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        model=os.getenv("MEMORYMESH_LLM_MODEL"),
    )


CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]
