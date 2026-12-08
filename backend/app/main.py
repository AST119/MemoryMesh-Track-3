"""MemoryMesh FastAPI application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from . import __version__
from .agents import Supervisor
from .api import install_middleware, router
from .clock import now, parse_dt
from .demo import finalize_python_meta, python_upgrade_request
from .evaluation import run_evaluation
from .repository import Repository
from .seed import seed_demo


def ensure_seeded(repo: Repository) -> None:
    if repo.has_seed():
        if repo.latest_eval() is None:
            repo.save_eval(run_evaluation())
        return

    # Start from the pre-upgrade state, then let the supervisor create the
    # canonical Python conflict so the dashboard opens with a real handoff trace.
    seed_demo(repo, anchor=now(), with_python_312=False)
    boundary = parse_dt(repo.get_meta("python_boundary"))
    Supervisor(repo).ingest(python_upgrade_request(boundary), mode="startup")
    finalize_python_meta(repo)
    repo.save_eval(run_evaluation())


def create_app(repo: Repository | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        active_repo = repo or Repository()
        ensure_seeded(active_repo)
        app.state.repo = active_repo
        yield

    app = FastAPI(
        title="MemoryMesh API",
        description="Conflict-aware long-term AI memory with temporal and provenance reasoning.",
        version=__version__,
        lifespan=lifespan,
    )
    install_middleware(app)
    app.include_router(router)
    return app


app = create_app()
