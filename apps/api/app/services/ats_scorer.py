import re

from app.schemas.scan import SkillGapResult

COMMON_HARD_SKILLS = {
    "python", "typescript", "javascript", "react", "next.js", "fastapi",
    "sql", "postgresql", "docker", "aws", "git", "node.js", "tailwind",
}
COMMON_SOFT_SKILLS = {
    "communication", "leadership", "teamwork", "problem solving",
    "agile", "collaboration", "ownership",
}


def _extract_skills(text: str, vocabulary: set[str]) -> set[str]:
    lowered = text.lower()
    return {
        skill
        for skill in vocabulary
        if re.search(rf"(?<!\w){re.escape(skill)}(?!\w)", lowered)
    }


def compute_ats_match(resume_text: str, job_description: str) -> SkillGapResult:
    """Baseline keyword matching; extend with embeddings/pgvector in Phase 2."""
    jd_hard = _extract_skills(job_description, COMMON_HARD_SKILLS)
    jd_soft = _extract_skills(job_description, COMMON_SOFT_SKILLS)
    res_hard = _extract_skills(resume_text, COMMON_HARD_SKILLS)
    res_soft = _extract_skills(resume_text, COMMON_SOFT_SKILLS)

    matched_hard = sorted(jd_hard & res_hard)
    missing_hard = sorted(jd_hard - res_hard)
    matched_soft = sorted(jd_soft & res_soft)
    missing_soft = sorted(jd_soft - res_soft)

    total_jd = len(jd_hard) + len(jd_soft)
    total_matched = len(matched_hard) + len(matched_soft)
    score = round((total_matched / total_jd) * 100, 1) if total_jd > 0 else 0.0

    if score >= 85:
        grade = "A"
    elif score >= 70:
        grade = "B"
    elif score >= 55:
        grade = "C"
    elif score >= 40:
        grade = "D"
    else:
        grade = "F"

    return SkillGapResult(
        match_score=score,
        grade=grade,
        ats_passed=score >= 70,
        matched_hard_skills=matched_hard,
        missing_hard_skills=missing_hard,
        matched_soft_skills=matched_soft,
        missing_soft_skills=missing_soft,
    )
