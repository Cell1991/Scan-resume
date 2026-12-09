from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.schemas.scan import (
    ScanInfoRow,
    ScanMetric,
    ScanReport,
    ScanTip,
    TipLevel,
)
from app.services.ats_scorer import (
    compute_ats_match,
    evaluate_bullet_impact,
    extract_all_resume_skills,
)
from app.services.file_validator import FileValidationError, validate_upload_bytes
from app.services.pdf_parser import parse_resume_bytes

router = APIRouter()

ISSUE_TITLES_TH: dict[str, str] = {
    "SCANNED_PDF": "ไฟล์เป็นรูปภาพสแกน (ATS อ่านไม่ได้)",
    "BROKEN_ENCODING": "พบรหัสฟอนต์ผิดเพี้ยน",
    "CONTACT_IN_HEADER_FOOTER": "ข้อมูลติดต่ออยู่ใน Header/Footer",
    "MISSING_CONTACT_INFO": "ข้อมูลติดต่อไม่ครบถ้วน",
    "MULTI_COLUMN_LAYOUT": "จัดหน้าแบบหลายคอลัมน์",
    "TABLES_DETECTED": "พบการใช้ตารางในเรซูเม่",
    "IMAGES_DETECTED": "พบรูปภาพหรือกราฟิกในเอกสาร",
    "MISSING_STANDARD_SECTIONS": "ขาดหัวข้อมาตรฐานของเรซูเม่",
    "EXCESSIVE_PAGE_COUNT": "จำนวนหน้าเกินเกณฑ์แนะนำ",
    "LOW_WORD_COUNT": "เนื้อหาสั้นเกินไป",
    "HIGH_WORD_COUNT": "เนื้อหายาวเกินไป",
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


@router.post("/scan", response_model=ScanReport)
async def scan_resume(
    file: UploadFile = File(...),
    job_title: str = Form(""),
    job_description: str = Form(""),
) -> ScanReport:
    """Unified endpoint connecting frontend ResumeScanner directly to Phase 1+2 backend."""
    content = await file.read()
    try:
        validated = validate_upload_bytes(content=content, filename=file.filename)
    except FileValidationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    parsed = parse_resume_bytes(content=validated.content, filename=validated.filename)
    ats_score = parsed.ats_check.ats_readability_score
    bullet_audit = evaluate_bullet_impact(parsed.bullets, parsed.raw_text)

    combined_jd = f"{job_title.strip()}\n{job_description.strip()}".strip()
    has_job = bool(combined_jd)

    matched: list[str] | None = None
    missing: list[str] | None = None

    if has_job:
        gap = compute_ats_match(parsed.raw_text, combined_jd)
        matched = gap.matched_hard_skills + gap.matched_soft_skills
        missing = gap.missing_hard_skills + gap.missing_soft_skills
        has_jd_skills = len(matched) + len(missing) > 0
        keyword_score = round(gap.match_score) if has_jd_skills else 70
        overall_score = round(
            0.40 * ats_score + 0.40 * keyword_score + 0.20 * bullet_audit.score
        )
    else:
        found_skills = extract_all_resume_skills(parsed.raw_text)
        keyword_score = min(100, 40 + len(found_skills) * 8)
        overall_score = round(
            0.55 * ats_score + 0.25 * keyword_score + 0.20 * bullet_audit.score
        )

    ats_passed = parsed.ats_check.is_ats_friendly and (
        overall_score >= 70 if has_job else True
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
    ]

    tips: list[ScanTip] = [
        ScanTip(
            level=SEVERITY_TO_TIP_LEVEL[issue.severity],
            title=ISSUE_TITLES_TH.get(issue.code, issue.code),
            body=f"{issue.message} — {issue.recommendation}",
        )
        for issue in parsed.ats_check.issues
    ]

    if missing:
        tips.append(
            ScanTip(
                level="fix",
                title=f"เพิ่มคีย์เวิร์ดที่ตรงกับตำแหน่ง ({len(missing)} คำ)",
                body=f"รายละเอียดงานระบุทักษะเหล่านี้แต่ยังไม่พบในเรซูเม่: {', '.join(missing[:8])}",
            )
        )

    if parsed.bullets and bullet_audit.quantified_count == 0:
        tips.append(
            ScanTip(
                level="suggest",
                title="เพิ่มตัวเลขวัดผลลัพธ์ (Google XYZ)",
                body="ยังไม่พบตัวเลขชี้วัดผลลัพธ์ในหัวข้อย่อย ลองระบุเป็น %, จำนวนผู้ใช้งาน, หรือเวลาที่ลดลง เช่น 'ลดเวลาประมวลผลลง 35%'",
            )
        )

    if bullet_audit.weak_phrase_count > 0:
        tips.append(
            ScanTip(
                level="suggest",
                title="เปลี่ยนคำกริยาให้ทรงพลังขึ้น",
                body="พบวลีเชิงรับ เช่น 'Responsible for' หรือ 'รับผิดชอบ' แนะนำให้ขึ้นต้นด้วย Action Verbs เช่น Architected, Engineered, พัฒนา, ออกแบบ",
            )
        )

    return ScanReport(
        score=max(0, min(100, overall_score)),
        atsPassed=ats_passed,
        metrics=metrics,
        info=info,
        matched=matched,
        missing=missing,
        tips=tips,
    )
