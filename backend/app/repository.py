"""Repository layer: the only module that mutates the memory graph."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from . import db
from .clock import iso, now, parse_dt
from .config import database_path


JSON_COLUMNS = {
    "scope": "scope_json",
    "provenance": "provenance_json",
    "tags": "tags_json",
    "supersedes": "supersedes_json",
    "memory_ids": "memory_ids_json",
    "evidence": "evidence_json",
    "context": "context_json",
    "input": "input_json",
    "output": "output_json",
    "excluded": "excluded_json",
    "result_ids": "result_ids_json",
    "metrics": "metrics_json",
    "report": "report_json",
    "metadata": "metadata_json",
}


def _dumps(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"), default=str)


def _loads(value: str | None, default: Any) -> Any:
    if value is None or value == "":
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def _memory_from_row(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "content": row["content"],
        "entity": row["entity"],
        "attribute": row["attribute"],
        "value": row["value"],
        "polarity": row["polarity"],
        "scope": _loads(row["scope_json"], {}),
        "observed_at": row["observed_at"],
        "valid_from": row["valid_from"],
        "valid_until": row["valid_until"],
        "status": row["status"],
        "confidence": row["confidence"],
        "provenance": _loads(row["provenance_json"], {}),
        "tags": _loads(row["tags_json"], []),
        "criticality": row["criticality"],
        "supersedes": _loads(row["supersedes_json"], []),
        "superseded_by": row["superseded_by"],
        "resolution_note": row["resolution_note"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


class Repository:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path else database_path()
        self.initialize()

    def initialize(self) -> None:
        db.initialize(self.path)

    def reset(self) -> None:
        db.reset(self.path)

    # ------------------------------------------------------------------
    # Memories
    # ------------------------------------------------------------------
    def insert_memory(self, memory: dict[str, Any]) -> dict[str, Any]:
        stamp = iso(memory.get("created_at") or now())
        record = {
            "id": memory.get("id") or f"mem_{uuid.uuid4().hex[:12]}",
            "content": memory["content"],
            "entity": memory["entity"],
            "attribute": memory["attribute"],
            "value": memory["value"],
            "polarity": memory.get("polarity", "affirm"),
            "scope_json": _dumps(memory.get("scope", {})),
            "observed_at": iso(memory.get("observed_at") or now()),
            "valid_from": iso(memory.get("valid_from") or now()),
            "valid_until": iso(memory.get("valid_until")),
            "status": memory.get("status", "active"),
            "confidence": float(memory.get("confidence", 0.8)),
            "provenance_json": _dumps(memory.get("provenance", {})),
            "tags_json": _dumps(memory.get("tags", [])),
            "criticality": memory.get("criticality", memory.get("scope", {}).get("criticality", "normal")),
            "supersedes_json": _dumps(memory.get("supersedes", [])),
            "superseded_by": memory.get("superseded_by"),
            "resolution_note": memory.get("resolution_note"),
            "created_at": stamp,
            "updated_at": iso(memory.get("updated_at") or now()),
        }
        columns = ", ".join(record.keys())
        placeholders = ", ".join("?" for _ in record)
        conn = db.connect(self.path)
        try:
            conn.execute(f"INSERT INTO memories ({columns}) VALUES ({placeholders})", tuple(record.values()))
            conn.commit()
        finally:
            conn.close()
        return self.get_memory(record["id"])  # type: ignore[return-value]

    def update_memory(self, memory_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        if not updates:
            return self.get_memory(memory_id)
        mapped: dict[str, Any] = {}
        for key, value in updates.items():
            if key in JSON_COLUMNS:
                mapped[JSON_COLUMNS[key]] = _dumps(value)
            elif key in {"observed_at", "valid_from", "valid_until", "created_at", "updated_at"}:
                mapped[key] = iso(value)
            else:
                mapped[key] = value
        mapped["updated_at"] = iso(now())
        assignments = ", ".join(f"{key} = ?" for key in mapped)
        conn = db.connect(self.path)
        try:
            conn.execute(
                f"UPDATE memories SET {assignments} WHERE id = ?",
                tuple(mapped.values()) + (memory_id,),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get_memory(memory_id)

    def get_memory(self, memory_id: str) -> dict[str, Any] | None:
        conn = db.connect(self.path)
        try:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        finally:
            conn.close()
        return _memory_from_row(row) if row else None

    def list_memories(
        self,
        status: str | None = None,
        project: str | None = None,
        environment: str | None = None,
        domain: str | None = None,
        team: str | None = None,
        q: str | None = None,
        entity: str | None = None,
        attribute: str | None = None,
    ) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute("SELECT * FROM memories ORDER BY valid_from DESC, id").fetchall()
        finally:
            conn.close()
        memories = [_memory_from_row(row) for row in rows]
        filtered: list[dict[str, Any]] = []
        needle = (q or "").lower().strip()
        for memory in memories:
            scope = memory.get("scope", {})
            if status and memory["status"] != status:
                continue
            if project and scope.get("project") != project:
                continue
            if environment and scope.get("environment") != environment:
                continue
            if domain and scope.get("domain") != domain:
                continue
            if team and scope.get("team") != team:
                continue
            if entity and memory["entity"] != entity:
                continue
            if attribute and memory["attribute"] != attribute:
                continue
            if needle:
                haystack = " ".join(
                    [
                        memory["content"],
                        memory["entity"],
                        memory["attribute"],
                        memory["value"],
                        " ".join(memory.get("tags", [])),
                    ]
                ).lower()
                if needle not in haystack:
                    continue
            filtered.append(memory)
        return filtered

    def find_by_assertion(self, entity: str, attribute: str) -> list[dict[str, Any]]:
        return self.list_memories(entity=entity, attribute=attribute)

    def count_memories(self, status: str | None = None) -> int:
        return len(self.list_memories(status=status))

    # ------------------------------------------------------------------
    # Edges
    # ------------------------------------------------------------------
    def add_edge(
        self,
        source_id: str,
        target_id: str,
        edge_type: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT OR IGNORE INTO edges
                   (source_id, target_id, type, metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (source_id, target_id, edge_type, _dumps(metadata or {}), iso(now())),
            )
            conn.commit()
        finally:
            conn.close()

    def list_edges(self) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute("SELECT * FROM edges ORDER BY id").fetchall()
        finally:
            conn.close()
        return [
            {
                "id": row["id"],
                "source": row["source_id"],
                "target": row["target_id"],
                "type": row["type"],
                "metadata": _loads(row["metadata_json"], {}),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def edges_for(self, memory_id: str) -> list[dict[str, Any]]:
        return [
            edge
            for edge in self.list_edges()
            if edge["source"] == memory_id or edge["target"] == memory_id
        ]

    # ------------------------------------------------------------------
    # Conflicts
    # ------------------------------------------------------------------
    def insert_conflict(
        self,
        memory_ids: Iterable[str],
        decision: str,
        status: str,
        explanation: str,
        severity: str = "normal",
        context_key: str = "",
        evidence: dict[str, Any] | None = None,
        resolution: str | None = None,
    ) -> dict[str, Any]:
        conflict_id = f"conf_{uuid.uuid4().hex[:10]}"
        stamp = iso(now())
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT INTO conflicts
                   (id, memory_ids_json, status, decision, severity, context_key,
                    explanation, evidence_json, created_at, resolved_at, resolution)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    conflict_id,
                    _dumps(list(memory_ids)),
                    status,
                    decision,
                    severity,
                    context_key,
                    explanation,
                    _dumps(evidence or {}),
                    stamp,
                    stamp if status == "resolved" else None,
                    resolution,
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get_conflict(conflict_id)  # type: ignore[return-value]

    def get_conflict(self, conflict_id: str) -> dict[str, Any] | None:
        conn = db.connect(self.path)
        try:
            row = conn.execute("SELECT * FROM conflicts WHERE id = ?", (conflict_id,)).fetchone()
        finally:
            conn.close()
        return self._conflict_from_row(row) if row else None

    def list_conflicts(self, status: str | None = None) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            if status:
                rows = conn.execute(
                    "SELECT * FROM conflicts WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM conflicts ORDER BY created_at DESC").fetchall()
        finally:
            conn.close()
        return [self._conflict_from_row(row) for row in rows]

    def update_conflict(self, conflict_id: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        mapped: dict[str, Any] = {}
        for key, value in updates.items():
            if key in JSON_COLUMNS:
                mapped[JSON_COLUMNS[key]] = _dumps(value)
            elif key == "resolved_at":
                mapped[key] = iso(value)
            else:
                mapped[key] = value
        if not mapped:
            return self.get_conflict(conflict_id)
        assignments = ", ".join(f"{key} = ?" for key in mapped)
        conn = db.connect(self.path)
        try:
            conn.execute(
                f"UPDATE conflicts SET {assignments} WHERE id = ?",
                tuple(mapped.values()) + (conflict_id,),
            )
            conn.commit()
        finally:
            conn.close()
        return self.get_conflict(conflict_id)

    def find_open_conflict_for(self, memory_id: str) -> dict[str, Any] | None:
        for conflict in self.list_conflicts():
            if conflict["status"] == "resolved":
                continue
            if memory_id in conflict["memory_ids"]:
                return conflict
        return None

    @staticmethod
    def _conflict_from_row(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"],
            "memory_ids": _loads(row["memory_ids_json"], []),
            "status": row["status"],
            "decision": row["decision"],
            "severity": row["severity"],
            "context_key": row["context_key"],
            "explanation": row["explanation"],
            "evidence": _loads(row["evidence_json"], {}),
            "created_at": row["created_at"],
            "resolved_at": row["resolved_at"],
            "resolution": row["resolution"],
        }

    # ------------------------------------------------------------------
    # Agent runs and handoffs
    # ------------------------------------------------------------------
    def create_agent_run(
        self,
        mode: str,
        input_payload: dict[str, Any],
        started_at: datetime | None = None,
    ) -> str:
        run_id = f"run_{uuid.uuid4().hex[:10]}"
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT INTO agent_runs
                   (id, mode, input_json, decision, status, summary, started_at, finished_at, total_ms)
                   VALUES (?, ?, ?, 'PENDING', 'running', '', ?, ?, 0)""",
                (run_id, mode, _dumps(input_payload), iso(started_at or now()), iso(started_at or now())),
            )
            conn.commit()
        finally:
            conn.close()
        return run_id

    def finish_agent_run(
        self,
        run_id: str,
        decision: str,
        status: str,
        summary: str,
        started_at: datetime | str,
    ) -> None:
        finished = now()
        started = parse_dt(started_at) or finished
        elapsed = max(0, int((finished - started).total_seconds() * 1000))
        conn = db.connect(self.path)
        try:
            conn.execute(
                """UPDATE agent_runs
                   SET decision = ?, status = ?, summary = ?, finished_at = ?, total_ms = ?
                   WHERE id = ?""",
                (decision, status, summary, iso(finished), elapsed, run_id),
            )
            conn.commit()
        finally:
            conn.close()

    def add_agent_step(
        self,
        run_id: str,
        seq: int,
        worker: str,
        status: str,
        context: dict[str, Any],
        output: dict[str, Any],
        evidence: list[str],
        context_tokens: int,
        latency_ms: int,
    ) -> None:
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT INTO agent_steps
                   (run_id, seq, worker, status, context_json, output_json, evidence_json,
                    context_tokens, latency_ms, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    run_id,
                    seq,
                    worker,
                    status,
                    _dumps(context),
                    _dumps(output),
                    _dumps(evidence),
                    context_tokens,
                    latency_ms,
                    iso(now()),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def list_agent_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute(
                "SELECT * FROM agent_runs ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
        finally:
            conn.close()
        return [
            {
                "id": row["id"],
                "mode": row["mode"],
                "input": _loads(row["input_json"], {}),
                "decision": row["decision"],
                "status": row["status"],
                "summary": row["summary"],
                "started_at": row["started_at"],
                "finished_at": row["finished_at"],
                "total_ms": row["total_ms"],
            }
            for row in rows
        ]

    def get_agent_run(self, run_id: str) -> dict[str, Any] | None:
        conn = db.connect(self.path)
        try:
            row = conn.execute("SELECT * FROM agent_runs WHERE id = ?", (run_id,)).fetchone()
            if not row:
                return None
            steps = conn.execute(
                "SELECT * FROM agent_steps WHERE run_id = ? ORDER BY seq", (run_id,)
            ).fetchall()
        finally:
            conn.close()
        run = {
            "id": row["id"],
            "mode": row["mode"],
            "input": _loads(row["input_json"], {}),
            "decision": row["decision"],
            "status": row["status"],
            "summary": row["summary"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "total_ms": row["total_ms"],
        }
        run["steps"] = [
            {
                "seq": step["seq"],
                "worker": step["worker"],
                "status": step["status"],
                "context": _loads(step["context_json"], {}),
                "output": _loads(step["output_json"], {}),
                "evidence": _loads(step["evidence_json"], []),
                "context_tokens": step["context_tokens"],
                "latency_ms": step["latency_ms"],
                "created_at": step["created_at"],
            }
            for step in steps
        ]
        return run

    # ------------------------------------------------------------------
    # Retrieval logs
    # ------------------------------------------------------------------
    def log_retrieval(
        self,
        query: str,
        context: dict[str, Any],
        result_ids: list[str],
        excluded: list[dict[str, Any]],
        confidence: float,
        latency_ms: float,
        tokens: int,
    ) -> None:
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT INTO retrieval_logs
                   (query, context_json, result_ids_json, excluded_json, confidence,
                    latency_ms, tokens, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    query,
                    _dumps(context),
                    _dumps(result_ids),
                    _dumps(excluded),
                    confidence,
                    latency_ms,
                    tokens,
                    iso(now()),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def list_retrieval_logs(self, limit: int = 20) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute(
                "SELECT * FROM retrieval_logs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        finally:
            conn.close()
        return [
            {
                "id": row["id"],
                "query": row["query"],
                "context": _loads(row["context_json"], {}),
                "result_ids": _loads(row["result_ids_json"], []),
                "excluded": _loads(row["excluded_json"], []),
                "confidence": row["confidence"],
                "latency_ms": row["latency_ms"],
                "tokens": row["tokens"],
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    # ------------------------------------------------------------------
    # Metrics, evaluations, metadata
    # ------------------------------------------------------------------
    def save_metric_snapshot(self, metrics: dict[str, Any]) -> None:
        conn = db.connect(self.path)
        try:
            conn.execute(
                "INSERT INTO metric_snapshots (captured_at, metrics_json) VALUES (?, ?)",
                (iso(now()), _dumps(metrics)),
            )
            conn.commit()
        finally:
            conn.close()

    def list_metric_snapshots(self, limit: int = 40) -> list[dict[str, Any]]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute(
                "SELECT * FROM metric_snapshots ORDER BY captured_at DESC LIMIT ?", (limit,)
            ).fetchall()
        finally:
            conn.close()
        return [
            {"captured_at": row["captured_at"], "metrics": _loads(row["metrics_json"], {})}
            for row in reversed(rows)
        ]

    def save_eval(self, report: dict[str, Any]) -> str:
        eval_id = f"eval_{uuid.uuid4().hex[:10]}"
        checks = report.get("checks", [])
        passed = all(check.get("passed") for check in checks)
        conn = db.connect(self.path)
        try:
            conn.execute(
                """INSERT INTO eval_runs
                   (id, created_at, report_json, passed, total_checks, passed_checks)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    eval_id,
                    iso(now()),
                    _dumps(report),
                    int(passed),
                    len(checks),
                    sum(1 for check in checks if check.get("passed")),
                ),
            )
            conn.commit()
        finally:
            conn.close()
        return eval_id

    def latest_eval(self) -> dict[str, Any] | None:
        conn = db.connect(self.path)
        try:
            row = conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 1").fetchone()
        finally:
            conn.close()
        if not row:
            return None
        report = _loads(row["report_json"], {})
        report["eval_id"] = row["id"]
        report["created_at"] = row["created_at"]
        report["passed"] = bool(row["passed"])
        report["total_checks"] = row["total_checks"]
        report["passed_checks"] = row["passed_checks"]
        return report

    def set_meta(self, key: str, value: Any) -> None:
        conn = db.connect(self.path)
        try:
            conn.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, _dumps(value) if not isinstance(value, str) else value),
            )
            conn.commit()
        finally:
            conn.close()

    def get_meta(self, key: str, default: Any = None) -> Any:
        conn = db.connect(self.path)
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        finally:
            conn.close()
        if not row:
            return default
        value = row["value"]
        try:
            return json.loads(value)
        except (TypeError, json.JSONDecodeError):
            return value

    def meta_all(self) -> dict[str, Any]:
        conn = db.connect(self.path)
        try:
            rows = conn.execute("SELECT key, value FROM meta").fetchall()
        finally:
            conn.close()
        result = {}
        for row in rows:
            try:
                result[row["key"]] = json.loads(row["value"])
            except (TypeError, json.JSONDecodeError):
                result[row["key"]] = row["value"]
        return result

    def has_seed(self) -> bool:
        return self.get_meta("seed_anchor") is not None and self.count_memories() > 0
