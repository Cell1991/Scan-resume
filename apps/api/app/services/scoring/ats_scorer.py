"""Deterministic skill matching, bilingual word-by-word comparison, and bullet impact scoring.

References:
- ESCO / O*NET canonical skill categorization (Hard vs Soft skills)
- Harvard Mignone Center for Career Success Action Verbs
- Google XYZ resume impact formula (quantified metrics detection)
- PyThaiNLP newmm tokenizer for Thai word-level comparison
"""

from collections import Counter
from dataclasses import dataclass
import re

from app.schemas.scan import KeywordComparisonItem, SkillGapResult


def score_to_grade(score: float) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "F"

try:
    from pythainlp.corpus import thai_stopwords
    from pythainlp.tokenize import word_tokenize as thai_word_tokenize

    _THAI_STOPWORDS: frozenset[str] = frozenset(thai_stopwords())
except Exception:  # pragma: no cover - safe fallback if pythainlp is absent
    thai_word_tokenize = None
    _THAI_STOPWORDS = frozenset()

# Canonical skill -> search aliases (lowercase)
HARD_SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python",),
    "TypeScript": ("typescript", "ts"),
    "JavaScript": ("javascript", "js", "ecmascript"),
    "React": ("react", "reactjs", "react.js"),
    "Next.js": ("next.js", "nextjs"),
    "Vue.js": ("vue", "vuejs", "vue.js"),
    "Angular": ("angular",),
    "Node.js": ("node.js", "nodejs"),
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Java": ("java",),
    "Go": ("golang", "go"),
    "C#": ("c#", ".net", "dotnet"),
    "C++": ("c++",),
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
    "Terraform": ("terraform",),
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
    "Pytest": ("pytest",),
    "Playwright": ("playwright",),
    "Figma": ("figma",),
    "Supabase": ("supabase",),
    "Power BI": ("power bi", "powerbi"),
    "Tableau": ("tableau",),
    "Excel": ("excel", "microsoft excel"),
    "SAP": ("sap",),
    "Jira": ("jira",),
    "SEO": ("seo",),
    "Data Analysis": ("data analysis", "data analytics", "วิเคราะห์ข้อมูล"),
}

SOFT_SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Communication": (
        "communication", "communicate", "presented", "presentation", "stakeholder",
        "documentation", "client", "การสื่อสาร", "สื่อสาร", "นำเสนอ",
    ),
    "Leadership": (
        "leadership", "led", "mentor", "mentored", "supervised", "spearheaded",
        "ภาวะผู้นำ", "นำทีม", "หัวหน้าทีม",
    ),
    "Teamwork": (
        "teamwork", "team player", "with team", "team member", "cross-functional",
        "group project", "code review", "การทำงานเป็นทีม", "ร่วมงานกับทีม", "ร่วมทีม", "ร่วมพัฒนา",
    ),
    "Collaboration": (
        "collaboration", "collaborate", "collaborated", "cross-functional",
        "coordinated", "ประสานงาน", "ทำงานร่วมกับ",
    ),
    "Problem Solving": (
        "problem solving", "problem-solving", "troubleshoot", "troubleshooting",
        "debug", "debugging", "resolved", "root cause", "แก้ปัญหา", "แก้ไขปัญหา",
    ),
    "Agile / Scrum": ("agile", "scrum", "kanban", "sprint", "stand-up", "jira"),
    "Ownership": ("ownership", "accountability", "end-to-end", "ความรับผิดชอบ"),
    "Time Management": ("time management", "prioritize", "deadline", "บริหารเวลา"),
    "Analytical Thinking": ("analytical", "analysis", "คิดวิเคราะห์", "วิเคราะห์"),
    "Negotiation": ("negotiation", "negotiate", "เจรจาต่อรอง"),
    "Presentation": ("presentation", "present", "presented", "นำเสนอ"),
    "Adaptability": ("adaptability", "adaptable", "fast learner", "ปรับตัว"),
}

STRONG_ACTION_VERBS = {
    "achieved", "architected", "automated", "built", "collaborated", "created",
    "delivered", "designed", "developed", "drove", "engineered", "established",
    "executed", "expanded", "implemented", "improved", "increased", "launched",
    "led", "managed", "migrated", "optimized", "orchestrated", "reduced",
    "refactored", "scaled", "spearheaded", "streamlined",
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

EN_STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "our", "that", "the", "their",
    "this", "to", "we", "will", "with", "you", "your", "able", "about", "all", "also",
    "any", "both", "but", "can", "etc", "good", "high", "job", "more", "must", "need",
    "new", "not", "one", "other", "role", "such", "than", "they", "use", "using",
    "well", "who", "work", "working", "years", "year", "experience", "experiences",
    "required", "requirements", "preferred", "plus", "strong", "skills", "skill",
    "looking", "candidate", "candidates", "responsibilities", "including", "build",
})

