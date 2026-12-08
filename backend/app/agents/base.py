"""Shared agent contracts: isolated context, structured handoff, timing."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable


def estimate_tokens(value: Any) -> int:
    if isinstance(value, str):
        text = value
    else:
        text = json.dumps(value, separators=(",", ":"), default=str)
    return max(1, int(len(text) / 4))


@dataclass
class Handoff:
    worker: str
    to: str
    status: str
    summary: str
    context: dict[str, Any]
    output: dict[str, Any]
    evidence: list[str] = field(default_factory=list)
    data: Any = None
    context_tokens: int = 0
    latency_ms: int = 0

    def persisted_output(self) -> dict[str, Any]:
        return self.output


class TimedWorker:
    name = "worker"
    next_worker = "supervisor"

    def timed(self, context: dict[str, Any], fn: Callable[[], Handoff]) -> Handoff:
        started = time.perf_counter()
        handoff = fn()
        handoff.worker = self.name
        handoff.to = self.next_worker
        handoff.context = context
        handoff.context_tokens = estimate_tokens(context)
        handoff.latency_ms = max(1, int((time.perf_counter() - started) * 1000))
        return handoff
