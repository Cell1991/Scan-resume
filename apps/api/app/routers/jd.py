"""SSRF-safe Job Description URL extractor (Teal-style JD import)."""

from html import unescape
import ipaddress
import re
import socket
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
import httpx

from app.schemas.scan import (
    JdEntityDetail,
    JdExtractRequest,
    JdExtractResponse,
    JdTextExtractRequest,
    JdTextExtractResponse,
)
from app.services.scoring.ats_scorer import (
    HARD_SKILL_ALIASES,
    SOFT_SKILL_ALIASES,
    _extract_canonical_counts,
)
from app.services.jobs.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    extract_jd_entities_uat,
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


_EXP_YEARS_RE = re.compile(
    r"(?:ประสบการณ์\s*(?:อย่างน้อย|ขั้นต่ำ|มากกว่า)?\s*(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?|ปี))",
    re.IGNORECASE,
)


def _extract_min_years(text: str) -> float:
    for m in _EXP_YEARS_RE.finditer(text):
        raw_val = m.group(1) or m.group(2)
        if raw_val:
            try:
                val = float(raw_val)
                if 0.5 <= val <= 15:
                    return val
            except ValueError:
                pass
    return 0.0


@router.post("/jd/extract-text", response_model=JdTextExtractResponse)
async def extract_jd_from_text(payload: JdTextExtractRequest) -> JdTextExtractResponse:
    """Extract structured job position, weighted Must-Have/Nice-to-Have skills, and min experience from pasted JD text."""
    raw_text = payload.text.strip()
    if len(raw_text) < 10:
        raise HTTPException(status_code=400, detail="กรุณาวางข้อความประกาศรับสมัครงานให้ยาวกว่านี้")

    local_hard = sorted(_extract_canonical_counts(raw_text, HARD_SKILL_ALIASES).keys())
    local_soft = sorted(_extract_canonical_counts(raw_text, SOFT_SKILL_ALIASES).keys())
    min_exp = _extract_min_years(raw_text)

    try:
        uat_data = await extract_jd_entities_uat(raw_text)
        position = str(uat_data.get("position") or "").strip()
        raw_details = uat_data.get("detail") or []
        details: list[JdEntityDetail] = []
        must_skills: list[str] = []
        all_hard: list[str] = list(local_hard)
        all_soft: list[str] = list(local_soft)

        for entry in raw_details:
            if not isinstance(entry, dict):
                continue
            ent = str(entry.get("entity") or "").strip()
            descs = [str(d).strip() for d in (entry.get("entity_description") or []) if str(d).strip()]
            weight = int(entry.get("weight") or 3)
            details.append(JdEntityDetail(entity=ent, entity_description=descs, weight=weight))

            ent_low = ent.lower()
            if "experience" in ent_low or "ประสบการณ์" in ent_low:
                for d in descs:
                    yr = _extract_min_years(d)
                    if yr > min_exp:
                        min_exp = yr
                continue
            if "education" in ent_low or "การศึกษา" in ent_low:
                continue

            if "soft" in ent_low:
                for d in descs:
                    if len(d) <= 45 and not any(s.lower() == d.lower() for s in all_soft):
                        all_soft.append(d)
                continue

            # Skills / tools / domain / language items from UAT AI (works for both IT & non-IT roles!)
            for d in descs:
                # If a description matches canonical skills, extract them; otherwise keep short phrases (<= 45 chars)
                canon = sorted(_extract_canonical_counts(d, HARD_SKILL_ALIASES).keys())
                items_to_add = canon if canon else ([d] if len(d) <= 45 else [])
                for sk in items_to_add:
                    if not any(s.lower() == sk.lower() for s in all_hard):
                        all_hard.append(sk)
                    if weight >= 4 and not any(s.lower() == sk.lower() for s in must_skills):
                        must_skills.append(sk)

        if not must_skills:
            must_skills = all_hard[:4]

        return JdTextExtractResponse(
            source="uat_ai",
            position=position,
            extracted_hard_skills=all_hard[:20],
            must_have_skills=must_skills[:10],
            extracted_soft_skills=all_soft[:12],
            min_experience_years=min_exp,
            details=details,
        )
    except (JobScoreSecurityError, JobScoreUpstreamError):
        return JdTextExtractResponse(
            source="local",
            position="",
            extracted_hard_skills=local_hard,
            must_have_skills=local_hard[:4],
            extracted_soft_skills=local_soft,
            min_experience_years=min_exp,
            details=[],
        )