TH_DOMAIN_STOPWORDS: frozenset[str] = _THAI_STOPWORDS | frozenset({
    "งาน", "ตำแหน่ง", "คุณสมบัติ", "ประสบการณ์", "บริษัท", "องค์กร", "ทีม", "ด้าน",
    "ระดับ", "ความสามารถ", "ทักษะ", "ปี", "ขึ้นไป", "มีความรู้", "สามารถ", "ทำงาน",
    "รับผิดชอบ", "หน้าที่", "อื่น", "อื่นๆ", "เช่น", "หรือ", "และ", "ที่", "ใน", "ของ",
})

EN_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9.+#/-]{1,30}")
TH_RUN_RE = re.compile(r"[\u0e00-\u0e7f]{2,}")


@dataclass(frozen=True)
class BulletImpactAudit:
    score: int
    quantified_count: int
    strong_verb_count: int
    weak_phrase_count: int


# Links and e-mail addresses are contact details, not skills: "github.com/user" must not count as Git.
_URL_OR_EMAIL_RE = re.compile(
    r"https?://\S+"
    r"|www\.\S+"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    r"|\b(?:[\w-]+\.)+(?:com|org|co\.th|ac\.th|in\.th|me|dev|io|app)/\S*"
    r"|\b(?:[\w-]+\.)+(?:com|org|co\.th|ac\.th|in\.th)\b",
    re.IGNORECASE,
)

# Thai tone marks / thanthakhat / mai taikhu. OCR on small or blurry text drops them
# ("\u0e01\u0e32\u0e23\u0e2a\u0e37\u0e48\u0e2d\u0e2a\u0e32\u0e23" -> "\u0e01\u0e32\u0e23\u0e2a\u0e37\u0e2d\u0e2a\u0e32\u0e23"), so Thai aliases are matched with them ignored on both sides.
_THAI_TONE_RE = re.compile("[\u0e47-\u0e4c]")


def _strip_urls_and_emails(text: str) -> str:
    return _URL_OR_EMAIL_RE.sub(" ", text)


def _count_alias_occurrences(text_lower: str, aliases: tuple[str, ...]) -> int:
    text_lower = _strip_urls_and_emails(text_lower)
    thai_toneless: str | None = None
    total = 0
    for alias in aliases:
        if alias in ("c#", "c++", ".net"):
            total += len(re.findall(re.escape(alias), text_lower))
        elif any("\u0e00" <= ch <= "\u0e7f" for ch in alias):
            if thai_toneless is None:
                thai_toneless = _THAI_TONE_RE.sub("", text_lower)
            total += len(re.findall(re.escape(_THAI_TONE_RE.sub("", alias)), thai_toneless))
        else:
            total += len(re.findall(rf"(?<!\w){re.escape(alias)}(?!\w)", text_lower))
    return total


def _extract_canonical_counts(
    text: str,
    taxonomy: dict[str, tuple[str, ...]],
) -> dict[str, int]:
    lowered = text.lower()
    counts: dict[str, int] = {}
    for canonical, aliases in taxonomy.items():
        hits = _count_alias_occurrences(lowered, aliases)
        if hits > 0:
            counts[canonical] = hits
    return counts


def _normalize_en_token(token: str) -> str:
    cleaned = token.strip(".-_/")
    if len(cleaned) > 4 and cleaned.endswith("s") and not cleaned.endswith("ss"):
        return cleaned[:-1]
    return cleaned


def _tokenize_bilingual_keywords(text: str) -> Counter[str]:
    """Tokenize English and Thai text into meaningful normalized keyword counts."""
    counts: Counter[str] = Counter()
    lowered = text.lower()

    for raw_tok in EN_TOKEN_RE.findall(lowered):
        tok = _normalize_en_token(raw_tok)
        if len(tok) < 2 or tok.isdigit() or tok in EN_STOPWORDS:
            continue
        counts[tok] += 1

    for th_run in TH_RUN_RE.findall(text):
        if thai_word_tokenize is not None:
            tokens = thai_word_tokenize(th_run, engine="newmm", keep_whitespace=False)
        else:
            tokens = [th_run]
        for tok in tokens:
            tok = tok.strip()
            if len(tok) < 2 or tok in TH_DOMAIN_STOPWORDS:
                continue
            counts[tok] += 1

    return counts


