import asyncio
from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import criteria, critique, history, jd, match, parse, scan
from app.services.jobs.company_catalog import is_catalog_stale, upsert_uat_jobs_snapshot
from app.services.jobs.job_score_client import (
    close_uat_http_client,
    fetch_all_uat_jobs_readonly,
    get_background_uat_semaphore,
)

settings = get_settings()

_AUTO_SYNC_INTERVAL_SECONDS = 6 * 60 * 60  # Gentle read-only sync every 6 hours


async def _background_catalog_sync_loop() -> None:
    """Periodically refresh the local SQLite mirror from read-only UAT when stale (>= 6h)."""
    # Brief delay so startup finishes immediately before checking staleness
    await asyncio.sleep(2.0)
    while True:
        try:
            cfg = get_settings()
            if cfg.job_score_enabled and cfg.job_score_api_key.strip() and is_catalog_stale(6.0):
                sem = get_background_uat_semaphore()
                async with sem:
                    jobs = await fetch_all_uat_jobs_readonly()
                    if jobs:
                        upsert_uat_jobs_snapshot(jobs)
        except asyncio.CancelledError:
            break
        except Exception:
            # Never crash app if UAT is temporarily unreachable
            pass
        await asyncio.sleep(_AUTO_SYNC_INTERVAL_SECONDS)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    sync_task: asyncio.Task | None = None
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        sync_task = asyncio.create_task(_background_catalog_sync_loop())
    try:
        yield
    finally:
        if sync_task is not None:
            sync_task.cancel()
            try:
                await sync_task
            except asyncio.CancelledError:
                pass
        await close_uat_http_client()


app = FastAPI(
    title=settings.app_name,
    description="Document parsing, ATS readability auditing, hybrid scoring, and AI resume critique service.",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scan.router, prefix="/api", tags=["scan"])
app.include_router(criteria.router, prefix="/api", tags=["criteria"])
app.include_router(history.router, prefix="/api", tags=["history"])
app.include_router(jd.router, prefix="/api", tags=["jd"])
app.include_router(parse.router, prefix="/api", tags=["parse"])
app.include_router(match.router, prefix="/api", tags=["match"])
app.include_router(critique.router, prefix="/api", tags=["critique"])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}
