import asyncio
import json
import os
from typing import Any
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings

from app.schemas.scan import (
    BatchScanItem,
    BatchScanResponse,
    KeywordComparisonItem,
    ParsedResume,
    RecommendedJobItem,
    RecommendJobsRequest,
    RecommendJobsResponse,
    ReevaluateRequest,
    RescoreRequest,
    RescoreResponse,
    ScanInfoRow,
    ScanMetric,
    ScanReport,
    ScanTip,
    SkillGapResult,
    SkillGroupBreakdown,
    SkillsCatalogResponse,
    TipLevel,
)
from app.services.ats_scorer import (
    HARD_SKILL_ALIASES,
    SOFT_SKILL_ALIASES,
    _match_single_skill_count,
    compute_ats_match,
    evaluate_bullet_impact,
    extract_all_resume_skills,
    get_skills_catalog,
    match_explicit_criteria,
)
from app.services.file_validator import FileValidationError, validate_upload_bytes
from app.services.company_catalog import (
    _TOKEN_RE,
    _title_base_key,
    get_cached_uat_recommendations,
    get_catalog_stats,
    list_company_profiles,
    recommend_jobs_local_fast,
    resume_text_hash,
    save_cached_uat_recommendations,
    upsert_uat_jobs_snapshot,
)
from app.services.application_form import extract_application_form, fill_address_street
from app.services.hr_analyzer import build_hr_decision, extract_candidate_profile
from app.services.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    fetch_all_uat_jobs_readonly,
    get_background_uat_semaphore,
    recommend_jobs_uat,
)
from app.services.llm_client import generate_deterministic_critique
from app.services.pdf_parser import parse_resume_bytes
from app.services.photo_extractor import extract_candidate_photo
from app.services.section_parser import extract_bullets, extract_contact_info, segment_sections

router = APIRouter()

ISSUE_TITLES_TH: dict[str, str] = {
    "SCANNED_PDF": "ไฟล์เป็นรูปภาพ",
    "IMAGE_ONLY_PAGES": "บางหน้าเป็นรูปภาพล้วน",
    "BROKEN_ENCODING": "พบรหัสฟอนต์ผิดเพี้ยนในเอกสาร",
    "CONTACT_IN_HEADER_FOOTER": "ข้อมูลติดต่ออยู่ในส่วนหัวหรือท้ายกระดาษ",
    "MISSING_CONTACT_INFO": "ข้อมูลติดต่อพื้นฐานไม่ครบถ้วน",
    "MULTI_COLUMN_LAYOUT": "การจัดหน้าแบบหลายคอลัมน์อาจทำให้อ่านสลับลำดับ",
    "TABLES_DETECTED": "พบการใช้ตารางในการจัดวางเลย์เอาต์",
    "IMAGES_DETECTED": "พบรูปภาพหรือกราฟิกในเรซูเม่",
    "MISSING_STANDARD_SECTIONS": "ยังขาดหัวข้อมาตรฐานของเรซูเม่",
    "EXCESSIVE_PAGE_COUNT": "ความยาวเอกสารเกิน 2 หน้า",
    "LOW_WORD_COUNT": "เนื้อหาสั้นกว่าเกณฑ์แนะนำ",
    "HIGH_WORD_COUNT": "เนื้อหายาวและหนาแน่นเกินไป",
}

SEVERITY_TO_TIP_LEVEL: dict[str, TipLevel] = {
    "critical": "important",
    "warning": "fix",
    "info": "suggest",
}

LANG_LABEL: dict[str, str] = {
    "en": "อังกฤษ",
    "th": "ไทย",
    "mixed": "ไทยและอังกฤษ",
    "unknown": "ไม่ระบุ",
}


def _document_language_label(parsed: ParsedResume) -> str:
    """Any Thai text in the resume makes it a Thai document for HR purposes."""
    if any("฀" <= ch <= "๿" for ch in parsed.raw_text):
        return "ไทย"
    return LANG_LABEL.get(parsed.metadata.detected_language, "ไม่ระบุ")

TEXT_SOURCE_LABEL: dict[str, str] = {
    "text": "อ่านจากไฟล์เอกสาร",
    "ocr": "อ่านจากรูปภาพ",
    "mixed": "อ่านจากข้อความและรูปภาพ",
    "none": "ไม่สามารถอ่านข้อความได้",
}


def _parse_skill_list_field(raw: str) -> list[str]:
    cleaned = raw.strip()
    if not cleaned:
        return []
    if cleaned.startswith("["):
        try:
            loaded = json.loads(cleaned)
            if isinstance(loaded, list):
                return [str(item).strip() for item in loaded if str(item).strip()]
        except json.JSONDecodeError:
            pass
    return [part.strip() for part in cleaned.split(",") if part.strip()]


def _score_to_grade(score: int) -> str:
    if score >= 85:
        return "A"
    if score >= 70:
        return "B"
    if score >= 55:
        return "C"
    if score >= 40:
        return "D"
    return "F"


def _format_ocr_engine_label(engine: str) -> str:
    if engine == "ppocr_v5":
        return "PP-OCRv5 Neural (TH+EN)"
    if engine.startswith("hybrid:"):
        return f"Hybrid Vision AI ({engine.split(':', 1)[1]})"
    if engine.startswith("vlm_"):
        return f"Vision AI ({engine})"
    if engine == "tesseract":
        return "Tesseract Fallback"
    return engine


