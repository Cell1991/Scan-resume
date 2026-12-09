from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routers import critique, history, jd, match, parse, scan

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Document parsing, ATS readability auditing, hybrid scoring, and AI resume critique service.",
    version=settings.app_version,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scan.router, prefix="/api", tags=["scan"])
app.include_router(history.router, prefix="/api", tags=["history"])
app.include_router(jd.router, prefix="/api", tags=["jd"])
app.include_router(parse.router, prefix="/api", tags=["parse"])
app.include_router(match.router, prefix="/api", tags=["match"])
app.include_router(critique.router, prefix="/api", tags=["critique"])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}
