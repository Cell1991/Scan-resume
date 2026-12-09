from typing import Literal
from pydantic import BaseModel


class AtsLayoutCheck(BaseModel):
    is_ats_friendly: bool
    page_count: int
    warnings: list[str]


class ParsedResume(BaseModel):
    raw_text: str
    ats_check: AtsLayoutCheck


class MatchRequest(BaseModel):
    resume_text: str
    job_description: str


class SkillGapResult(BaseModel):
    match_score: float
    grade: Literal["A", "B", "C", "D", "F"]
    ats_passed: bool
    matched_hard_skills: list[str]
    missing_hard_skills: list[str]
    matched_soft_skills: list[str]
    missing_soft_skills: list[str]


class ActionVerbSuggestion(BaseModel):
    original: str
    suggestion: str


class CritiqueResult(BaseModel):
    weak_action_verbs: list[ActionVerbSuggestion]
    quantification_tips: list[str]
    hr_strengths: list[str]
    hr_weaknesses: list[str]