@router.get("/skills", response_model=SkillsCatalogResponse)
def list_canonical_skills() -> SkillsCatalogResponse:
    """Return canonical Hard and Soft skill names for the frontend criteria setup UI."""
    hard, soft = get_skills_catalog()
    return SkillsCatalogResponse(hard_skills=hard, soft_skills=soft)


@router.post("/rescore", response_model=RescoreResponse)
def rescore_resume_text(payload: RescoreRequest) -> RescoreResponse:
    """Real-time rescore endpoint (Teal-style) without re-uploading a PDF/DOCX."""
    sections, _, _ = segment_sections(payload.resume_text)
    bullets = extract_bullets(sections, payload.resume_text)
    bullet_audit = evaluate_bullet_impact(bullets, payload.resume_text)

    if payload.required_hard_skills or payload.required_soft_skills:
        gap = match_explicit_criteria(
            resume_text=payload.resume_text,
            required_hard_skills=payload.required_hard_skills,
            required_soft_skills=payload.required_soft_skills,
        )
    else:
        combined_jd = payload.job_description.strip() or payload.job_title.strip()
        gap = compute_ats_match(payload.resume_text, combined_jd)

    overall = round(0.75 * gap.match_score + 0.25 * bullet_audit.score)
    return RescoreResponse(
        score=max(0, min(100, overall)),
        grade=_score_to_grade(overall),  # type: ignore[arg-type]
        ats_passed=overall >= 70,
        bullet_impact_score=bullet_audit.score,
        hardSkills=SkillGroupBreakdown(
            matched=gap.matched_hard_skills,
            missing=gap.missing_hard_skills,
        ),
        softSkills=SkillGroupBreakdown(
            matched=gap.matched_soft_skills,
            missing=gap.missing_soft_skills,
        ),
        keywordComparison=gap.keyword_comparison,
    )


_MAX_BATCH_FILES = 30
_VERDICT_SORT_RANK = {"strong_match": 3, "consider": 2, "not_recommended": 1}


