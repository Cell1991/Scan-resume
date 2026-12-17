"""Pure-local job recommendation engine with 100% score parity against `/api/scan/reevaluate`."""

from __future__ import annotations

from app.schemas.scan import RecommendedJobItem
from app.services.scoring.ats_scorer import (
    HARD_SKILL_ALIASES,
    SOFT_SKILL_ALIASES,
    _match_single_skill_count,
    evaluate_bullet_impact,
)
from app.services.jobs.company_catalog import (
    _TOKEN_RE,
    _title_base_key,
    list_company_profiles,
)
from app.services.scoring.hr_analyzer import extract_candidate_profile
from app.services.scoring.scan_scorer import apply_experience_penalty, compute_criteria_keyword_score
from app.services.extraction.section_parser import extract_bullets, extract_contact_info, segment_sections

_GENERIC_OFFICE_SKILLS: frozenset[str] = frozenset({"excel", "microsoft office"})
_GENERIC_TITLE_TOKENS: frozenset[str] = frozenset(
    {
        # Common English stop words & generic seniority/employment words
        "and", "for", "the", "with", "from", "into", "over", "under", "per",
        "all", "new", "are", "our", "your", "job", "work", "team", "head",
        "lead", "chief", "vice", "deputy", "group", "unit", "dept", "department",
        "division", "section", "branch", "office", "center", "centre", "company",
        "corp", "ltd", "inc", "bangkok", "thailand", "bts", "mrt", "developer",
        "engineer", "officer", "specialist", "staff", "senior", "junior", "mid",
        "manager", "leader", "supervisor", "coordinator", "executive", "assistant",
        "associate", "intern", "trainee", "graduate", "graduates", "grad", "grads",
        "welcome", "level", "full", "time", "part", "contract", "permanent", "urgent",
        # Thai generic & stop words
        "และ", "หรือ", "ของ", "ใน", "ที่", "งาน", "ฝ่าย", "แผนก", "ส่วน",
        "ทีม", "กลุ่ม", "บริษัท", "จำกัด", "กรุงเทพ", "ระดับ", "เจ้าหน้าที่",
        "พนักงาน", "หัวหน้า", "ผู้ช่วย", "ผู้จัดการ", "ประจำ", "สาขา", "เขต",
        "ด่วน", "เงินเดือน", "ยินดีรับนักศึกษาจบใหม่", "นักศึกษาจบใหม่", "จบใหม่",
    }
)


