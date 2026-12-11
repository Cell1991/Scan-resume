"""Company job criteria catalog endpoints backed by local SQLite mirror of UAT jobs.

Strictly read-only toward UAT: syncing pulls real job titles & categories once
into local SQLite; all HR edits, additions, and deletions happen locally only.
"""

from __future__ import annotations

import time
from fastapi import APIRouter, HTTPException, Query

from app.core.config import get_settings
from app.schemas.scan import (
    CompanyCatalogSyncResponse,
    CompanyCriteriaListResponse,
    CompanyCriteriaProfile,
    CompanyCriteriaUpsertRequest,
)
from app.services.company_catalog import (
    delete_company_profile,
    get_catalog_stats,
    list_company_profiles,
    save_company_profile,
    upsert_uat_jobs_snapshot,
)
from app.services.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    fetch_all_uat_jobs_readonly,
)

router = APIRouter()


@router.get("/criteria", response_model=CompanyCriteriaListResponse)
async def get_criteria_catalog(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=600, ge=1, le=1000),
) -> CompanyCriteriaListResponse:
    """List real company job criteria from local SQLite mirror (auto-syncs once if empty)."""
    stats = get_catalog_stats()
    if stats["count"] == 0 and get_settings().job_score_enabled:
        try:
            uat_jobs = await fetch_all_uat_jobs_readonly()
            if uat_jobs:
                upsert_uat_jobs_snapshot(uat_jobs)
                stats = get_catalog_stats()
        except (JobScoreSecurityError, JobScoreUpstreamError):
            pass

    profiles = list_company_profiles(q=q, limit=limit)
    return CompanyCriteriaListResponse(
        count=stats["count"],
        uat_raw_total=stats["uat_raw_total"],
        last_synced_at=stats["last_synced_at"],
        profiles=[CompanyCriteriaProfile(**p) for p in profiles],
    )


@router.post("/criteria/sync", response_model=CompanyCatalogSyncResponse)
async def sync_criteria_from_uat() -> CompanyCatalogSyncResponse:
    """Read-only sync of real company jobs from UAT into local SQLite (preserves local edits)."""
    try:
        uat_jobs = await fetch_all_uat_jobs_readonly()
    except (JobScoreSecurityError, JobScoreUpstreamError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"ไม่สามารถซิงก์ตำแหน่งงานจากระบบ UAT ได้ ({exc})",
        ) from exc

    if not uat_jobs:
        raise HTTPException(status_code=502, detail="ไม่พบตำแหน่งงานจากระบบ UAT")

    result = upsert_uat_jobs_snapshot(uat_jobs)
    return CompanyCatalogSyncResponse(**result)


@router.post("/criteria", response_model=CompanyCriteriaProfile, status_code=201)
def create_local_criteria(
    payload: CompanyCriteriaUpsertRequest,
) -> CompanyCriteriaProfile:
    title = payload.jobTitle.strip()
    if not title:
        raise HTTPException(status_code=400, detail="กรุณาระบุชื่อตำแหน่งงาน")
    pid = payload.id or f"custom-{int(time.time() * 1000)}"
    saved = save_company_profile(
        pid,
        job_title=title,
        category=payload.category,
        hard_skills=payload.hardSkills,
        must_have_skills=payload.mustHaveSkills,
        soft_skills=payload.softSkills,
        min_experience_years=payload.minExperienceYears,
    )
    return CompanyCriteriaProfile(**saved)


@router.put("/criteria/{profile_id}", response_model=CompanyCriteriaProfile)
def update_local_criteria(
    profile_id: str,
    payload: CompanyCriteriaUpsertRequest,
) -> CompanyCriteriaProfile:
    title = payload.jobTitle.strip()
    if not title:
        raise HTTPException(status_code=400, detail="กรุณาระบุชื่อตำแหน่งงาน")
    saved = save_company_profile(
        profile_id,
        job_title=title,
        category=payload.category,
        hard_skills=payload.hardSkills,
        must_have_skills=payload.mustHaveSkills,
        soft_skills=payload.softSkills,
        min_experience_years=payload.minExperienceYears,
    )
    return CompanyCriteriaProfile(**saved)


@router.delete("/criteria/{profile_id}")
def remove_local_criteria(profile_id: str) -> dict[str, bool]:
    deleted = delete_company_profile(profile_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ไม่พบตำแหน่งงานที่ต้องการลบ")
    return {"deleted": True}