def _evaluate_parsed_resume(
    parsed: ParsedResume,
    *,
    job_title: str,
    job_description: str,
    explicit_hard: list[str],
    explicit_soft: list[str],
    must_have_skills: list[str],
    nice_to_have_skills: list[str],
    min_experience_years: float,
) -> ScanReport:
    ats_score = parsed.ats_check.ats_readability_score
    bullet_audit = evaluate_bullet_impact(parsed.bullets, parsed.raw_text)

    merged_hard = list(dict.fromkeys([*must_have_skills, *nice_to_have_skills, *explicit_hard]))
    has_explicit_criteria = bool(merged_hard or explicit_soft)
    has_jd_text = bool(job_description.strip() or job_title.strip())
    has_job = has_explicit_criteria or has_jd_text

    matched: list[str] | None = None
    missing: list[str] | None = None
    hard_skills: SkillGroupBreakdown | None = None
    soft_skills: SkillGroupBreakdown | None = None
    keyword_comparison: list[KeywordComparisonItem] | None = None

    gap: SkillGapResult | None = None
    if has_explicit_criteria:
        gap = match_explicit_criteria(parsed.raw_text, merged_hard, explicit_soft)
    elif has_jd_text:
        target_jd = job_description.strip() or job_title.strip()
        gap = compute_ats_match(parsed.raw_text, target_jd)

    if gap is not None:
        matched = gap.matched_hard_skills + gap.matched_soft_skills
        missing = gap.missing_hard_skills + gap.missing_soft_skills
        hard_skills = SkillGroupBreakdown(
            matched=gap.matched_hard_skills,
            missing=gap.missing_hard_skills,
        )
        soft_skills = SkillGroupBreakdown(
            matched=gap.matched_soft_skills,
            missing=gap.missing_soft_skills,
        )
        keyword_comparison = gap.keyword_comparison
        has_jd_keywords = gap.total_jd_keywords > 0

        # When HR marks Must-Have skills separately, weight Must-Have at 70% and other skills at 30%
        if must_have_skills and has_jd_keywords:
            matched_lower = {s.lower() for s in matched}
            must_uniq = list(dict.fromkeys(must_have_skills))
            must_hits = sum(1 for s in must_uniq if s.lower() in matched_lower)
            must_pct = (must_hits / len(must_uniq)) * 100.0
            other_skills = [
                s for s in [*merged_hard, *explicit_soft]
                if s.lower() not in {m.lower() for m in must_uniq}
            ]
            if other_skills:
                other_hits = sum(1 for s in other_skills if s.lower() in matched_lower)
                other_pct = (other_hits / len(other_skills)) * 100.0
                keyword_score = round(0.70 * must_pct + 0.30 * other_pct)
            else:
                keyword_score = round(must_pct)
        else:
            keyword_score = round(gap.match_score) if has_jd_keywords else 70

        overall_score = round(
            0.80 * keyword_score + 0.20 * bullet_audit.score
        )
    else:
        found_skills = extract_all_resume_skills(parsed.raw_text)
        keyword_score = min(100, 40 + len(found_skills) * 8)
        overall_score = round(
            0.70 * keyword_score + 0.30 * bullet_audit.score
        )

    clamped_score = max(0, min(100, overall_score))

    critique = generate_deterministic_critique(
        resume_text=parsed.raw_text,
        job_description=job_description.strip() or ", ".join(merged_hard + explicit_soft),
    )

    profile = extract_candidate_profile(
        raw_text=parsed.raw_text,
        sections=parsed.sections,
        contact=parsed.contact,
    )

    # Factor minimum experience requirement into numerical overall score
    if min_experience_years > 0:
        exp_years = profile.experience_months / 12.0
        if (exp_years + 0.25) < min_experience_years:
            shortfall_ratio = min(1.0, (min_experience_years - exp_years) / min_experience_years)
            clamped_score = max(0, round(clamped_score - 15 * shortfall_ratio))

    ats_passed = parsed.ats_check.is_ats_friendly and (
        clamped_score >= 70 if has_job else True
    )
    hr_decision = build_hr_decision(
        raw_text=parsed.raw_text,
        sections=parsed.sections,
        bullets=parsed.bullets,
        contact=parsed.contact,
        profile=profile,
        job_title=job_title,
        gap=gap,
        must_have_skills=must_have_skills,
        nice_to_have_skills=nice_to_have_skills,
        min_experience_years=min_experience_years,
        overall_score=clamped_score,
        ats_score=ats_score,
    )

    metrics = [
        ScanMetric(label="โครงสร้างเอกสาร", value=ats_score),
        ScanMetric(label="ทักษะและคีย์เวิร์ด", value=keyword_score),
        ScanMetric(label="การเล่าผลงาน", value=bullet_audit.score),
    ]

    info = [
        ScanInfoRow(
            label="ชื่อผู้สมัคร",
            value=parsed.contact.candidate_name or "ไม่พบในส่วนหัว",
        ),
        ScanInfoRow(
            label="อายุ",
            value=f"{parsed.contact.age} ปี" if parsed.contact.age is not None else "ไม่ระบุ",
        ),
        ScanInfoRow(label="อีเมล", value=parsed.contact.email or "ไม่พบ"),
        ScanInfoRow(label="เบอร์โทรศัพท์", value=parsed.contact.phone or "ไม่พบ"),
        ScanInfoRow(
            label="ภาษาที่ใช้",
            value=_document_language_label(parsed),
        ),
    ]

    tips: list[ScanTip] = [
        ScanTip(
            level=SEVERITY_TO_TIP_LEVEL[issue.severity],
            title=ISSUE_TITLES_TH.get(issue.code, issue.code),
            body=f"{issue.message} {issue.recommendation}",
        )
        for issue in parsed.ats_check.issues
    ]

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

    if not hard_skills and not soft_skills and missing:
        tips.append(
            ScanTip(
                level="fix",
                title=f"คำสำคัญที่ยังไม่พบในเรซูเม่ {len(missing)} รายการ",
                body=f"เกณฑ์ระบุทักษะเหล่านี้แต่ยังไม่พบในเรซูเม่ {', '.join(missing[:8])}",
            )
        )

    for q_tip in critique.quantification_tips[:1]:
        tips.append(
            ScanTip(
                level="suggest",
                title="ผลงานยังขาดตัวเลขชี้วัดที่ชัดเจน",
                body=q_tip,
            )
        )

    if critique.weak_action_verbs:
        first_weak = critique.weak_action_verbs[0]
        tips.append(
            ScanTip(
                level="suggest",
                title="ปรับคำกริยาเริ่มต้นประโยคให้ดูเป็นมืออาชีพขึ้น",
                body=f"พบประโยค \"{first_weak.original}\" — {first_weak.suggestion}",
            )
        )

    return ScanReport(
        score=clamped_score,
        grade=_score_to_grade(clamped_score),  # type: ignore[arg-type]
        atsPassed=ats_passed,
        metrics=metrics,
        info=info,
        matched=matched,
        missing=missing,
        tips=tips,
        hardSkills=hard_skills,
        softSkills=soft_skills,
        keywordComparison=keyword_comparison,
        critique=critique,
        candidateProfile=profile,
        hrDecision=hr_decision,
        applicationForm=extract_application_form(parsed.raw_text, parsed.sections),
        extractedText=parsed.raw_text,
        ocrEngine=parsed.metadata.ocr_engine,
        ocrConfidence=parsed.metadata.ocr_confidence,
        scoreSource="local",
        uatScorePending=False,
    )


