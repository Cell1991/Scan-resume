"""Company job criteria catalog endpoints backed by MongoDB."""

from __future__ import annotations

import time
from fastapi import APIRouter, HTTPException, Query

from app.schemas.scan import (
    CompanyCriteriaListResponse,
    CompanyCriteriaProfile,
    CompanyCriteriaUpsertRequest,
)
from app.services.jobs.company_catalog import (
    delete_company_profile,
    get_catalog_stats,
    list_company_profiles,
    save_company_profile,
)

router = APIRouter()


@router.get("/criteria", response_model=CompanyCriteriaListResponse)
async def get_criteria_catalog(
    q: str = Query(default="", max_length=100),
    limit: int = Query(default=600, ge=1, le=1000),
) -> CompanyCriteriaListResponse:
    """List company job criteria stored in MongoDB."""
    stats = get_catalog_stats()
    profiles = list_company_profiles(q=q, limit=limit)
    return CompanyCriteriaListResponse(
        count=stats["count"],
        uat_raw_total=stats["uat_raw_total"],
        last_synced_at=stats["last_synced_at"],
        profiles=[CompanyCriteriaProfile(**p) for p in profiles],
    )


def _upsert_local_criteria(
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


@router.post("/criteria", response_model=CompanyCriteriaProfile, status_code=201)
def create_local_criteria(
    payload: CompanyCriteriaUpsertRequest,
) -> CompanyCriteriaProfile:
    pid = payload.id or f"custom-{int(time.time() * 1000)}"
    return _upsert_local_criteria(pid, payload)


@router.put("/criteria/{profile_id}", response_model=CompanyCriteriaProfile)
def update_local_criteria(
    profile_id: str,
    payload: CompanyCriteriaUpsertRequest,
) -> CompanyCriteriaProfile:
    return _upsert_local_criteria(profile_id, payload)


@router.delete("/criteria/{profile_id}")
def remove_local_criteria(profile_id: str) -> dict[str, bool]:
    deleted = delete_company_profile(profile_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ไม่พบตำแหน่งงานที่ต้องการลบ")
    return {"deleted": True}
