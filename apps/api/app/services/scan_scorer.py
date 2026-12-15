"""Unified 0%-ATS criteria scoring, experience penalty, metrics, and skill-gap tips.

Shared across `/api/scan`, `/api/scan/reevaluate`, and `/api/ai/recommend-jobs` so
all three paths compute bit-for-bit identical scores.
"""

from __future__ import annotations

from app.schemas.scan import ScanMetric, ScanTip, SkillGroupBreakdown


def compute_criteria_keyword_score(
    *,
    must_have_skills: list[str],
    merged_hard: list[str],
    explicit_soft: list[str],
    matched_skills: list[str],
    total_keywords: int,
    fallback_match_score: float,
) -> tuple[int, int, float]:
    """Return `(keyword_score, must_hits, must_ratio)` using the 70/30 Must-Have split."""
    must_uniq = list(dict.fromkeys(must_have_skills))
    if must_uniq and total_keywords > 0:
        matched_lower = {s.lower() for s in matched_skills}
        must_hits = sum(1 for s in must_uniq if s.lower() in matched_lower)
        must_ratio = must_hits / len(must_uniq)
        must_pct = must_ratio * 100.0
        must_low_set = {m.lower() for m in must_uniq}
        other_skills = [
            s for s in [*merged_hard, *explicit_soft] if s.lower() not in must_low_set
        ]
        if other_skills:
            other_hits = sum(1 for s in other_skills if s.lower() in matched_lower)
            other_pct = (other_hits / len(other_skills)) * 100.0
            keyword_score = round(0.70 * must_pct + 0.30 * other_pct)
        else:
            keyword_score = round(must_pct)
        return keyword_score, must_hits, must_ratio

    keyword_score = round(fallback_match_score) if total_keywords > 0 else 70
    return keyword_score, 0, 0.0


def apply_experience_penalty(
    score: int,
    *,
    exp_years: float,
    min_experience_years: float,
) -> int:
    """Subtract up to 15 points proportionally when experience falls below minimum."""
    clamped = max(0, min(100, score))
    if min_experience_years > 0 and (exp_years + 0.25) < min_experience_years:
        shortfall_ratio = min(1.0, (min_experience_years - exp_years) / min_experience_years)
        clamped = max(0, round(clamped - 15 * shortfall_ratio))
    return clamped


def build_scan_metrics(ats_score: int, keyword_score: int, bullet_score: int) -> list[ScanMetric]:
    return [
        ScanMetric(label="โครงสร้างเอกสาร", value=ats_score),
        ScanMetric(label="ทักษะและคีย์เวิร์ด", value=keyword_score),
        ScanMetric(label="การเล่าผลงาน", value=bullet_score),
    ]


def build_skill_gap_tips(
    hard_skills: SkillGroupBreakdown | None,
    soft_skills: SkillGroupBreakdown | None,
) -> list[ScanTip]:
    tips: list[ScanTip] = []
    if hard_skills and hard_skills.missing:
        missing_hard = hard_skills.missing
        tips.append(
            ScanTip(
                level="fix",
                title=f"เสริมทักษะเฉพาะทางที่ยังขาด {len(missing_hard)} รายการ",
                body=(
                    f"ตำแหน่งงานนี้มองหาทักษะ {', '.join(missing_hard[:8])} ซึ่งยังไม่พบในเรซูเม่ "
                    "หากผู้สมัครเคยใช้งานหรือทำโปรเจกต์ด้วยเครื่องมือเหล่านี้ ควรถามเพิ่มเติมระหว่างสัมภาษณ์"
                ),
            )
        )
    if soft_skills and soft_skills.missing:
        missing_soft = soft_skills.missing
        tips.append(
            ScanTip(
                level="suggest",
                title=f"สะท้อนทักษะการทำงานเพิ่มอีก {len(missing_soft)} ด้าน",
                body=(
                    f"ยังไม่พบคำหรือบริบทของ {', '.join(missing_soft[:6])} ในรายละเอียดผลงาน "
                    "สามารถใช้คำถามเชิงพฤติกรรมตรวจสอบเพิ่มเติมในรอบสัมภาษณ์ได้"
                ),
            )
        )
    return tips
