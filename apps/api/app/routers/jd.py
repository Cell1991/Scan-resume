"""SSRF-safe Job Description URL extractor (Teal-style JD import)."""

from html import unescape
import ipaddress
import re
import socket
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
import httpx

from app.schemas.scan import JdExtractRequest, JdExtractResponse
from app.services.ats_scorer import (
    HARD_SKILL_ALIASES,
    SOFT_SKILL_ALIASES,
    _extract_canonical_counts,
)

router = APIRouter()

SCRIPT_STYLE_RE = re.compile(r"<(?:script|style|noscript|svg)[^>]*>.*?</(?:script|style|noscript|svg)>", re.IGNORECASE | re.DOTALL)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")


def _validate_public_http_url(raw_url: str) -> str:
    parsed = urlparse(raw_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(status_code=400, detail="URL ต้องขึ้นต้นด้วย http:// หรือ https://")

    hostname = parsed.hostname.lower()
    if hostname in ("localhost", "127.0.0.1", "::1"):
        raise HTTPException(status_code=400, detail="ไม่อนุญาตให้ดึงข้อมูลจาก localhost หรือเครือข่ายภายใน")

    try:
        resolved_ips = {info[4][0] for info in socket.getaddrinfo(hostname, None)}
    except socket.gaierror as exc:
        raise HTTPException(status_code=400, detail="ไม่พบโดเมนปลายทางของ URL ที่ระบุ") from exc

    for ip_str in resolved_ips:
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            raise HTTPException(status_code=400, detail="ไม่อนุญาตให้ดึงข้อมูลจาก IP เครือข่ายภายใน")

    return raw_url.strip()


def extract_clean_text_from_html(html: str) -> tuple[str, str]:
    title_match = TITLE_RE.search(html)
    title = unescape(TAG_RE.sub("", title_match.group(1))).strip() if title_match else ""
    without_scripts = SCRIPT_STYLE_RE.sub(" ", html)
    plain = unescape(TAG_RE.sub("\n", without_scripts))
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in plain.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    return title, cleaned


@router.post("/jd/extract", response_model=JdExtractResponse)
async def extract_jd_from_url(payload: JdExtractRequest) -> JdExtractResponse:
    safe_url = _validate_public_http_url(payload.url)

    try:
        async with httpx.AsyncClient(
            timeout=10.0,
            follow_redirects=False,
            headers={"User-Agent": "ScanResumeBot/1.0 (+https://github.com/Cell1991/Scan-resume)"},
        ) as client:
            resp = await client.get(safe_url)
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"ไม่สามารถดึงข้อมูลจาก URL ได้: {exc}",
        ) from exc

    title, raw_text = extract_clean_text_from_html(resp.text)
    if not raw_text:
        raise HTTPException(status_code=422, detail="ไม่พบข้อความประกาศรับสมัครงานในหน้าเว็บนี้")

    hard = sorted(_extract_canonical_counts(raw_text, HARD_SKILL_ALIASES).keys())
    soft = sorted(_extract_canonical_counts(raw_text, SOFT_SKILL_ALIASES).keys())

    return JdExtractResponse(
        url=safe_url,
        title=title,
        raw_text=raw_text[:15000],
        extracted_hard_skills=hard,
        extracted_soft_skills=soft,
    )