@router.post("/scan/reevaluate", response_model=ScanReport)
async def reevaluate_scan_report(payload: ReevaluateRequest) -> ScanReport:
    """Instantly re-evaluate an existing ScanReport against a newly selected job position."""
    prev = payload.report
    raw_text = (prev.extractedText or "").strip()
    if not raw_text:
        return prev

    sections, _, _ = segment_sections(raw_text)
    bullets = extract_bullets(sections, raw_text)
    bullet_audit = evaluate_bullet_impact(bullets, raw_text)

    doc_metric = next(
        (m for m in prev.metrics if m.label in ("โครงสร้างเอกสาร", "โครงสร้าง ATS")),
        None,
    )
    ats_score = doc_metric.value if doc_metric else 70

    merged_hard = list(
        dict.fromkeys(
            [
                *payload.must_have_skills,
                *payload.nice_to_have_skills,
                *payload.required_hard_skills,
            ]
        )
    )
    explicit_soft = list(dict.fromkeys(payload.required_soft_skills))
    has_explicit_criteria = bool(merged_hard or explicit_soft)
    has_jd_text = bool(payload.job_description.strip() or payload.job_title.strip())
    has_job = has_explicit_criteria or has_jd_text

    matched: list[str] | None = None
    missing: list[str] | None = None
    hard_skills: SkillGroupBreakdown | None = None
    soft_skills: SkillGroupBreakdown | None = None
    keyword_comparison: list[KeywordComparisonItem] | None = None

    gap: SkillGapResult | None = None
    if has_explicit_criteria:
        gap = match_explicit_criteria(raw_text, merged_hard, explicit_soft)
    elif has_jd_text:
        target_jd = payload.job_description.strip() or payload.job_title.strip()
        gap = compute_ats_match(raw_text, target_jd)

    if gap is not None:
        matched = gap.matched_hard_skills + gap.matched_soft_skills
        missing = gap.missing_hard_skills + gap.missing_soft_skills
        hard_skills = SkillGroupBreakdown(
            matched=gap.matched_hard_skills,
            missing=gap.missing_hard_skills,
        )
        soft_skills = SkillGroupBreakdown(
            matched=gap.matched_soft_skills,
            missing=gap.missing_soft_skills,
        )
        keyword_comparison = gap.keyword_comparison
        has_jd_keywords = gap.total_jd_keywords > 0

        if payload.must_have_skills and has_jd_keywords:
            matched_lower = {s.lower() for s in matched}
            must_uniq = list(dict.fromkeys(payload.must_have_skills))
            must_hits = sum(1 for s in must_uniq if s.lower() in matched_lower)
            must_pct = (must_hits / len(must_uniq)) * 100.0
            other_skills = [
                s
                for s in [*merged_hard, *explicit_soft]
                if s.lower() not in {m.lower() for m in must_uniq}
            ]
            if other_skills:
                other_hits = sum(1 for s in other_skills if s.lower() in matched_lower)
                other_pct = (other_hits / len(other_skills)) * 100.0
                keyword_score = round(0.70 * must_pct + 0.30 * other_pct)
            else:
                keyword_score = round(must_pct)
        else:
            keyword_score = round(gap.match_score) if has_jd_keywords else 70

        overall_score = round(
            0.80 * keyword_score + 0.20 * bullet_audit.score
        )
    else:
        found_skills = extract_all_resume_skills(raw_text)
        keyword_score = min(100, 40 + len(found_skills) * 8)
        overall_score = round(
            0.70 * keyword_score + 0.30 * bullet_audit.score
        )

    clamped_score = max(0, min(100, overall_score))
    critique = generate_deterministic_critique(
        resume_text=raw_text,
        job_description=payload.job_description.strip()
        or ", ".join(merged_hard + explicit_soft),
    )

    from app.schemas.scan import CandidateProfileSummary, ContactInfo

    email_val = next((r.value for r in prev.info if r.label == "อีเมล"), None)
    phone_val = next(
        (r.value for r in prev.info if r.label in ("เบอร์โทรศัพท์", "เบอร์โทร")),
        None,
    )
    name_val = next(
        (r.value for r in prev.info if r.label in ("ชื่อผู้สมัคร", "ชื่อ-นามสกุล")),
        None,
    )
    contact = ContactInfo(
        candidate_name=None if name_val in (None, "ไม่พบในส่วนหัว") else name_val,
        email=None if email_val in (None, "ไม่พบ") else email_val,
        phone=None if phone_val in (None, "ไม่พบ") else phone_val,
        github_url=prev.candidateProfile.github_url if prev.candidateProfile else None,
        linkedin_url=prev.candidateProfile.linkedin_url if prev.candidateProfile else None,
        portfolio_urls=prev.candidateProfile.portfolio_urls if prev.candidateProfile else [],
    )
    profile = prev.candidateProfile or extract_candidate_profile(
        raw_text=raw_text, sections=sections, contact=contact
    )
    if not isinstance(profile, CandidateProfileSummary):
        profile = extract_candidate_profile(
            raw_text=raw_text, sections=sections, contact=contact
        )
    elif not {"university", "faculty", "education_level", "education_entries"} <= profile.model_fields_set and raw_text:
        # Reports saved before education split/level: fill them from the resume text
        fresh = extract_candidate_profile(raw_text=raw_text, sections=sections, contact=contact)
        profile = profile.model_copy(
            update={
                "university": profile.university if "university" in profile.model_fields_set else fresh.university,
                "faculty": profile.faculty if "faculty" in profile.model_fields_set else fresh.faculty,
                "education_level": profile.education_level if "education_level" in profile.model_fields_set else fresh.education_level,
                "education_entries": profile.education_entries if "education_entries" in profile.model_fields_set else fresh.education_entries,
            }
        )

    min_exp_val = max(0.0, float(payload.min_experience_years or 0.0))
    if min_exp_val > 0:
        exp_years = profile.experience_months / 12.0
        if (exp_years + 0.25) < min_exp_val:
            shortfall_ratio = min(1.0, (min_exp_val - exp_years) / min_exp_val)
            clamped_score = max(0, round(clamped_score - 15 * shortfall_ratio))

    hr_decision = build_hr_decision(
        raw_text=raw_text,
        sections=sections,
        bullets=bullets,
        contact=contact,
        profile=profile,
        job_title=payload.job_title,
        gap=gap,
        must_have_skills=payload.must_have_skills,
        nice_to_have_skills=payload.nice_to_have_skills,
        min_experience_years=min_exp_val,
        overall_score=clamped_score,
        ats_score=ats_score,
    )

    # Preserve document-level tips from original scan, replace skill/critique tips
    doc_tip_titles = set(ISSUE_TITLES_TH.values())
    doc_tips = [t for t in prev.tips if t.title in doc_tip_titles]
    new_tips: list[ScanTip] = [*doc_tips]
    if hard_skills and hard_skills.missing:
        new_tips.append(
            ScanTip(
                level="fix",
                title=f"เสริมทักษะเฉพาะทางที่ยังขาด {len(hard_skills.missing)} รายการ",
                body=(
                    f"ตำแหน่งงานนี้มองหาทักษะ {', '.join(hard_skills.missing[:8])} ซึ่งยังไม่พบในเรซูเม่ "
                    "หากผู้สมัครเคยใช้งานหรือทำโปรเจกต์ด้วยเครื่องมือเหล่านี้ ควรถามเพิ่มเติมระหว่างสัมภาษณ์"
                ),
            )
        )
    if soft_skills and soft_skills.missing:
        new_tips.append(
            ScanTip(
                level="suggest",
                title=f"สะท้อนทักษะการทำงานเพิ่มอีก {len(soft_skills.missing)} ด้าน",
                body=(
                    f"ยังไม่พบคำหรือบริบทของ {', '.join(soft_skills.missing[:6])} ในรายละเอียดผลงาน "
                    "สามารถใช้คำถามเชิงพฤติกรรมตรวจสอบเพิ่มเติมในรอบสัมภาษณ์ได้"
                ),
            )
        )

    metrics = [
        ScanMetric(label="โครงสร้างเอกสาร", value=ats_score),
        ScanMetric(label="ทักษะและคีย์เวิร์ด", value=keyword_score),
        ScanMetric(label="การเล่าผลงาน", value=bullet_audit.score),
    ]

    fill_address_street(prev.applicationForm)
    return ScanReport(
        score=clamped_score,
        grade=_score_to_grade(clamped_score),  # type: ignore[arg-type]
        atsPassed=prev.atsPassed if not has_job else (ats_score >= 60 and clamped_score >= 70),
        metrics=metrics,
        info=prev.info,
        matched=matched,
        missing=missing,
        tips=new_tips,
        hardSkills=hard_skills,
        softSkills=soft_skills,
        keywordComparison=keyword_comparison,
        critique=critique,
        candidateProfile=profile,
        hrDecision=hr_decision,
        applicationForm=prev.applicationForm,
        extractedText=prev.extractedText,
        ocrEngine=prev.ocrEngine,
        ocrConfidence=prev.ocrConfidence,
        scoreSource="local",
        uatScorePending=False,
    )


