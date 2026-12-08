"""Typed request/response contracts for the MemoryMesh API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Assertion(BaseModel):
    entity: str = Field(description="Stable entity key, e.g. project.atlas.backend")
    attribute: str = Field(description="Attribute, e.g. python_version")
    value: str = Field(description="Claimed value, e.g. 3.12")
    polarity: Literal["affirm", "deny"] = "affirm"
    transition: bool = Field(
        default=False,
        description="True when the source describes a change event (moved, migrated, upgraded).",
    )


class Scope(BaseModel):
    project: str = "atlas"
    environment: str = "production"
    domain: str = "engineering"
    team: str | None = None
    criticality: Literal["normal", "high"] = "normal"


class Provenance(BaseModel):
    source: str
    source_type: str = "document"
    author: str | None = None
    collection_method: str = "manual_entry"
    source_uri: str | None = None
    retrieved_at: datetime | None = None
    source_trust: float = Field(default=0.7, ge=0.0, le=1.0)


class MemoryIn(BaseModel):
    content: str = Field(min_length=3)
    assertion: Assertion | None = None
    scope: Scope = Field(default_factory=Scope)
    provenance: Provenance
    observed_at: datetime | None = None
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    tags: list[str] = Field(default_factory=list)


class ConflictResolveIn(BaseModel):
    decision: Literal["REPLACE", "COEXIST", "REJECT", "MODIFY"]
    preferred_memory_id: str | None = None
    note: str | None = None


class RetrievalRequest(BaseModel):
    query: str
    project: str | None = None
    environment: str | None = None
    domain: str | None = None
    team: str | None = None
    as_of: datetime | None = None
    max_results: int = Field(default=6, ge=1, le=20)
    token_budget: int = Field(default=500, ge=50, le=4000)
    include_historical: bool = False


class ExplainIn(BaseModel):
    query: str = Field(min_length=2, description="Natural-language question over stored memories")
    project: str | None = None
    environment: str | None = None
    domain: str | None = None
    team: str | None = None
    as_of: datetime | None = None
    include_historical: bool = True
