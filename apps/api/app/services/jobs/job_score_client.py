"""Security-hardened client for UAT Job Scoring AI.

Security & upstream-safety guarantees:
1. Hard allowlist for UAT host (`unicorn.manageai.co.th`) and explicit blocklist
   against PRD (`ai-recommend.manageai.co.th`, `/ai-job-scoring`) so PRD can
   never be contacted even via misconfiguration.
2. HTTPS-only with `follow_redirects=False` to prevent open-redirect bypasses.
3. Strictly READ-ONLY endpoints — never calls `/api/v1/job/{insert|update|delete}`.
4. Shared Keep-Alive HTTP connection pool + gentle concurrency limit (`Semaphore(1)`
   for background tasks) so upstream UAT is never flooded or slowed down.
5. API key stays strictly server-side; sends opaque hashed IDs instead of raw PII.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings

_ALLOWED_UAT_HOSTS = frozenset({"unicorn.manageai.co.th"})
_FORBIDDEN_HOSTS = frozenset({"ai-recommend.manageai.co.th"})
_FORBIDDEN_PATH_TOKENS = ("ai-job-scoring",)
_MAX_TEXT_CHARS = 12_000

# Loop-aware persistent Keep-Alive HTTP client pool (avoids TLS handshake on every call)
_shared_client: httpx.AsyncClient | None = None
_shared_client_loop_id: int | None = None
_bg_semaphores: dict[int, asyncio.Semaphore] = {}


class JobScoreSecurityError(RuntimeError):
    """Raised when a configured URL violates the UAT-only security policy."""


class JobScoreUpstreamError(RuntimeError):
    """Raised when the UAT service returns an error or times out (sanitized)."""


def validate_uat_base_url(raw_url: str) -> str:
    """Enforce UAT-only HTTPS allowlist and explicitly block PRD."""
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        raise JobScoreSecurityError("JOB_SCORE_BASE_URL is empty")

    parsed = urlparse(cleaned)
    host = (parsed.hostname or "").lower()
    path_lower = (parsed.path or "").lower()

    if host in _FORBIDDEN_HOSTS or any(tok in path_lower for tok in _FORBIDDEN_PATH_TOKENS):
        raise JobScoreSecurityError(
            "Blocked access to PRD Job Scoring environment; only UAT is permitted"
        )
    if parsed.scheme != "https" or host not in _ALLOWED_UAT_HOSTS:
        raise JobScoreSecurityError(
            f"Untrusted Job Scoring host '{host}'; only UAT host is allowed"
        )
    return cleaned


def _get_uat_http_client() -> httpx.AsyncClient:
    """Return a persistent Keep-Alive AsyncClient bound to the active event loop."""
    global _shared_client, _shared_client_loop_id
    loop_id = id(asyncio.get_running_loop())
    if _shared_client is None or _shared_client.is_closed or _shared_client_loop_id != loop_id:
        _shared_client = httpx.AsyncClient(
            follow_redirects=False,
            limits=httpx.Limits(
                max_connections=4,
                max_keepalive_connections=4,
                keepalive_expiry=60.0,
            ),
        )
        _shared_client_loop_id = loop_id
    return _shared_client


def get_background_uat_semaphore() -> asyncio.Semaphore:
    """Serialize background UAT calls (max 1 at a time) so upstream is never stressed."""
    loop_id = id(asyncio.get_running_loop())
    sem = _bg_semaphores.get(loop_id)
    if sem is None:
        sem = asyncio.Semaphore(1)
        _bg_semaphores[loop_id] = sem
    return sem


async def close_uat_http_client() -> None:
    """Cleanly close the shared Keep-Alive HTTP pool on server shutdown."""
    global _shared_client, _shared_client_loop_id
    if _shared_client is not None and not _shared_client.is_closed:
        await _shared_client.aclose()
    _shared_client = None
    _shared_client_loop_id = None
    _bg_semaphores.clear()


def _opaque_id(prefix: str, seed: str) -> str:
    digest = hashlib.sha256(seed.encode("utf-8", errors="ignore")).hexdigest()[:12]
    return f"{prefix}_{digest}"


def _sanitize_text(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    return normalized[:_MAX_TEXT_CHARS]


async def _post_uat_json(
    endpoint_path: str,
    payload: dict[str, Any],
    params: dict[str, Any] | None = None,
    timeout_override: float | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.job_score_enabled:
        raise JobScoreUpstreamError("UAT Job Scoring integration is disabled")
    if not settings.job_score_api_key.strip():
        raise JobScoreUpstreamError("UAT Job Scoring API key is not configured")

    base_url = validate_uat_base_url(settings.job_score_base_url)
    target_url = f"{base_url}{endpoint_path}"
    timeout = timeout_override or float(settings.job_score_timeout_seconds or 25.0)

    headers = {
        "apiKey": settings.job_score_api_key.strip(),
        "Content-Type": "application/json",
    }

    client = _get_uat_http_client()
    try:
        resp = await client.post(
            target_url,
            params=params,
            json=payload,
            headers=headers,
            timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        raise JobScoreUpstreamError("UAT service timed out") from exc
    except httpx.HTTPError as exc:
        raise JobScoreUpstreamError("UAT service connection failed") from exc

    if resp.status_code == 401 or resp.status_code == 403:
        raise JobScoreUpstreamError("UAT authentication rejected")
    if resp.status_code >= 400:
        raise JobScoreUpstreamError(f"UAT service returned status {resp.status_code}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise JobScoreUpstreamError("UAT service returned invalid JSON") from exc

    if not isinstance(data, dict) or not data.get("status"):
        raise JobScoreUpstreamError("UAT service reported unsuccessful status")

    return data


async def extract_jd_entities_uat(jd_text: str) -> dict[str, Any]:
    """Call UAT /api/v1/extraction to extract position & weighted requirements."""
    cleaned = _sanitize_text(jd_text)
    if len(cleaned) < 10:
        raise JobScoreUpstreamError("Job description text is too short")

    data = await _post_uat_json(
        "/api/v1/extraction",
        payload={
            "text": cleaned,
            "job_id": _opaque_id("jd", cleaned),
        },
        timeout_override=15.0,
    )
    items = data.get("data")
    if not isinstance(items, list) or not items:
        raise JobScoreUpstreamError("No extraction items returned")
    first = items[0]
    if not isinstance(first, dict):
        raise JobScoreUpstreamError("Malformed extraction item")
    return first


async def fetch_all_uat_jobs_readonly() -> list[dict[str, Any]]:
    """Read-only snapshot of all real jobs in UAT catalog using one fixed sync account.

    NEVER calls /api/v1/job/{insert|update|delete} and strictly enforces UAT-only host.
    Filters out QA test & junk entries.
    """
    from app.services.jobs.company_catalog import is_junk_job_record

    data = await _post_uat_json(
        "/api/v1/scoring-all",
        params={"page": 1, "row": 1500},
        payload={
            "text": (
                "Software Engineer Frontend Backend Fullstack Developer Data Analyst "
                "System Network IT Support QA Tester Marketing Sales HR Accounting Finance "
                "Admin Project Coordinator Designer Technician Manager"
            ),
            "account_id": "scan_resume_catalog_sync",
        },
        timeout_override=35.0,
    )
    payload = data.get("data")
    if not isinstance(payload, dict):
        return []
    raw_results = payload.get("results")
    if not isinstance(raw_results, list):
        return []

    cleaned: list[dict[str, Any]] = []
    for row in raw_results:
        if not isinstance(row, dict):
            continue
        job_id = str(row.get("Job ID") or "").strip()
        position = re.sub(r"\s+", " ", str(row.get("Position") or "")).strip()
        if is_junk_job_record(job_id, position):
            continue

        summary = row.get("Score Summary") or {}
        details_raw = row.get("Score Details") or {}
        categories = (
            [str(k).strip() for k in details_raw.keys()]
            if isinstance(details_raw, dict)
            else []
        )
        cleaned.append(
            {
                "job_id": job_id,
                "position": position,
                "full_score": float(summary.get("full_score") or 10.0),
                "categories": categories,
            }
        )
    return cleaned


def ocr_image_uat(
    image_bytes: bytes,
    filename: str = "page.png",
    content_type: str = "image/png",
    timeout_override: float | None = None,
) -> str:
    """Call UAT POST /api/v1/ocr synchronously with an image file and return extracted text.

    Strictly enforces UAT-only host allowlist and never reads or logs secrets.
    """
    settings = get_settings()
    if not settings.job_score_enabled:
        raise JobScoreUpstreamError("UAT Job Scoring integration is disabled")
    if not settings.job_score_api_key.strip():
        raise JobScoreUpstreamError("UAT Job Scoring API key is not configured")
    if not image_bytes:
        raise JobScoreUpstreamError("OCR image payload is empty")

    base_url = validate_uat_base_url(settings.job_score_base_url)
    target_url = f"{base_url}/api/v1/ocr"
    timeout = timeout_override or float(settings.job_score_timeout_seconds or 25.0)

    headers = {
        "apiKey": settings.job_score_api_key.strip(),
    }

    with httpx.Client(follow_redirects=False, timeout=timeout) as client:
        try:
            resp = client.post(
                target_url,
                headers=headers,
                files={"file": (filename, image_bytes, content_type)},
            )
        except httpx.TimeoutException as exc:
            raise JobScoreUpstreamError("UAT OCR service timed out") from exc
        except httpx.HTTPError as exc:
            raise JobScoreUpstreamError("UAT OCR service connection failed") from exc

    if resp.status_code in (401, 403):
        raise JobScoreUpstreamError("UAT OCR authentication rejected")
    if resp.status_code >= 400:
        raise JobScoreUpstreamError(f"UAT OCR service returned status {resp.status_code}")

    try:
        data = resp.json()
    except ValueError as exc:
        raise JobScoreUpstreamError("UAT OCR service returned invalid JSON") from exc

    if not isinstance(data, dict) or not data.get("status"):
        raise JobScoreUpstreamError("UAT OCR service reported unsuccessful status")

    payload = data.get("data")
    if not isinstance(payload, dict):
        raise JobScoreUpstreamError("Malformed UAT OCR response data")

    return str(payload.get("text") or "").strip()