def extract_all_resume_skills(text: str) -> list[str]:
    """Return sorted canonical skills found in resume text."""
    hard = _extract_canonical_counts(text, HARD_SKILL_ALIASES)
    soft = _extract_canonical_counts(text, SOFT_SKILL_ALIASES)
    return sorted(hard.keys() | soft.keys())


def get_skills_catalog() -> tuple[list[str], list[str]]:
    """Return sorted canonical Hard and Soft skill names for criteria setup UI."""
    return sorted(HARD_SKILL_ALIASES.keys()), sorted(SOFT_SKILL_ALIASES.keys())


def _match_single_skill_count(
    text_lower: str,
    skill_name: str,
    taxonomy: dict[str, tuple[str, ...]],
) -> int:
    """Match a canonical or custom skill name (supporting aliases if known)."""
    if skill_name in taxonomy:
        return _count_alias_occurrences(text_lower, taxonomy[skill_name])
    for canonical, aliases in taxonomy.items():
        if canonical.lower() == skill_name.lower() or skill_name.lower() in aliases:
            return _count_alias_occurrences(text_lower, aliases)
    return _count_alias_occurrences(text_lower, (skill_name.lower(),))


def match_explicit_criteria(
    resume_text: str,
    required_hard_skills: list[str],
    required_soft_skills: list[str],
) -> SkillGapResult:
    """Match resume directly against explicit Hard/Soft skill criteria lists (including custom skills)."""
    lowered = resume_text.lower()
    matched_hard: list[str] = []
    missing_hard: list[str] = []
    matched_soft: list[str] = []
    missing_soft: list[str] = []
    comparison: list[KeywordComparisonItem] = []

    for skill in dict.fromkeys(s.strip() for s in required_hard_skills if s.strip()):
        count = _match_single_skill_count(lowered, skill, HARD_SKILL_ALIASES)
        if count > 0:
            matched_hard.append(skill)
        else:
            missing_hard.append(skill)
        comparison.append(
            KeywordComparisonItem(
                keyword=skill,
                category="hard_skill",
                jd_count=1,
                resume_count=count,
                status="matched" if count > 0 else "missing",
            )
        )

    for skill in dict.fromkeys(s.strip() for s in required_soft_skills if s.strip()):
        count = _match_single_skill_count(lowered, skill, SOFT_SKILL_ALIASES)
        if count > 0:
            matched_soft.append(skill)
        else:
            missing_soft.append(skill)
        comparison.append(
            KeywordComparisonItem(
                keyword=skill,
                category="soft_skill",
                jd_count=1,
                resume_count=count,
                status="matched" if count > 0 else "missing",
            )
        )

    total = len(matched_hard) + len(missing_hard) + len(matched_soft) + len(missing_soft)
    matched_total = len(matched_hard) + len(matched_soft)
    score = round((matched_total / total) * 100, 1) if total > 0 else 0.0

    return SkillGapResult(
        match_score=score,
        grade=score_to_grade(score),  # type: ignore[arg-type]
        ats_passed=score >= 70,
        matched_hard_skills=matched_hard,
        missing_hard_skills=missing_hard,
        matched_soft_skills=matched_soft,
        missing_soft_skills=missing_soft,
        keyword_comparison=comparison,
        total_jd_keywords=total,
        matched_jd_keywords=matched_total,
    )


