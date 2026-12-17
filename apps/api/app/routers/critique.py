from fastapi import APIRouter

from app.schemas.scan import CritiqueResult, MatchRequest
from app.services.scoring.llm_client import generate_hr_critique

router = APIRouter()


@router.post("/critique", response_model=CritiqueResult)
async def critique_resume(payload: MatchRequest) -> CritiqueResult:
    return await generate_hr_critique(
        resume_text=payload.resume_text,
        job_description=payload.job_description,
    )