async def _attach_photo(report: ScanReport, content: bytes, file_type: str) -> None:
    """Put the candidate's portrait (if the file embeds one) on the application form."""
    if report.applicationForm is None:
        return
    report.applicationForm.photo = await run_in_threadpool(
        extract_candidate_photo, content, file_type
    )


@router.post("/scan", response_model=ScanReport)
async def scan_resume(
    file: UploadFile = File(...),
    job_title: str = Form(""),
    job_description: str = Form(""),
    required_hard_skills: str = Form(""),
    required_soft_skills: str = Form(""),
    must_have_skills: str = Form(""),
    nice_to_have_skills: str = Form(""),
    min_experience_years: float = Form(0.0),
) -> ScanReport:
    """Unified endpoint connecting frontend ResumeScanner directly to Phase 1-3 + HR Decision backend."""
    content = await file.read()
    try:
        validated = validate_upload_bytes(content=content, filename=file.filename)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    parsed = await run_in_threadpool(
        parse_resume_bytes, content=validated.content, filename=validated.filename
    )
    report = _evaluate_parsed_resume(
        parsed,
        job_title=job_title,
        job_description=job_description,
        explicit_hard=_parse_skill_list_field(required_hard_skills),
        explicit_soft=_parse_skill_list_field(required_soft_skills),
        must_have_skills=_parse_skill_list_field(must_have_skills),
        nice_to_have_skills=_parse_skill_list_field(nice_to_have_skills),
        min_experience_years=max(0.0, float(min_experience_years or 0.0)),
    )
    await _attach_photo(report, validated.content, validated.file_type)
    return report


