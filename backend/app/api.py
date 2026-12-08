"""FastAPI routes for MemoryMesh."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__, llm_judge
from .agents import Supervisor
from .clock import iso, now, parse_dt
from .config import CORS_ORIGINS
from .demo import finalize_python_meta, python_upgrade_request
from .evaluation import run_evaluation
from .explain import explain
from .metrics import compute_metrics, provenance_audit
from .repository import Repository
from .retrieval import retrieve
from .schemas import ConflictResolveIn, ExplainIn, MemoryIn
from .seed import seed_demo

router = APIRouter(prefix="/api")


def repo_from(request: Request) -> Repository:
    return request.app.state.repo


def _memory_brief(memory: dict[str, Any] | None) -> dict[str, Any] | None:
    if not memory:
        return None
    return {
        "id": memory["id"],
        "content": memory["content"],
        "entity": memory["entity"],
        "attribute": memory["attribute"],
        "value": memory["value"],
        "scope": memory.get("scope", {}),
        "status": memory["status"],
        "confidence": memory["confidence"],
        "valid_from": memory["valid_from"],
        "valid_until": memory["valid_until"],
        "provenance": memory.get("provenance", {}),
        "criticality": memory.get("criticality", "normal"),
    }


def conflict_view(repo: Repository, conflict: dict[str, Any]) -> dict[str, Any]:
    memories = [_memory_brief(repo.get_memory(memory_id)) for memory_id in conflict["memory_ids"]]
    return {**conflict, "memories": [item for item in memories if item]}


def build_graph(repo: Repository) -> dict[str, Any]:
    memories = repo.list_memories()
    edges = repo.list_edges()
    nodes = [
        {
            "id": memory["id"],
            "label": memory["content"],
            "short": f"{memory['attribute']} = {memory['value']}",
            "status": memory["status"],
            "confidence": memory["confidence"],
            "scope": memory.get("scope", {}),
            "valid_from": memory["valid_from"],
            "valid_until": memory["valid_until"],
            "entity": memory["entity"],
            "attribute": memory["attribute"],
            "value": memory["value"],
            "criticality": memory.get("criticality", "normal"),
            "source": memory.get("provenance", {}).get("source"),
        }
        for memory in memories
    ]
    known = {node["id"] for node in nodes}
    return {
        "nodes": nodes,
        "edges": [edge for edge in edges if edge["source"] in known and edge["target"] in known],
    }


def build_timeline(repo: Repository) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for memory in repo.list_memories():
        events.append(
            {
                "type": "memory",
                "date": memory["valid_from"],
                "end_date": memory["valid_until"],
                "memory_id": memory["id"],
                "title": memory["content"],
                "status": memory["status"],
                "label": f"{memory['attribute']} = {memory['value']}",
            }
        )
    for conflict in repo.list_conflicts():
        events.append(
            {
                "type": "conflict",
                "date": conflict["created_at"],
                "memory_id": conflict["id"],
                "title": conflict["explanation"],
                "status": conflict["status"],
                "label": conflict["decision"],
                "severity": conflict["severity"],
            }
        )
    return sorted(events, key=lambda item: item["date"], reverse=True)


def dashboard_snapshot(repo: Repository) -> dict[str, Any]:
    metrics = compute_metrics(repo)
    maybe_snapshot(repo, metrics)
    runs = repo.list_agent_runs(limit=12)
    latest = repo.get_agent_run(runs[0]["id"]) if runs else None
    return {
        "server_time": iso(now()),
        "metrics": metrics,
        "graph": build_graph(repo),
        "conflicts": [conflict_view(repo, conflict) for conflict in repo.list_conflicts()],
        "provenance": provenance_audit(repo),
        "timeline": build_timeline(repo),
        "runs": runs,
        "latest_run": latest,
        "retrieval_logs": repo.list_retrieval_logs(limit=10),
        "evaluation": repo.latest_eval(),
        "judge": llm_judge.status(),
        "meta": {
            "seed_anchor": repo.get_meta("seed_anchor"),
            "python_boundary": repo.get_meta("python_boundary"),
            "with_python_312": repo.get_meta("with_python_312"),
            "expected_conflict_count": repo.get_meta("expected_conflict_count"),
        },
    }


def maybe_snapshot(repo: Repository, metrics: dict[str, Any]) -> None:
    last = repo.get_meta("last_metric_snapshot_at")
    last_dt = parse_dt(last) if isinstance(last, str) else None
    if last_dt is None or (now() - last_dt).total_seconds() > 10:
        repo.save_metric_snapshot(metrics)
        repo.set_meta("last_metric_snapshot_at", iso(now()))


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    return {
        "status": "ok",
        "service": "memorymesh-backend",
        "version": __version__,
        "database": str(repo.path),
        "memory_count": repo.count_memories(),
        "seeded": repo.has_seed(),
        "judge": llm_judge.status(),
    }


@router.get("/dashboard")
def dashboard(request: Request) -> dict[str, Any]:
    return dashboard_snapshot(repo_from(request))


@router.get("/meta")
def meta(request: Request) -> dict[str, Any]:
    return repo_from(request).meta_all()


@router.get("/memories")
def memories(
    request: Request,
    status: str | None = None,
    project: str | None = None,
    environment: str | None = None,
    domain: str | None = None,
    team: str | None = None,
    q: str | None = None,
) -> dict[str, Any]:
    repo = repo_from(request)
    items = repo.list_memories(
        status=status,
        project=project,
        environment=environment,
        domain=domain,
        team=team,
        q=q,
    )
    return {"items": items, "count": len(items)}


@router.get("/memories/{memory_id}")
def memory_detail(memory_id: str, request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    memory = repo.get_memory(memory_id)
    if not memory:
        raise HTTPException(status_code=404, detail=f"Memory {memory_id} not found")
    edges = repo.edges_for(memory_id)
    related_ids = {edge["target"] if edge["source"] == memory_id else edge["source"] for edge in edges}
    related = [_memory_brief(repo.get_memory(item)) for item in related_ids]
    return {
        "memory": memory,
        "edges": edges,
        "related": [item for item in related if item],
        "conflict": repo.find_open_conflict_for(memory_id),
    }


@router.post("/memories")
def ingest_memory(payload: MemoryIn, request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    supervisor = Supervisor(repo)
    result = supervisor.ingest(payload, mode="api")
    if result["decision"] == "ERROR":
        return JSONResponse(status_code=422, content=result)
    return result


@router.get("/graph")
def graph(request: Request) -> dict[str, Any]:
    return build_graph(repo_from(request))


@router.get("/conflicts")
def conflicts(request: Request, status: str | None = None) -> dict[str, Any]:
    repo = repo_from(request)
    items = [conflict_view(repo, conflict) for conflict in repo.list_conflicts(status=status)]
    return {"items": items, "count": len(items)}


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: str, payload: ConflictResolveIn, request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    conflict = repo.get_conflict(conflict_id)
    if not conflict:
        raise HTTPException(status_code=404, detail=f"Conflict {conflict_id} not found")
    if conflict["status"] == "resolved":
        raise HTTPException(status_code=409, detail="Conflict is already resolved")

    memories = [repo.get_memory(memory_id) for memory_id in conflict["memory_ids"]]
    memories = [memory for memory in memories if memory]
    if not memories:
        raise HTTPException(status_code=409, detail="Conflict has no retrievable memories")

    preferred = payload.preferred_memory_id
    if preferred and preferred not in {memory["id"] for memory in memories}:
        raise HTTPException(status_code=400, detail="preferred_memory_id must belong to the conflict")
    if not preferred:
        preferred = max(memories, key=lambda item: item["valid_from"])["id"]

    stamp = iso(now())
    if payload.decision in {"REPLACE", "MODIFY"}:
        chosen = next(memory for memory in memories if memory["id"] == preferred)
        for memory in memories:
            if memory["id"] == preferred:
                repo.update_memory(
                    memory["id"],
                    {"status": "active", "resolution_note": payload.note or "Human-approved resolution."},
                )
            else:
                updates: dict[str, Any] = {
                    "status": "historical",
                    "superseded_by": chosen["id"],
                    "resolution_note": f"Human-approved supersession by {chosen['id']}.",
                }
                if not memory.get("valid_until"):
                    updates["valid_until"] = stamp
                repo.update_memory(memory["id"], updates)
                repo.add_edge(chosen["id"], memory["id"], "supersedes", {"human_approved": True})
                repo.add_edge(memory["id"], chosen["id"], "superseded_by", {"human_approved": True})
                repo.add_edge(memory["id"], chosen["id"], "contradicts", {"resolved": True})
    elif payload.decision == "COEXIST":
        for memory in memories:
            repo.update_memory(memory["id"], {"status": "active", "resolution_note": payload.note or "Human-approved coexistence."})
            for other in memories:
                if other["id"] != memory["id"]:
                    repo.add_edge(memory["id"], other["id"], "same_entity", {"coexist": True, "human_approved": True})
    else:  # REJECT
        for memory in memories:
            if memory["id"] == preferred:
                repo.update_memory(
                    memory["id"],
                    {"status": "rejected", "resolution_note": payload.note or "Human rejected this claim."},
                )
            else:
                repo.update_memory(memory["id"], {"status": "active", "resolution_note": "Human retained this fact."})

    updated = repo.update_conflict(
        conflict_id,
        {
            "status": "resolved",
            "decision": payload.decision,
            "resolution": payload.note or f"Human approved {payload.decision}.",
            "resolved_at": stamp,
        },
    )
    return {
        "conflict": conflict_view(repo, updated),
        "metrics": compute_metrics(repo),
        "message": f"Conflict resolved with {payload.decision}.",
    }


@router.get("/timeline")
def timeline(request: Request) -> dict[str, Any]:
    items = build_timeline(repo_from(request))
    return {"items": items[:80], "count": len(items)}


@router.get("/provenance/audit")
def provenance(request: Request) -> dict[str, Any]:
    return provenance_audit(repo_from(request))


@router.get("/retrieve")
def retrieve_memories(
    request: Request,
    q: str = Query(min_length=1, description="Natural-language retrieval query"),
    project: str | None = None,
    environment: str | None = None,
    domain: str | None = None,
    team: str | None = None,
    as_of: str | None = None,
    max_results: int = Query(default=6, ge=1, le=20),
    token_budget: int = Query(default=500, ge=50, le=4000),
    include_historical: bool = False,
) -> dict[str, Any]:
    repo = repo_from(request)
    parsed_as_of = parse_dt(as_of) if as_of else None
    return retrieve(
        repo,
        q,
        context={
            "project": project,
            "environment": environment,
            "domain": domain,
            "team": team,
        },
        as_of=parsed_as_of,
        max_results=max_results,
        token_budget=token_budget,
        include_historical=include_historical,
    )


@router.get("/retrieval/log")
def retrieval_log(request: Request, limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    items = repo_from(request).list_retrieval_logs(limit=limit)
    return {"items": items, "count": len(items)}


@router.post("/explain")
def explain_memories(payload: ExplainIn, request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    return explain(
        repo,
        payload.query,
        context={
            "project": payload.project,
            "environment": payload.environment,
            "domain": payload.domain,
            "team": payload.team,
        },
        as_of=payload.as_of,
        include_historical=payload.include_historical,
    )


@router.get("/metrics")
def metrics(request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    result = compute_metrics(repo)
    maybe_snapshot(repo, result)
    return result


@router.get("/metrics/history")
def metrics_history(request: Request, limit: int = Query(default=40, ge=1, le=200)) -> dict[str, Any]:
    items = repo_from(request).list_metric_snapshots(limit=limit)
    return {"items": items, "count": len(items)}


@router.get("/agents/runs")
def agent_runs(request: Request, limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
    items = repo_from(request).list_agent_runs(limit=limit)
    return {"items": items, "count": len(items)}


@router.get("/agents/runs/{run_id}")
def agent_run_detail(run_id: str, request: Request) -> dict[str, Any]:
    run = repo_from(request).get_agent_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@router.post("/demo/replay")
def demo_replay(request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    seed_demo(repo, anchor=now(), with_python_312=False)
    before = dashboard_snapshot(repo)
    boundary = parse_dt(repo.get_meta("python_boundary"))
    supervisor = Supervisor(repo)
    result = supervisor.ingest(python_upgrade_request(boundary), mode="demo")
    finalize_python_meta(repo)
    report = run_evaluation()
    eval_id = repo.save_eval(report)
    after = dashboard_snapshot(repo)
    return {
        "before": before,
        "after": after,
        "result": result,
        "evaluation": {**report, "eval_id": eval_id},
        "message": (
            "Replayed the Python 3.10 → 3.12 conflict: 3.10 is historical, "
            "3.12 is current."
        ),
    }


@router.post("/eval/run")
def eval_run(request: Request) -> dict[str, Any]:
    repo = repo_from(request)
    report = run_evaluation()
    eval_id = repo.save_eval(report)
    return {**report, "eval_id": eval_id}


@router.get("/eval/latest")
def eval_latest(request: Request) -> dict[str, Any]:
    report = repo_from(request).latest_eval()
    if not report:
        raise HTTPException(status_code=404, detail="No evaluation has been run")
    return report


@router.get("/judge")
def judge_status() -> dict[str, Any]:
    return llm_judge.status()


def install_middleware(app: Any) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