def evaluate_bullet_impact(bullets: list[str], raw_text: str) -> BulletImpactAudit:
    """Score Action Verbs and Google XYZ quantification across resume bullets."""
    if not bullets:
        # Fallback when PDF export stripped bullet glyphs: check action verbs & metrics in raw_text
        has_metrics = bool(METRIC_RE.search(raw_text))
        lowered_lines = [ln.strip().lower() for ln in raw_text.splitlines() if len(ln.strip()) >= 15]
        verb_hits = sum(
            1
            for ln in lowered_lines
            if (re.split(r"[\s,.:;]+", ln)[0] in STRONG_ACTION_VERBS)
        )
        base = 40 + (20 if has_metrics else 0) + min(20, verb_hits * 5)
        return BulletImpactAudit(
            score=min(100, base),
            quantified_count=1 if has_metrics else 0,
            strong_verb_count=verb_hits,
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


def _comparison_status(jd_count: int, resume_count: int) -> str:
    if resume_count <= 0:
        return "missing"
    if resume_count < jd_count:
        return "partial"
    return "matched"


def compute_ats_match(resume_text: str, job_description: str) -> SkillGapResult:
    """Compute Hard/Soft skill gap AND word-by-word keyword comparison."""
    jd_hard_counts = _extract_canonical_counts(job_description, HARD_SKILL_ALIASES)
    jd_soft_counts = _extract_canonical_counts(job_description, SOFT_SKILL_ALIASES)
    res_hard_counts = _extract_canonical_counts(resume_text, HARD_SKILL_ALIASES)
    res_soft_counts = _extract_canonical_counts(resume_text, SOFT_SKILL_ALIASES)

    jd_hard = set(jd_hard_counts.keys())
    jd_soft = set(jd_soft_counts.keys())
    res_hard = set(res_hard_counts.keys())
    res_soft = set(res_soft_counts.keys())

    matched_hard = sorted(jd_hard & res_hard)
    missing_hard = sorted(jd_hard - res_hard)
    matched_soft = sorted(jd_soft & res_soft)
    missing_soft = sorted(jd_soft - res_soft)

    # Track tokens already covered by canonical skills to prevent duplicate rows
    covered_tokens: set[str] = set()
    for skill_name in jd_hard | jd_soft:
        covered_tokens.add(skill_name.lower())
        aliases = HARD_SKILL_ALIASES.get(skill_name) or SOFT_SKILL_ALIASES.get(skill_name) or ()
        for alias in aliases:
            for part in re.split(r"[\s/]+", alias.lower()):
                if part:
                    covered_tokens.add(_normalize_en_token(part))

    comparison_items: list[KeywordComparisonItem] = []

    for skill in sorted(jd_hard):
        jd_c = jd_hard_counts[skill]
        res_c = res_hard_counts.get(skill, 0)
        comparison_items.append(
            KeywordComparisonItem(
                keyword=skill,
                category="hard_skill",
                jd_count=jd_c,
                resume_count=res_c,
                status=_comparison_status(jd_c, res_c),
            )
        )

    for skill in sorted(jd_soft):
        jd_c = jd_soft_counts[skill]
        res_c = res_soft_counts.get(skill, 0)
        comparison_items.append(
            KeywordComparisonItem(
                keyword=skill,
                category="soft_skill",
                jd_count=jd_c,
                resume_count=res_c,
                status=_comparison_status(jd_c, res_c),
            )
        )

    # Word-by-word bilingual comparison for general JD keywords outside canonical skills
    jd_word_counts = _tokenize_bilingual_keywords(job_description)
    res_word_counts = _tokenize_bilingual_keywords(resume_text)

    general_items: list[KeywordComparisonItem] = []
    for tok, jd_c in jd_word_counts.most_common():
        if tok in covered_tokens:
            continue
        res_c = res_word_counts.get(tok, 0)
        general_items.append(
            KeywordComparisonItem(
                keyword=tok,
                category="keyword",
                jd_count=jd_c,
                resume_count=res_c,
                status=_comparison_status(jd_c, res_c),
            )
        )

    # Prioritize missing/partial skills first, then top general keywords (cap total at 40)
    status_order = {"missing": 0, "partial": 1, "matched": 2}
    comparison_items.sort(key=lambda item: (status_order[item.status], -item.jd_count, item.keyword))
    general_items.sort(key=lambda item: (-item.jd_count, status_order[item.status], item.keyword))

    remaining_slots = max(0, 40 - len(comparison_items))
    full_comparison = comparison_items + general_items[:remaining_slots]

    total_jd_skills = len(jd_hard) + len(jd_soft)
    matched_jd_skills = len(matched_hard) + len(matched_soft)

    total_general = len(general_items)
    matched_general = sum(1 for g in general_items if g.resume_count > 0)

    if total_jd_skills > 0 and total_general > 0:
        skill_ratio = matched_jd_skills / total_jd_skills
        word_ratio = matched_general / total_general
        score = round((0.75 * skill_ratio + 0.25 * word_ratio) * 100, 1)
    elif total_jd_skills > 0:
        score = round((matched_jd_skills / total_jd_skills) * 100, 1)
    elif total_general > 0:
        score = round((matched_general / total_general) * 100, 1)
    else:
        score = 0.0

    return SkillGapResult(
        match_score=score,
        grade=score_to_grade(score),  # type: ignore[arg-type]
        ats_passed=score >= 70,
        matched_hard_skills=matched_hard,
        missing_hard_skills=missing_hard,
        matched_soft_skills=matched_soft,
        missing_soft_skills=missing_soft,
        keyword_comparison=full_comparison,
        total_jd_keywords=len(full_comparison),
        matched_jd_keywords=sum(1 for i in full_comparison if i.resume_count > 0),
    )