@router.post("/scan/batch", response_model=BatchScanResponse)
async def batch_scan_resumes(
    files: list[UploadFile] = File(...),
    job_title: str = Form(""),
    job_description: str = Form(""),
    required_hard_skills: str = Form(""),
    required_soft_skills: str = Form(""),
    must_have_skills: str = Form(""),
    nice_to_have_skills: str = Form(""),
    min_experience_years: float = Form(0.0),
    item_criteria_json: str = Form(""),
) -> BatchScanResponse:
    """Scan multiple resumes in one request (optionally with per-file criteria) and return a ranked HR leaderboard."""
    if not files:
        raise HTTPException(
            status_code=400,
            detail={"code": "NO_FILES", "message": "กรุณาเลือกไฟล์เรซูแม่อย่างน้อย 1 ไฟล์"},
        )
    if len(files) > _MAX_BATCH_FILES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "TOO_MANY_FILES",
                "message": f"รองรับการสแกนพร้อมกันสูงสุด {_MAX_BATCH_FILES} ไฟล์ต่อครั้ง",
            },
        )

    explicit_hard = _parse_skill_list_field(required_hard_skills)
    explicit_soft = _parse_skill_list_field(required_soft_skills)
    must_list = _parse_skill_list_field(must_have_skills)
    nice_list = _parse_skill_list_field(nice_to_have_skills)
    min_exp = max(0.0, float(min_experience_years or 0.0))

    per_file_criteria: list[dict] = []
    if item_criteria_json.strip():
        try:
            parsed_overrides = json.loads(item_criteria_json)
            if isinstance(parsed_overrides, list):
                per_file_criteria = [
                    item if isinstance(item, dict) else {} for item in parsed_overrides
                ]
        except json.JSONDecodeError:
            per_file_criteria = []

    def _as_str_list(val: object, fallback: list[str]) -> list[str]:
        if isinstance(val, list):
            return [str(x).strip() for x in val if str(x).strip()]
        return fallback

    succeeded_items: list[BatchScanItem] = []
    failed_items: list[BatchScanItem] = []
    used_job_titles: list[str] = []

    for idx, upload in enumerate(files):
        fname = upload.filename or "resume"
        content = await upload.read()
        ov = per_file_criteria[idx] if idx < len(per_file_criteria) else {}
        item_job_title = str(ov.get("job_title") or job_title).strip()
        item_job_desc = str(ov.get("job_description") or job_description)
        item_hard = _as_str_list(ov.get("required_hard_skills"), explicit_hard)
        item_soft = _as_str_list(ov.get("required_soft_skills"), explicit_soft)
        item_must = _as_str_list(ov.get("must_have_skills"), must_list)
        item_nice = _as_str_list(ov.get("nice_to_have_skills"), nice_list)
        raw_min_exp = ov.get("min_experience_years")
        try:
            item_min_exp = max(
                0.0, float(raw_min_exp if raw_min_exp is not None else min_exp)
            )
        except (TypeError, ValueError):
            item_min_exp = min_exp

        if item_job_title and item_job_title not in used_job_titles:
            used_job_titles.append(item_job_title)

        try:
            validated = validate_upload_bytes(content=content, filename=fname)
            parsed = await run_in_threadpool(
                parse_resume_bytes, content=validated.content, filename=validated.filename
            )
            report = _evaluate_parsed_resume(
                parsed,
                job_title=item_job_title,
                job_description=item_job_desc,
                explicit_hard=item_hard,
                explicit_soft=item_soft,
                must_have_skills=item_must,
                nice_to_have_skills=item_nice,
                min_experience_years=item_min_exp,
            )
            await _attach_photo(report, validated.content, validated.file_type)
            decision = report.hrDecision
            profile = report.candidateProfile
            must_m = len(decision.must_have_matched) if decision else 0
            must_t = (
                len(decision.must_have_matched) + len(decision.must_have_missing)
                if decision
                else 0
            )
            succeeded_items.append(
                BatchScanItem(
                    filename=validated.filename,
                    job_title=item_job_title,
                    candidate_name=parsed.contact.candidate_name or validated.filename,
                    age=parsed.contact.age,
                    email=parsed.contact.email or "",
                    score=report.score,
                    verdict=decision.verdict if decision else None,
                    verdict_label=decision.verdict_label if decision else "",
                    must_have_matched=must_m,
                    must_have_total=must_t,
                    experience_label=profile.experience_label if profile else "",
                    report=report,
                )
            )
        except FileValidationError as exc:
            failed_items.append(
                BatchScanItem(filename=fname, job_title=item_job_title, error=exc.message)
            )
        except Exception as exc:
            failed_items.append(
                BatchScanItem(
                    filename=fname,
                    job_title=item_job_title,
                    error=f"ไม่สามารถวิเคราะห์ไฟล์นี้ได้ ({exc})",
                )
            )

    # Rank candidates: Strong Match > Consider > Not Recommended, then Must-Have %, then Overall Score
    def _sort_key(item: BatchScanItem) -> tuple[int, float, int]:
        v_rank = _VERDICT_SORT_RANK.get(item.verdict or "", 0)
        m_ratio = (item.must_have_matched / item.must_have_total) if item.must_have_total > 0 else 1.0
        return (v_rank, m_ratio, item.score)

    succeeded_items.sort(key=_sort_key, reverse=True)
    for idx, item in enumerate(succeeded_items, start=1):
        item.rank = idx

    if len(used_job_titles) == 1:
        batch_title = used_job_titles[0]
    elif len(used_job_titles) > 1:
        batch_title = f"หลายตำแหน่ง ({len(used_job_titles)} ตำแหน่ง)"
    else:
        batch_title = job_title.strip() or "ไม่ระบุตำแหน่ง"

    return BatchScanResponse(
        job_title=batch_title,
        total_files=len(files),
        succeeded=len(succeeded_items),
        failed=len(failed_items),
        strong_match_count=sum(1 for it in succeeded_items if it.verdict == "strong_match"),
        consider_count=sum(1 for it in succeeded_items if it.verdict == "consider"),
        items=[*succeeded_items, *failed_items],
    )


