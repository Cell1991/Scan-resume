import json
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.schemas.scan import (
    KeywordComparisonItem,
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
    compute_ats_match,
    evaluate_bullet_impact,
    extract_all_resume_skills,
    get_skills_catalog,
    match_explicit_criteria,
)
from app.services.file_validator import FileValidationError, validate_upload_bytes
from app.services.llm_client import generate_deterministic_critique
from app.services.pdf_parser import parse_resume_bytes
from app.services.section_parser import extract_bullets, segment_sections

router = APIRouter()

ISSUE_TITLES_TH: dict[str, str] = {
    "SCANNED_PDF": "ไฟล์เป็นรูปภาพ (ATS อ่านข้อความไม่ได้)",
    "IMAGE_ONLY_PAGES": "บางหน้าเป็นรูปภาพล้วน (ATS อ่านไม่ได้)",
    "BROKEN_ENCODING": "พบรหัสฟอนต์ผิดเพี้ยนในเอกสาร",
    "CONTACT_IN_HEADER_FOOTER": "ข้อมูลติดต่ออยู่ใน Header/Footer",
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
    "mixed": "ไทย / อังกฤษ",
    "unknown": "ไม่ระบุ",
}

TEXT_SOURCE_LABEL: dict[str, str] = {
    "text": "ข้อความในไฟล์",
    "ocr": "OCR (อ่านจากภาพ)",
    "mixed": "ข้อความในไฟล์ + OCR",
    "none": "อ่านข้อความไม่ได้",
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


@router.post("/scan", response_model=ScanReport)
async def scan_resume(
    file: UploadFile = File(...),
    job_title: str = Form(""),
    job_description: str = Form(""),
    required_hard_skills: str = Form(""),
    required_soft_skills: str = Form(""),
) -> ScanReport:
    """Unified endpoint connecting frontend ResumeScanner directly to Phase 1-3 backend."""
    content = await file.read()
    try:
        validated = validate_upload_bytes(content=content, filename=file.filename)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    # Parsing (and OCR) is CPU-bound: run it off the event loop so other requests aren't blocked.
    parsed = await run_in_threadpool(
        parse_resume_bytes, content=validated.content, filename=validated.filename
    )
    ats_score = parsed.ats_check.ats_readability_score
    bullet_audit = evaluate_bullet_impact(parsed.bullets, parsed.raw_text)

    explicit_hard = _parse_skill_list_field(required_hard_skills)
    explicit_soft = _parse_skill_list_field(required_soft_skills)
    has_explicit_criteria = bool(explicit_hard or explicit_soft)
    has_jd_text = bool(job_description.strip() or job_title.strip())
    has_job = has_explicit_criteria or has_jd_text

    matched: list[str] | None = None
    missing: list[str] | None = None
    hard_skills: SkillGroupBreakdown | None = None
    soft_skills: SkillGroupBreakdown | None = None
    keyword_comparison: list[KeywordComparisonItem] | None = None

    gap: SkillGapResult | None = None
    if has_explicit_criteria:
        gap = match_explicit_criteria(parsed.raw_text, explicit_hard, explicit_soft)
    elif has_jd_text:
        # Match against job_description directly if provided (avoids diluting skill-only criteria with job_title words)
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
        keyword_score = round(gap.match_score) if has_jd_keywords else 70
        overall_score = round(
            0.40 * ats_score + 0.40 * keyword_score + 0.20 * bullet_audit.score
        )
    else:
        found_skills = extract_all_resume_skills(parsed.raw_text)
        keyword_score = min(100, 40 + len(found_skills) * 8)
        overall_score = round(
            0.55 * ats_score + 0.25 * keyword_score + 0.20 * bullet_audit.score
        )

    clamped_score = max(0, min(100, overall_score))
    ats_passed = parsed.ats_check.is_ats_friendly and (
        clamped_score >= 70 if has_job else True
    )

    critique = generate_deterministic_critique(
        resume_text=parsed.raw_text,
        job_description=job_description.strip() or ", ".join(explicit_hard + explicit_soft),
    )

    metrics = [
        ScanMetric(label="โครงสร้าง ATS", value=ats_score),
        ScanMetric(label="คีย์เวิร์ดและทักษะ", value=keyword_score),
        ScanMetric(label="Action Verbs และผลลัพธ์", value=bullet_audit.score),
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
        ScanInfoRow(label="เบอร์โทร", value=parsed.contact.phone or "ไม่พบ"),
        ScanInfoRow(
            label="จำนวนหน้า / คำ",
            value=f"{parsed.metadata.page_count} หน้า · ~{parsed.metadata.word_count} คำ",
        ),
        ScanInfoRow(
            label="ภาษาเอกสาร",
            value=LANG_LABEL.get(parsed.metadata.detected_language, "ไม่ระบุ"),
        ),
        ScanInfoRow(
            label="วิธีอ่านข้อความ",
            value=TEXT_SOURCE_LABEL.get(parsed.metadata.text_source, "ไม่ระบุ"),
        ),
    ]

    if parsed.metadata.ocr_engine:
        engine_label = _format_ocr_engine_label(parsed.metadata.ocr_engine)
        if parsed.metadata.ocr_confidence is not None:
            pct = parsed.metadata.ocr_confidence * 100.0
            engine_label = f"{engine_label} ({pct:.1f}%)"
        info.append(ScanInfoRow(label="ระบบ OCR", value=engine_label))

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
                title=f"เสริมทักษะเทคนิค (Hard Skill) ที่ยังขาด {len(missing_hard)} รายการ",
                body=(
                    f"ตำแหน่งงานนี้มองหาทักษะ {', '.join(missing_hard[:8])} ซึ่งยังไม่พบในเรซูเม่ "
                    "หากคุณเคยใช้งานหรือทำโปรเจกต์ด้วยเครื่องมือเหล่านี้ แนะนำให้ใส่ชื่อคำเหล่านี้ตรงๆ ทั้งในหมวด Skills และในคำอธิบายโปรเจกต์"
                ),
            )
        )

    if soft_skills and soft_skills.missing:
        missing_soft = soft_skills.missing
        tips.append(
            ScanTip(
                level="suggest",
                title=f"สะท้อนทักษะการทำงาน (Soft Skill) เพิ่มอีก {len(missing_soft)} ด้าน",
                body=(
                    f"ยังไม่พบคีย์เวิร์ดหรือบริบทของ {', '.join(missing_soft[:6])} "
                    "แทนที่จะเขียนลอยๆ เป็นคำศัพท์ แนะนำให้สอดแทรกไว้ในผลงาน เช่น \"ทำงานร่วมกับทีม Design และ Backend แบบ Agile\" หรือ \"แก้ปัญหาคอขวดของระบบ...\""
                ),
            )
        )

    if not hard_skills and not soft_skills and missing:
        tips.append(
            ScanTip(
                level="fix",
                title=f"เพิ่มคีย์เวิร์ดที่ตรงกับเกณฑ์ ({len(missing)} คำ)",
                body=f"เกณฑ์ระบุทักษะเหล่านี้แต่ยังไม่พบในเรซูเม่: {', '.join(missing[:8])}",
            )
        )

    for q_tip in critique.quantification_tips[:1]:
        tips.append(
            ScanTip(
                level="suggest",
                title="เติมตัวเลขวัดผลลัพธ์ให้โดดเด่น (สูตร Google XYZ)",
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
        extractedText=parsed.raw_text,
        ocrEngine=parsed.metadata.ocr_engine,
        ocrConfidence=parsed.metadata.ocr_confidence,
    )
