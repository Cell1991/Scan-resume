import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import critique, match, parse

app = FastAPI(
    title="Scan-Resume API",
    description="Document parsing, ATS scoring, and AI resume critique service.",
    version="0.1.0",
)

origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(parse.router, prefix="/api", tags=["parse"])
app.include_router(match.router, prefix="/api", tags=["match"])
app.include_router(critique.router, prefix="/api", tags=["critique"])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