_INFLIGHT_UAT_WARMS: set[str] = set()


async def _warm_uat_recommendations_bg(r_hash: str, resume_text: str) -> None:
    """Gently fetch top UAT role-discovery suggestions behind Semaphore(1) and cache in SQLite.

    Note: UAT suggestions are used strictly for role discovery; all numerical scores are
    computed locally by the unified 0%-ATS criteria engine so scores never contradict must-haves.
    """
    try:
        sem = get_background_uat_semaphore()
        async with sem:
            items, total = await recommend_jobs_uat(resume_text=resume_text, limit=25)
            if items:
                save_cached_uat_recommendations(r_hash, items, total)
    except (JobScoreSecurityError, JobScoreUpstreamError, Exception):
        pass
    finally:
        _INFLIGHT_UAT_WARMS.discard(r_hash)


def _schedule_uat_recommendation_warm(resume_text: str) -> bool:
    """Schedule a single deduplicated background UAT role-discovery warm-up."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    settings = get_settings()
    if not settings.job_score_enabled or not settings.job_score_api_key.strip():
        return False
    r_hash = resume_text_hash(resume_text)
    if r_hash in _INFLIGHT_UAT_WARMS:
        return True
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return False
    _INFLIGHT_UAT_WARMS.add(r_hash)
    loop.create_task(_warm_uat_recommendations_bg(r_hash, resume_text))
    return True


_GENERIC_OFFICE_SKILLS: frozenset[str] = frozenset({"excel", "microsoft office"})
_GENERIC_TITLE_TOKENS: frozenset[str] = frozenset(
    {
        # Common English stop words & generic seniority/employment words
        "and",
        "for",
        "the",
        "with",
        "from",
        "into",
        "over",
        "under",
        "per",
        "all",
        "new",
        "are",
        "our",
        "your",
        "job",
        "work",
        "team",
        "head",
        "lead",
        "chief",
        "vice",
        "deputy",
        "group",
        "unit",
        "dept",
        "department",
        "division",
        "section",
        "branch",
        "office",
        "center",
        "centre",
        "company",
        "corp",
        "ltd",
        "inc",
        "bangkok",
        "thailand",
        "bts",
        "mrt",
        "developer",
        "engineer",
        "officer",
        "specialist",
        "staff",
        "senior",
        "junior",
        "mid",
        "manager",
        "leader",
        "supervisor",
        "coordinator",
        "executive",
        "assistant",
        "associate",
        "intern",
        "trainee",
        "graduate",
        "graduates",
        "grad",
        "grads",
        "welcome",
        "level",
        "full",
        "time",
        "part",
        "contract",
        "permanent",
        "urgent",
        # Thai generic & stop words
        "และ",
        "หรือ",
        "ของ",
        "ใน",
        "ที่",
        "งาน",
        "ฝ่าย",
        "แผนก",
        "ส่วน",
        "ทีม",
        "กลุ่ม",
        "บริษัท",
        "จำกัด",
        "กรุงเทพ",
        "ระดับ",
        "เจ้าหน้าที่",
        "พนักงาน",
        "หัวหน้า",
        "ผู้ช่วย",
        "ผู้จัดการ",
        "ประจำ",
        "สาขา",
        "เขต",
        "ด่วน",
        "เงินเดือน",
        "ยินดีรับนักศึกษาจบใหม่",
        "นักศึกษาจบใหม่",
        "จบใหม่",
    }
)


def _recommend_jobs_exact_criteria(
    resume_text: str,
    *,
    limit: int = 4,
    exclude_title: str = "",
) -> tuple[list[RecommendedJobItem], int]:
    """Score ALL synced company jobs locally (< 20ms) with the EXACT same 0%-ATS criteria
    formula used by /api/scan and /api/scan/reevaluate:

    - keyword_score = round(0.70 * must_pct + 0.30 * other_pct) [when must_have exists]
    - overall = round(0.80 * keyword_score + 0.20 * bullet_audit.score) - exp_shortfall
    - Zero ATS document structure weight, zero upstream UAT AI score.
    - Separates genuine domain/multi-skill matches from generic 1-skill office fallbacks
      (e.g. Excel-only Nurse/Admin jobs won't hijack a developer resume), deduplicates role
      families, and returns items strictly descending by final_score with 100% score parity.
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

    # Memoize exact _match_single_skill_count results so evaluating all 542 jobs is bit-for-bit
    # identical to match_explicit_criteria while running in ~10ms.
    hard_hit_cache: dict[str, bool] = {}
    soft_hit_cache: dict[str, bool] = {}

    def _has_hard(skill: str) -> bool:
        key = skill.lower()
        cached = hard_hit_cache.get(key)
        if cached is not None:
            return cached
        hit = _match_single_skill_count(lowered, skill, HARD_SKILL_ALIASES) > 0
        hard_hit_cache[key] = hit
        return hit

    def _has_soft(skill: str) -> bool:
        key = skill.lower()
        cached = soft_hit_cache.get(key)
        if cached is not None:
            return cached
        hit = _match_single_skill_count(lowered, skill, SOFT_SKILL_ALIASES) > 0
        soft_hit_cache[key] = hit
        return hit

    exclude_clean = exclude_title.strip()
    exclude_low = exclude_clean.lower()
    exclude_base = _title_base_key(exclude_clean) if exclude_clean else ""
    excluded_prof = next(
        (p for p in profiles if str(p.get("jobTitle") or "").strip().lower() == exclude_low),
        None,
    )
    excluded_must_low = {
        s.strip().lower()
        for s in (excluded_prof.get("mustHaveSkills") or [])
        if str(s).strip()
    } if excluded_prof else set()

    # Tuple shape: (final_score, meets_exp, must_ratio, specialized_hard_hits, -min_exp, item)
    RankRow = tuple[float, int, float, int, float, RecommendedJobItem]
    specialized_by_base: dict[str, RankRow] = {}
    fallback_by_base: dict[str, RankRow] = {}

    for prof in profiles:
        pos_clean = str(prof.get("jobTitle") or "").strip()
        if not pos_clean:
            continue
        if exclude_low and pos_clean.lower() == exclude_low:
            continue

        hard = [s.strip() for s in (prof.get("hardSkills") or []) if str(s).strip()]
        hard_lower = {s.lower() for s in hard}
        raw_must = [s.strip() for s in (prof.get("mustHaveSkills") or []) if str(s).strip()]
        must = list(dict.fromkeys(s for s in raw_must if s.lower() in hard_lower))
        soft = list(dict.fromkeys(s.strip() for s in (prof.get("softSkills") or []) if str(s).strip()))
        merged_hard = list(dict.fromkeys([*must, *hard]))
        explicit_soft = soft

        if not merged_hard and not explicit_soft:
            continue

        matched_hard = [s for s in merged_hard if _has_hard(s)]
        matched_soft = [s for s in explicit_soft if _has_soft(s)]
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
            # Skip same-family clones (e.g. Programmer when viewing Software Developer),
            # but allow specialized variants (e.g. Software Engineer (Java, .net)) if they
            # match an extra specialized must-have skill not in the excluded role.
            extra_matched_must = {
                s.lower() for s in must if s.lower() in matched_lower
            } - excluded_must_low
            if not extra_matched_must:
                continue

        total_keywords = len(merged_hard) + len(explicit_soft)
        must_ratio = 0.0
        if must and total_keywords > 0:
            must_hits = sum(1 for s in must if s.lower() in matched_lower)
            must_ratio = must_hits / len(must)
            must_pct = must_ratio * 100.0
            must_low_set = {m.lower() for m in must}
            other_skills = [
                s for s in [*merged_hard, *explicit_soft] if s.lower() not in must_low_set
            ]
            if other_skills:
                other_hits = sum(1 for s in other_skills if s.lower() in matched_lower)
                other_pct = (other_hits / len(other_skills)) * 100.0
                keyword_score = round(0.70 * must_pct + 0.30 * other_pct)
            else:
                keyword_score = round(must_pct)
            must_summary = f"ตรงทักษะหลัก {must_hits}/{len(must)}"
        else:
            raw_match = (len(matched_all) / total_keywords) * 100.0 if total_keywords > 0 else 0.0
            keyword_score = round(raw_match) if total_keywords > 0 else 70
            must_summary = f"ตรงทักษะ {len(matched_all)} รายการ"

        overall = round(0.80 * keyword_score + 0.20 * bullet_audit.score)
        min_exp = float(prof.get("minExperienceYears") or 0.0)
        meets_exp = 1 if (min_exp <= 0 or (exp_years + 0.25) >= min_exp) else 0
        if min_exp > 0 and (exp_years + 0.25) < min_exp:
            shortfall_ratio = min(1.0, (min_exp - exp_years) / min_exp)
            overall = max(0, round(overall - 15 * shortfall_ratio))

        final_score = float(max(0, min(100, overall)))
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


@router.post("/ai/recommend-jobs", response_model=RecommendJobsResponse)
async def recommend_matching_jobs(payload: RecommendJobsRequest) -> RecommendJobsResponse:
    """Fast pure-local job recommender (< 20ms) across ALL synced company jobs:

    - Uses ONLY our own 0%-ATS criteria formula (80% skill match [70% must-have + 30% other]
      + 20% bullet impact - experience shortfall) — never uses upstream UAT AI scores.
    - Guarantees 100% exact score parity between recommendation cards and /api/scan/reevaluate.
    """
    stats = get_catalog_stats()
    if stats["count"] == 0:
        try:
            uat_jobs = await fetch_all_uat_jobs_readonly()
            if uat_jobs:
                upsert_uat_jobs_snapshot(uat_jobs)
                stats = get_catalog_stats()
        except (JobScoreSecurityError, JobScoreUpstreamError):
            return RecommendJobsResponse(
                available=False,
                source="local_fast",
                uat_pending=False,
                total_catalog_jobs=0,
                items=[],
            )

    if stats["count"] == 0:
        return RecommendJobsResponse(
            available=False,
            source="local_fast",
            uat_pending=False,
            total_catalog_jobs=0,
            items=[],
        )

    items, total = _recommend_jobs_exact_criteria(
        payload.resume_text,
        limit=payload.limit,
        exclude_title=payload.exclude_title,
    )
    return RecommendJobsResponse(
        available=True,
        source="local_fast",
        uat_pending=False,
        total_catalog_jobs=total,
        items=items,
    )
