"""Resume scanning, re-evaluation, rescoring, and job recommendation endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.schemas.scan import (
    BatchScanItem,
    BatchScanResponse,
    ContactInfo,
    KeywordComparisonItem,
    ParsedResume,
    RecommendJobsRequest,
    RecommendJobsResponse,
    ReevaluateRequest,
    RescoreRequest,
    RescoreResponse,
    ScanInfoRow,
    ScanReport,
    ScanTip,
    SkillGapResult,
    SkillGroupBreakdown,
    SkillsCatalogResponse,
    TipLevel,
)
from app.services.extraction.application_form import extract_application_form, fill_address_street
from app.services.scoring.ats_scorer import (
    compute_ats_match,
    evaluate_bullet_impact,
    extract_all_resume_skills,
    get_skills_catalog,
    match_explicit_criteria,
    score_to_grade,
)
from app.services.jobs.company_catalog import get_catalog_stats, upsert_uat_jobs_snapshot
from app.services.reading.file_validator import FileValidationError, validate_upload_bytes
from app.services.scoring.hr_analyzer import build_hr_decision, extract_candidate_profile
from app.services.jobs.job_recommender import recommend_jobs_exact_criteria
from app.services.jobs.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    fetch_all_uat_jobs_readonly,
)
from app.services.scoring.llm_client import generate_deterministic_critique
from app.services.reading.pdf_parser import parse_resume_bytes
from app.services.reading.photo_extractor import extract_candidate_photo
from app.services.scoring.scan_scorer import (
    apply_experience_penalty,
    build_scan_metrics,
    build_skill_gap_tips,
    compute_criteria_keyword_score,
)
from app.services.extraction.section_parser import extract_bullets, segment_sections

router = APIRouter()

_MAX_BATCH_FILES = 30
_VERDICT_SORT_RANK = {"strong_match": 3, "consider": 2, "not_recommended": 1}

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
    if any("\u0e00" <= ch <= "\u0e7f" for ch in parsed.raw_text):
        return "ไทย"
    return LANG_LABEL.get(parsed.metadata.detected_language, "ไม่ระบุ")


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


def _match_and_score(
    raw_text: str,
    bullet_score: int,
    *,
    job_title: str,
    job_description: str,
    merged_hard: list[str],
    explicit_soft: list[str],
    must_have_skills: list[str],
) -> tuple[
    bool,
    SkillGapResult | None,
    list[str] | None,
    list[str] | None,
    SkillGroupBreakdown | None,
    SkillGroupBreakdown | None,
    list[KeywordComparisonItem] | None,
    int,
    int,
]:
    """Run skill matching and compute base `(keyword_score, overall_score)`."""
    has_explicit_criteria = bool(merged_hard or explicit_soft)
    has_jd_text = bool(job_description.strip() or job_title.strip())
    has_job = has_explicit_criteria or has_jd_text

    gap: SkillGapResult | None = None
    if has_explicit_criteria:
        gap = match_explicit_criteria(raw_text, merged_hard, explicit_soft)
    elif has_jd_text:
        gap = compute_ats_match(raw_text, job_description.strip() or job_title.strip())

    if gap is None:
        found_skills = extract_all_resume_skills(raw_text)
        keyword_score = min(100, 40 + len(found_skills) * 8)
        overall_score = round(0.70 * keyword_score + 0.30 * bullet_score)
        return has_job, None, None, None, None, None, None, keyword_score, overall_score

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
    keyword_score, _, _ = compute_criteria_keyword_score(
        must_have_skills=must_have_skills,
        merged_hard=merged_hard,
        explicit_soft=explicit_soft,
        matched_skills=matched,
        total_keywords=gap.total_jd_keywords,
        fallback_match_score=gap.match_score,
    )
    overall_score = round(0.80 * keyword_score + 0.20 * bullet_score)
    return (
        has_job,
        gap,
        matched,
        missing,
        hard_skills,
        soft_skills,
        gap.keyword_comparison,
        keyword_score,
        overall_score,
    )


@router.get("/skills", response_model=SkillsCatalogResponse)
def list_canonical_skills() -> SkillsCatalogResponse:
    """Return canonical Hard and Soft skill names for the frontend criteria setup UI."""
    hard, soft = get_skills_catalog()
    return SkillsCatalogResponse(hard_skills=hard, soft_skills=soft)


@router.post("/rescore", response_model=RescoreResponse)
def rescore_resume_text(payload: RescoreRequest) -> RescoreResponse:
    """Real-time rescore endpoint without re-uploading a PDF/DOCX."""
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

    overall = max(0, min(100, round(0.75 * gap.match_score + 0.25 * bullet_audit.score)))
    return RescoreResponse(
        score=overall,
        grade=score_to_grade(overall),  # type: ignore[arg-type]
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

    (
        has_job,
        gap,
        matched,
        missing,
        hard_skills,
        soft_skills,
        keyword_comparison,
        keyword_score,
        overall_score,
    ) = _match_and_score(
        parsed.raw_text,
        bullet_audit.score,
        job_title=job_title,
        job_description=job_description,
        merged_hard=merged_hard,
        explicit_soft=explicit_soft,
        must_have_skills=must_have_skills,
    )

    critique = generate_deterministic_critique(
        resume_text=parsed.raw_text,
        job_description=job_description.strip() or ", ".join(merged_hard + explicit_soft),
    )
    profile = extract_candidate_profile(
        raw_text=parsed.raw_text,
        sections=parsed.sections,
        contact=parsed.contact,
    )
    clamped_score = apply_experience_penalty(
        overall_score,
        exp_years=profile.experience_months / 12.0,
        min_experience_years=min_experience_years,
    )
    ats_passed = parsed.ats_check.is_ats_friendly and (clamped_score >= 70 if has_job else True)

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

    info = [
        ScanInfoRow(label="ชื่อผู้สมัคร", value=parsed.contact.candidate_name or "ไม่พบในส่วนหัว"),
        ScanInfoRow(
            label="อายุ",
            value=f"{parsed.contact.age} ปี" if parsed.contact.age is not None else "ไม่ระบุ",
        ),
        ScanInfoRow(label="อีเมล", value=parsed.contact.email or "ไม่พบ"),
        ScanInfoRow(label="เบอร์โทรศัพท์", value=parsed.contact.phone or "ไม่พบ"),
        ScanInfoRow(label="ภาษาที่ใช้", value=_document_language_label(parsed)),
    ]

    tips: list[ScanTip] = [
        ScanTip(
            level=SEVERITY_TO_TIP_LEVEL[issue.severity],
            title=ISSUE_TITLES_TH.get(issue.code, issue.code),
            body=f"{issue.message} {issue.recommendation}",
        )
        for issue in parsed.ats_check.issues
    ]
    tips.extend(build_skill_gap_tips(hard_skills, soft_skills))

    for q_tip in critique.quantification_tips[:1]:
        tips.append(
            ScanTip(level="suggest", title="ผลงานยังขาดตัวเลขชี้วัดที่ชัดเจน", body=q_tip)
        )
    if critique.weak_action_verbs:
        first_weak = critique.weak_action_verbs[0]
        tips.append(
            ScanTip(
                level="suggest",
                title="ปรับคำกริยาเริ่มต้นประโยคให้ดูเป็นมืออาชีพขึ้น",
                body=f'พบประโยค "{first_weak.original}" — {first_weak.suggestion}',
            )
        )

    return ScanReport(
        score=clamped_score,
        grade=score_to_grade(clamped_score),  # type: ignore[arg-type]
        atsPassed=ats_passed,
        metrics=build_scan_metrics(ats_score, keyword_score, bullet_audit.score),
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

    (
        has_job,
        gap,
        matched,
        missing,
        hard_skills,
        soft_skills,
        keyword_comparison,
        keyword_score,
        overall_score,
    ) = _match_and_score(
        raw_text,
        bullet_audit.score,
        job_title=payload.job_title,
        job_description=payload.job_description,
        merged_hard=merged_hard,
        explicit_soft=explicit_soft,
        must_have_skills=payload.must_have_skills,
    )

    critique = generate_deterministic_critique(
        resume_text=raw_text,
        job_description=payload.job_description.strip()
        or ", ".join(merged_hard + explicit_soft),
    )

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
    if (
        not {"university", "faculty", "education_level", "education_entries"}
        <= profile.model_fields_set
    ):
        fresh = extract_candidate_profile(raw_text=raw_text, sections=sections, contact=contact)
        profile = profile.model_copy(
            update={
                field: getattr(profile, field)
                if field in profile.model_fields_set
                else getattr(fresh, field)
                for field in ("university", "faculty", "education_level", "education_entries")
            }
        )

    min_exp_val = max(0.0, float(payload.min_experience_years or 0.0))
    clamped_score = apply_experience_penalty(
        overall_score,
        exp_years=profile.experience_months / 12.0,
        min_experience_years=min_exp_val,
    )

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

    doc_tip_titles = set(ISSUE_TITLES_TH.values())
    new_tips = [t for t in prev.tips if t.title in doc_tip_titles]
    new_tips.extend(build_skill_gap_tips(hard_skills, soft_skills))

    fill_address_street(prev.applicationForm)
    return ScanReport(
        score=clamped_score,
        grade=score_to_grade(clamped_score),  # type: ignore[arg-type]
        atsPassed=prev.atsPassed if not has_job else (ats_score >= 60 and clamped_score >= 70),
        metrics=build_scan_metrics(ats_score, keyword_score, bullet_audit.score),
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
    """Unified endpoint scanning a resume against job criteria and HR decision rules."""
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
    """Scan multiple resumes in one request (optionally with per-file criteria) and return a ranked leaderboard."""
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


@router.post("/ai/recommend-jobs", response_model=RecommendJobsResponse)
async def recommend_matching_jobs(payload: RecommendJobsRequest) -> RecommendJobsResponse:
    """Fast pure-local job recommender (< 20ms) across all synced company jobs."""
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

    items, total = recommend_jobs_exact_criteria(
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
