from fastapi import APIRouter

from app.schemas.scan import MatchRequest, SkillGapResult
from app.services.scoring.ats_scorer import compute_ats_match

router = APIRouter()


@router.post("/match", response_model=SkillGapResult)
async def match_resume(payload: MatchRequest) -> SkillGapResult:
    return compute_ats_match(
        resume_text=payload.resume_text,
        job_description=payload.job_description,
    )
