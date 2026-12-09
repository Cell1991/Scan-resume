"""Deterministic skill matching, normalization, and bullet impact scoring.

References:
- ESCO / O*NET canonical skill categorization (Hard vs Soft skills)
- Harvard Mignone Center for Career Success Action Verbs
- Google XYZ resume impact formula (quantified metrics detection)
"""

import re
from dataclasses import dataclass

from app.schemas.scan import SkillGapResult

# Canonical skill -> search aliases (lowercase)
HARD_SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python",),
    "TypeScript": ("typescript", "ts"),
    "JavaScript": ("javascript", "js", "ecmascript"),
    "React": ("react", "reactjs", "react.js"),
    "Next.js": ("next.js", "nextjs"),
    "Vue.js": ("vue", "vuejs", "vue.js"),
    "Node.js": ("node.js", "nodejs"),
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Java": ("java",),
    "Go": ("golang", "go"),
    "C#": ("c#", ".net", "dotnet"),
    "SQL": ("sql",),
    "PostgreSQL": ("postgresql", "postgres"),
    "MySQL": ("mysql",),
    "MongoDB": ("mongodb", "mongo"),
    "Redis": ("redis",),
    "Docker": ("docker",),
    "Kubernetes": ("kubernetes", "k8s"),
    "AWS": ("aws", "amazon web services"),
    "GCP": ("gcp", "google cloud"),
    "Azure": ("azure",),
    "Git": ("git", "github", "gitlab"),
    "CI/CD": ("ci/cd", "github actions", "gitlab ci", "jenkins"),
    "Tailwind CSS": ("tailwind", "tailwindcss"),
    "HTML/CSS": ("html", "css", "html5", "css3"),
    "REST API": ("rest", "restful", "rest api"),
    "GraphQL": ("graphql",),
    "Linux": ("linux", "ubuntu"),
    "PyTorch": ("pytorch",),
    "TensorFlow": ("tensorflow",),
    "Machine Learning": ("machine learning", "ml"),
    "NLP": ("nlp", "natural language processing"),
    "Figma": ("figma",),
    "Supabase": ("supabase",),
}

SOFT_SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Communication": ("communication", "communicate", "การสื่อสาร", "สื่อสาร"),
    "Leadership": ("leadership", "led", "mentor", "ภาวะผู้นำ", "นำทีม"),
    "Teamwork": ("teamwork", "team player", "การทำงานเป็นทีม", "ร่วมงานกับทีม"),
    "Collaboration": ("collaboration", "collaborate", "cross-functional", "ประสานงาน"),
    "Problem Solving": ("problem solving", "problem-solving", "troubleshoot", "แก้ปัญหา"),
    "Agile / Scrum": ("agile", "scrum", "kanban"),
    "Ownership": ("ownership", "accountability", "ความรับผิดชอบ"),
    "Time Management": ("time management", "prioritize", "บริหารเวลา"),
    "Analytical Thinking": ("analytical", "analysis", "วิเคราะห์"),
}

STRONG_ACTION_VERBS = {
    "achieved", "architected", "automated", "built", "collaborated", "created",
    "delivered", "designed", "developed", "drove", "engineered", "established",
    "executed", "expanded", "implemented", "improved", "increased", "launched",
    "led", "managed", "migrated", "optimized", "orchestrated", "reduced",
    "refactored", "scaled", "spearheaded", "streamlined",
    # Thai strong verbs
    "พัฒนา", "ออกแบบ", "ปรับปรุง", "ลด", "เพิ่ม", "สร้าง", "วางโครงสร้าง", "บริหาร", "นำทีม",
}

WEAK_ACTION_PHRASES = (
    "responsible for", "helped with", "worked on", "assisted with", "duties included",
    "รับผิดชอบ", "ช่วยทำ", "มีหน้าที่",
)

METRIC_RE = re.compile(
    r"(?:\d+(?:[.,]\d+)?\s*(?:%|x|เท่า|ล้าน|แสน|หมื่น|พัน|k|m|b|ms|s|hrs?|hours?|days?|users?|requests?)\b|\$\s*\d+|\b\d{2,}\+)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BulletImpactAudit:
    score: int
    quantified_count: int
    strong_verb_count: int
    weak_phrase_count: int


def _extract_canonical_skills(
    text: str,
    taxonomy: dict[str, tuple[str, ...]],
) -> set[str]:
    lowered = text.lower()
    found: set[str] = set()
    for canonical, aliases in taxonomy.items():
        for alias in aliases:
            if alias in ("c#", ".net"):
                if alias in lowered:
                    found.add(canonical)
                    break
            elif any("\u0e00" <= ch <= "\u0e7f" for ch in alias):
                if alias in lowered:
                    found.add(canonical)
                    break
            else:
                if re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", lowered):
                    found.add(canonical)
                    break
    return found


def extract_all_resume_skills(text: str) -> list[str]:
    """Return sorted canonical skills found in resume text."""
    hard = _extract_canonical_skills(text, HARD_SKILL_ALIASES)
    soft = _extract_canonical_skills(text, SOFT_SKILL_ALIASES)
    return sorted(hard | soft)


def evaluate_bullet_impact(bullets: list[str], raw_text: str) -> BulletImpactAudit:
    """Score Action Verbs and Google XYZ quantification across resume bullets."""
    if not bullets:
        has_metrics = bool(METRIC_RE.search(raw_text))
        return BulletImpactAudit(
            score=55 if has_metrics else 35,
            quantified_count=1 if has_metrics else 0,
            strong_verb_count=0,
            weak_phrase_count=0,
        )

    quantified = 0
    strong_verbs = 0
    weak_phrases = 0

    for bullet in bullets:
        lowered = bullet.lower().strip()
        if METRIC_RE.search(bullet):
            quantified += 1
        first_word = re.split(r"[\s,.:;]+", lowered)[0] if lowered else ""
        if first_word in STRONG_ACTION_VERBS or any(
            lowered.startswith(v) for v in STRONG_ACTION_VERBS if "\u0e00" <= v[0] <= "\u0e7f"
        ):
            strong_verbs += 1
        if any(phrase in lowered for phrase in WEAK_ACTION_PHRASES):
            weak_phrases += 1

    total = len(bullets)
    quant_ratio = quantified / total
    verb_ratio = strong_verbs / total
    penalty = min(20, weak_phrases * 8)

    raw_score = 40 + round(quant_ratio * 35) + round(verb_ratio * 25) - penalty
    return BulletImpactAudit(
        score=max(0, min(100, raw_score)),
        quantified_count=quantified,
        strong_verb_count=strong_verbs,
        weak_phrase_count=weak_phrases,
    )


def compute_ats_match(resume_text: str, job_description: str) -> SkillGapResult:
    """Compute canonical Hard/Soft skill match against a Job Description."""
    jd_hard = _extract_canonical_skills(job_description, HARD_SKILL_ALIASES)
    jd_soft = _extract_canonical_skills(job_description, SOFT_SKILL_ALIASES)
    res_hard = _extract_canonical_skills(resume_text, HARD_SKILL_ALIASES)
    res_soft = _extract_canonical_skills(resume_text, SOFT_SKILL_ALIASES)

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