def recommend_jobs_exact_criteria(
    resume_text: str,
    *,
    limit: int = 4,
    exclude_title: str = "",
) -> tuple[list[RecommendedJobItem], int]:
    """Score all synced company jobs locally (< 20ms) with the exact 0%-ATS criteria formula.

    Separates genuine domain/multi-skill matches from generic 1-skill office fallbacks,
    deduplicates role families, and returns items strictly descending by `final_score`.
    """
    profiles = list_company_profiles(limit=2000)
    if not profiles:
        return [], 0

    lowered = resume_text.lower()
    resume_tokens = set(_TOKEN_RE.findall(lowered))

    sections, _, _ = segment_sections(resume_text)
    bullets = extract_bullets(sections, resume_text)
    bullet_audit = evaluate_bullet_impact(bullets, resume_text)
    cand_profile = extract_candidate_profile(
        raw_text=resume_text,
        sections=sections,
        contact=extract_contact_info(resume_text),
    )
    exp_years = cand_profile.experience_months / 12.0

    hard_hit_cache: dict[str, bool] = {}
    soft_hit_cache: dict[str, bool] = {}

    def _has_skill(skill: str, aliases: dict[str, list[str]], cache: dict[str, bool]) -> bool:
        key = skill.lower()
        cached = cache.get(key)
        if cached is not None:
            return cached
        hit = _match_single_skill_count(lowered, skill, aliases) > 0
        cache[key] = hit
        return hit

    exclude_clean = exclude_title.strip()
    exclude_low = exclude_clean.lower()
    exclude_base = _title_base_key(exclude_clean) if exclude_clean else ""
    excluded_prof = next(
        (p for p in profiles if str(p.get("jobTitle") or "").strip().lower() == exclude_low),
        None,
    )
    excluded_must_low = (
        {
            s.strip().lower()
            for s in (excluded_prof.get("mustHaveSkills") or [])
            if str(s).strip()
        }
        if excluded_prof
        else set()
    )

    # Tuple shape: (final_score, meets_exp, must_ratio, specialized_hard_hits, -min_exp, item)
    RankRow = tuple[float, int, float, int, float, RecommendedJobItem]
    specialized_by_base: dict[str, RankRow] = {}
    fallback_by_base: dict[str, RankRow] = {}

    for prof in profiles:
        pos_clean = str(prof.get("jobTitle") or "").strip()
        if not pos_clean or (exclude_low and pos_clean.lower() == exclude_low):
            continue

        hard = [s.strip() for s in (prof.get("hardSkills") or []) if str(s).strip()]
        hard_lower = {s.lower() for s in hard}
        raw_must = [s.strip() for s in (prof.get("mustHaveSkills") or []) if str(s).strip()]
        must = list(dict.fromkeys(s for s in raw_must if s.lower() in hard_lower))
        explicit_soft = list(
            dict.fromkeys(s.strip() for s in (prof.get("softSkills") or []) if str(s).strip())
        )
        merged_hard = list(dict.fromkeys([*must, *hard]))
        if not merged_hard and not explicit_soft:
            continue

        matched_hard = [s for s in merged_hard if _has_skill(s, HARD_SKILL_ALIASES, hard_hit_cache)]
        matched_soft = [s for s in explicit_soft if _has_skill(s, SOFT_SKILL_ALIASES, soft_hit_cache)]
        matched_all = list(dict.fromkeys([*matched_hard, *matched_soft]))

        title_tokens = {
            tok
            for tok in _TOKEN_RE.findall(pos_clean.lower())
            if len(tok) >= 3 and tok not in _GENERIC_TITLE_TOKENS
        }
        title_hits = len(title_tokens & resume_tokens)
        if not matched_all and title_hits == 0:
            continue

        matched_lower = {s.lower() for s in matched_all}
        base_key = _title_base_key(pos_clean)
        if exclude_base and base_key == exclude_base:
            extra_matched_must = {
                s.lower() for s in must if s.lower() in matched_lower
            } - excluded_must_low
            if not extra_matched_must:
                continue

        total_keywords = len(merged_hard) + len(explicit_soft)
        raw_match = (len(matched_all) / total_keywords) * 100.0 if total_keywords > 0 else 0.0
        keyword_score, must_hits, must_ratio = compute_criteria_keyword_score(
            must_have_skills=must,
            merged_hard=merged_hard,
            explicit_soft=explicit_soft,
            matched_skills=matched_all,
            total_keywords=total_keywords,
            fallback_match_score=raw_match,
        )
        must_summary = (
            f"ตรงทักษะหลัก {must_hits}/{len(must)}"
            if must and total_keywords > 0
            else f"ตรงทักษะ {len(matched_all)} รายการ"
        )

        min_exp = float(prof.get("minExperienceYears") or 0.0)
        meets_exp = 1 if (min_exp <= 0 or (exp_years + 0.25) >= min_exp) else 0
        overall = apply_experience_penalty(
            round(0.80 * keyword_score + 0.20 * bullet_audit.score),
            exp_years=exp_years,
            min_experience_years=min_exp,
        )
        final_score = float(overall)
        if final_score <= 0:
            continue

        specialized_hard_hits = sum(
            1 for s in matched_hard if s.lower() not in _GENERIC_OFFICE_SKILLS
        )
        is_specialized = specialized_hard_hits >= 1 or (title_hits >= 1 and len(matched_all) >= 1)

        item = RecommendedJobItem(
            job_id=str(prof["id"]),
            position=pos_clean,
            final_score=final_score,
            total_score=float(len(matched_all)),
            full_score=float(total_keywords),
            score_details={},
            matched_preview=(
                ", ".join(matched_all[:3])
                if matched_all
                else str(prof.get("category") or "")
            ),
            must_summary=must_summary,
        )

        row: RankRow = (
            final_score,
            meets_exp,
            must_ratio,
            specialized_hard_hits,
            -min_exp,
            item,
        )
        target_map = specialized_by_base if is_specialized else fallback_by_base
        prev = target_map.get(base_key)
        if prev is None or row[:5] > prev[:5]:
            target_map[base_key] = row

    chosen_pool = (
        list(specialized_by_base.values())
        if specialized_by_base
        else list(fallback_by_base.values())
    )
    chosen_pool.sort(key=lambda r: r[:5], reverse=True)
    return [r[5] for r in chosen_pool[:limit]], len(profiles)
