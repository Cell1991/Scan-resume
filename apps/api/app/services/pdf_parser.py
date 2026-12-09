"""Layout-aware PDF/DOCX resume parsing and deterministic ATS readability audit.

References:
- PyMuPDF (Artifex) block/coordinate layout extraction & barrier reading order
- Jobscan & Harvard Mignone Center for Career Success ATS formatting standards
"""

from dataclasses import dataclass, field
import io
import math
import re

from docx import Document
import fitz  # PyMuPDF

from app.schemas.scan import (
    AtsIssue,
    AtsLayoutCheck,
    ContactInfo,
    DocumentMetadata,
    ParsedResume,
)
from app.services.section_parser import (
    detect_language,
    estimate_word_count,
    extract_bullets,
    extract_contact_info,
    normalize_text,
    segment_sections,
)

SHORT_RIGHT_METADATA_RE = re.compile(
    r"^(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?"
    r"(?:19|20)\d{2}\s*[-–—to]+\s*(?:present|current|now|(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+)?(?:19|20)\d{2})$",
    re.IGNORECASE,
)


@dataclass
class _ExtractionArtifacts:
    raw_text: str
    body_text: str
    header_footer_text: str
    page_count: int
    has_multi_column: bool = False
    has_tables: bool = False
    has_images: bool = False
    has_broken_encoding: bool = False
    is_scanned_pdf: bool = False
    fonts: list[str] = field(default_factory=list)


def parse_resume_bytes(content: bytes, filename: str) -> ParsedResume:
    """Parse validated PDF/DOCX/Image resume bytes into structured text, sections, and ATS audit."""
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        file_type = "pdf"
        artifacts = _extract_pdf(content)
    elif lower_name.endswith(".docx"):
        file_type = "docx"
        artifacts = _extract_docx(content)
    else:
        file_type = "image"
        artifacts = _ExtractionArtifacts(
            raw_text="",
            body_text="",
            header_footer_text="",
            page_count=1,
            has_images=True,
            is_scanned_pdf=True,
        )

    normalized_raw = normalize_text(artifacts.raw_text)
    normalized_body = normalize_text(artifacts.body_text)
    normalized_hf = normalize_text(artifacts.header_footer_text)

    contact_full = extract_contact_info(normalized_raw)
    contact_body = extract_contact_info(normalized_body)
    contact_hf = extract_contact_info(normalized_hf)

    has_header_footer_contact = bool(
        (contact_hf.email and not contact_body.email)
        or (contact_hf.phone and not contact_body.phone)
    )

    sections, detected_headings, missing_sections = segment_sections(normalized_raw)
    bullets = extract_bullets(sections, normalized_raw)
    word_count = estimate_word_count(normalized_raw)
    char_count = len(normalized_raw)
    language = detect_language(normalized_raw)

    ats_check = _build_ats_audit(
        artifacts=artifacts,
        contact=contact_full,
        has_header_footer_contact=has_header_footer_contact,
        missing_sections=missing_sections,
        word_count=word_count,
    )

    metadata = DocumentMetadata(
        filename=filename,
        file_type=file_type,
        file_size_bytes=len(content),
        page_count=artifacts.page_count,
        word_count=word_count,
        char_count=char_count,
        bullet_count=len(bullets),
        detected_language=language,
        fonts=artifacts.fonts,
    )

    return ParsedResume(
        raw_text=normalized_raw,
        ats_check=ats_check,
        metadata=metadata,
        contact=contact_full,
        sections=sections,
        detected_headings=detected_headings,
        missing_standard_sections=missing_sections,
        bullets=bullets,
    )


def _detect_column_split(
    text_blocks: list[tuple[float, float, float, float, str]],
    page_width: float,
    page_height: float,
) -> float | None:
    """Detect whether a page uses a genuine multi-column layout (sidebar or 50/50).

    Returns the x-coordinate split boundary if multi-column is confirmed, else None.
    Carefully ignores right-aligned single-line dates/locations common in single-column resumes.
    """
    if page_width <= 0 or page_height <= 0:
        return None

    # Exclude extreme top/bottom header/footer margins
    body_blocks = [
        b for b in text_blocks
        if b[3] > page_height * 0.08 and b[1] < page_height * 0.92
    ]
    if len(body_blocks) < 2:
        return None

    best_split: float | None = None
    best_overlap_mass = 0

    for ratio in (0.33, 0.38, 0.44, 0.50):
        split_x = page_width * ratio
        left_blocks = [b for b in body_blocks if b[2] <= split_x + 8.0]
        right_blocks = [b for b in body_blocks if b[0] >= split_x - 8.0]
        if not left_blocks or not right_blocks:
            continue

        substantial_pairs = 0
        left_chars = 0
        right_chars = 0

        for lb in left_blocks:
            for rb in right_blocks:
                y_overlap = min(lb[3], rb[3]) - max(lb[1], rb[1])
                if y_overlap <= 4.0:
                    continue

                # Filter out single-line right-aligned dates/locations (e.g. "2022 - Present")
                rb_lines = [ln for ln in rb[4].splitlines() if ln.strip()]
                rb_text = " ".join(rb_lines)
                if len(rb_lines) <= 1 and (
                    len(rb_text) <= 32 or SHORT_RIGHT_METADATA_RE.match(rb_text)
                ):
                    continue

                lb_lines = [ln for ln in lb[4].splitlines() if ln.strip()]
                lb_text = " ".join(lb_lines)
                if len(lb_lines) <= 1 and len(lb_text) <= 20:
                    continue

                substantial_pairs += 1
                left_chars += len(lb_text)
                right_chars += len(rb_text)

        if substantial_pairs >= 1 and left_chars >= 40 and right_chars >= 40:
            mass = left_chars + right_chars
            if mass > best_overlap_mass:
                best_overlap_mass = mass
                best_split = split_x

    return best_split


def _reconstruct_page_reading_order(
    text_blocks: list[tuple[float, float, float, float, str]],
    split_x: float | None,
) -> str:
    """Reconstruct natural reading order using barrier/band partitioning when multi-column."""
    if not text_blocks:
        return ""

    if split_x is None:
        ordered = sorted(text_blocks, key=lambda b: (round(b[1] / 4.0), b[0]))
        return "\n".join(b[4].strip() for b in ordered if b[4].strip())

    # Partition into horizontal bands separated by full-width barrier blocks
    sorted_by_y = sorted(text_blocks, key=lambda b: (b[1], b[0]))
    output_chunks: list[str] = []
    band_left: list[tuple[float, float, float, float, str]] = []
    band_right: list[tuple[float, float, float, float, str]] = []

    def _flush_band() -> None:
        if band_left:
            for b in sorted(band_left, key=lambda item: (item[1], item[0])):
                output_chunks.append(b[4].strip())
            band_left.clear()
        if band_right:
            for b in sorted(band_right, key=lambda item: (item[1], item[0])):
                output_chunks.append(b[4].strip())
            band_right.clear()

    for block in sorted_by_y:
        x0, _, x1, _, text = block
        if not text.strip():
            continue
        is_barrier = x0 < split_x - 10.0 and x1 > split_x + 10.0
        if is_barrier:
            _flush_band()
            output_chunks.append(text.strip())
        elif x1 <= split_x + 10.0:
            band_left.append(block)
        else:
            band_right.append(block)

    _flush_band()
    return "\n".join(output_chunks)


def _has_broken_encoding(text: str) -> bool:
    """Detect broken ToUnicode CMap / replacement glyphs common in non-ATS PDF exports."""
    if not text:
        return False
    replacement_count = text.count("\ufffd")
    pua_count = sum(1 for ch in text if "\ue000" <= ch <= "\uf8ff")
    return replacement_count >= 3 or (pua_count / max(len(text), 1)) > 0.02


def _extract_pdf(content: bytes) -> _ExtractionArtifacts:
    doc = fitz.open(stream=content, filetype="pdf")
    try:
        page_count = len(doc)
        all_pages_text: list[str] = []
        body_pages_text: list[str] = []
        hf_pages_text: list[str] = []

        has_multi_column = False
        has_tables = False
        has_images = False
        font_names: set[str] = set()

        for page in doc:
            rect = page.rect
            blocks = page.get_text("blocks")
            text_blocks: list[tuple[float, float, float, float, str]] = []

            for b in blocks:
                x0, y0, x1, y1, text, _, block_type = b
                if block_type == 0 and isinstance(text, str) and text.strip():
                    text_blocks.append((x0, y0, x1, y1, text))
                elif block_type == 1:
                    has_images = True

            if page.get_images(full=False):
                has_images = True

            for font_entry in page.get_fonts(full=False):
                if len(font_entry) >= 4 and font_entry[3]:
                    # Strip subset prefix like "ABCDEE+Calibri" -> "Calibri"
                    clean_font = str(font_entry[3]).split("+")[-1]
                    font_names.add(clean_font)

            try:
                tables = page.find_tables()
                if tables and len(tables.tables) > 0:
                    has_tables = True
            except Exception:
                pass

            split_x = _detect_column_split(text_blocks, rect.width, rect.height)
            if split_x is not None:
                has_multi_column = True

            page_text = _reconstruct_page_reading_order(text_blocks, split_x)
            all_pages_text.append(page_text)

            # Separate extreme top/bottom 8% margin zones for header/footer contact audit
            body_blocks = [
                b for b in text_blocks
                if b[3] > rect.height * 0.08 and b[1] < rect.height * 0.92
            ]
            hf_blocks = [
                b for b in text_blocks
                if b[3] <= rect.height * 0.08 or b[1] >= rect.height * 0.92
            ]
            body_pages_text.append(
                _reconstruct_page_reading_order(body_blocks, split_x)
            )
            hf_pages_text.append(
                "\n".join(b[4].strip() for b in hf_blocks if b[4].strip())
            )

        raw_text = "\n\n".join(t for t in all_pages_text if t).strip()
        body_text = "\n\n".join(t for t in body_pages_text if t).strip()
        hf_text = "\n".join(t for t in hf_pages_text if t).strip()

        chars_per_page = len(raw_text) / max(page_count, 1)
        is_scanned_pdf = chars_per_page < 50

        return _ExtractionArtifacts(
            raw_text=raw_text,
            body_text=body_text,
            header_footer_text=hf_text,
            page_count=page_count,
            has_multi_column=has_multi_column,
            has_tables=has_tables,
            has_images=has_images,
            has_broken_encoding=_has_broken_encoding(raw_text),
            is_scanned_pdf=is_scanned_pdf,
            fonts=sorted(font_names),
        )
    finally:
        doc.close()


def _extract_docx(content: bytes) -> _ExtractionArtifacts:
    doc = Document(io.BytesIO(content))

    body_lines: list[str] = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

    # Extract table cell text too (deduplicating merged cells by XML element identity)
    has_tables = len(doc.tables) > 0
    for table in doc.tables:
        for row in table.rows:
            seen_cells: set[int] = set()
            row_values: list[str] = []
            for cell in row.cells:
                cell_id = id(cell._tc)
                if cell_id in seen_cells:
                    continue
                seen_cells.add(cell_id)
                cell_text = cell.text.strip()
                if cell_text:
                    row_values.append(cell_text)
            if row_values:
                body_lines.append(" | ".join(row_values))

    # Extract DOCX Word Headers & Footers separately (ATS parsers often skip these zones)
    hf_lines: list[str] = []
    for section in doc.sections:
        for container in (section.header, section.footer):
            if container is None:
                continue
            for p in container.paragraphs:
                if p.text.strip():
                    hf_lines.append(p.text.strip())

    has_images = len(doc.inline_shapes) > 0

    body_text = "\n".join(body_lines).strip()
    hf_text = "\n".join(hf_lines).strip()
    raw_text = "\n".join(chunk for chunk in (hf_text, body_text) if chunk).strip()

    # Estimate page count via explicit breaks or standard ~450 words/page heuristic
    word_est = estimate_word_count(raw_text)
    explicit_breaks = sum(
        1 for p in doc.paragraphs if "<w:br w:type=\"page\"" in p._p.xml
    )
    page_count = max(1, explicit_breaks + 1, math.ceil(word_est / 450) if word_est else 1)

    fonts: set[str] = set()
    for p in doc.paragraphs:
        for run in p.runs:
            if run.font and run.font.name:
                fonts.add(run.font.name)

    return _ExtractionArtifacts(
        raw_text=raw_text,
        body_text=body_text,
        header_footer_text=hf_text,
        page_count=page_count,
        has_multi_column=False,
        has_tables=has_tables,
        has_images=has_images,
        has_broken_encoding=_has_broken_encoding(raw_text),
        is_scanned_pdf=False,
        fonts=sorted(fonts),
    )


def _build_ats_audit(
    artifacts: _ExtractionArtifacts,
    contact: ContactInfo,
    has_header_footer_contact: bool,
    missing_sections: list[str],
    word_count: int,
) -> AtsLayoutCheck:
    score = 100
    issues: list[AtsIssue] = []

    if artifacts.is_scanned_pdf:
        score -= 80
        issues.append(
            AtsIssue(
                code="SCANNED_PDF",
                severity="critical",
                message="ไม่พบข้อความที่เลือกได้ในไฟล์ (คาดว่าเป็น PDF แบบสแกนหรือรูปภาพ)",
                recommendation="ส่งออกเรซูเม่จาก Word, Google Docs หรือ LaTeX โดยตรง เพื่อให้ระบบ ATS อ่านข้อความได้",
            )
        )

    if artifacts.has_broken_encoding:
        score -= 40
        issues.append(
            AtsIssue(
                code="BROKEN_ENCODING",
                severity="critical",
                message="พบอักขระหรือรหัสฟอนต์ผิดเพี้ยน (ToUnicode CMap ไม่สมบูรณ์)",
                recommendation="เปลี่ยนไปใช้ฟอนต์มาตรฐาน (เช่น Sarabun, TH Sarabun New, Arial, Calibri) แล้วส่งออก PDF ใหม่",
            )
        )

    if has_header_footer_contact:
        score -= 20
        issues.append(
            AtsIssue(
                code="CONTACT_IN_HEADER_FOOTER",
                severity="critical",
                message="พบอีเมลหรือเบอร์โทรเฉพาะในส่วนหัว/ท้ายกระดาษ (Header/Footer)",
                recommendation="ย้ายข้อมูลติดต่อมาไว้ในเนื้อหาหลักด้านบนสุดของหน้าแรก เพราะระบบ ATS จำนวนมากข้ามส่วน Header/Footer",
            )
        )

    if not artifacts.is_scanned_pdf and (not contact.email or not contact.phone):
        missing_fields = [
            name
            for name, value in (("อีเมล", contact.email), ("เบอร์โทรศัพท์", contact.phone))
            if not value
        ]
        score -= 15
        issues.append(
            AtsIssue(
                code="MISSING_CONTACT_INFO",
                severity="warning",
                message=f"ไม่พบข้อมูลติดต่อ ({', '.join(missing_fields)}) ในเนื้อหาเรซูเม่",
                recommendation="ระบุอีเมลและเบอร์โทรศัพท์เป็นข้อความปกติที่ด้านบนสุดของหน้าแรก (หลีกเลี่ยงการใส่ในรูปไอคอน)",
            )
        )

    if artifacts.has_multi_column:
        score -= 15
        issues.append(
            AtsIssue(
                code="MULTI_COLUMN_LAYOUT",
                severity="warning",
                message="ตรวจพบการจัดหน้าแบบหลายคอลัมน์ ซึ่งอาจทำให้ลำดับการอ่านของ ATS สลับกัน",
                recommendation="แนะนำให้ใช้การจัดหน้าแบบคอลัมน์เดียว (Single-column) เพื่อความแม่นยำสูงสุดในการสแกน",
            )
        )

    if artifacts.has_tables:
        score -= 10
        issues.append(
            AtsIssue(
                code="TABLES_DETECTED",
                severity="warning",
                message="ตรวจพบการใช้ตาราง (Tables) ในโครงสร้างเอกสาร",
                recommendation="เปลี่ยนโครงสร้างตารางเป็นย่อหน้าปกติหรือรายการ Bullet เพื่อไม่ให้ตัวแกะ ATS อ่านข้อความสลับช่อง",
            )
        )

    if artifacts.has_images:
        score -= 5
        issues.append(
            AtsIssue(
                code="IMAGES_DETECTED",
                severity="info",
                message="ตรวจพบรูปภาพหรือกราฟิกแทรกในเอกสาร",
                recommendation="ตรวจสอบให้แน่ใจว่าไม่ได้ซ่อนข้อมูลสำคัญ (เช่น ทักษะหรือข้อมูลติดต่อ) ไว้ในรูปภาพหรือแถบกราฟ",
            )
        )

    if not artifacts.is_scanned_pdf and missing_sections:
        penalty = min(20, len(missing_sections) * 10)
        score -= penalty
        issues.append(
            AtsIssue(
                code="MISSING_STANDARD_SECTIONS",
                severity="warning",
                message=f"ไม่พบหัวข้อมาตรฐานที่ระบบ ATS มองหา: {', '.join(missing_sections)}",
                recommendation="ใช้ชื่อหัวข้อมาตรฐาน เช่น Experience, Education, Skills หรือ ประสบการณ์ทำงาน, การศึกษา, ทักษะ",
            )
        )

    if artifacts.page_count > 2:
        score -= 10
        issues.append(
            AtsIssue(
                code="EXCESSIVE_PAGE_COUNT",
                severity="warning",
                message=f"เรซูเม่มีความยาว {artifacts.page_count} หน้า",
                recommendation="ควรกระชับเนื้อหาให้อยู่ใน 1 หน้า (สำหรับผู้เริ่มต้น) หรือไม่เกิน 2 หน้า",
            )
        )

    if not artifacts.is_scanned_pdf and word_count < 120:
        score -= 10
        issues.append(
            AtsIssue(
                code="LOW_WORD_COUNT",
                severity="warning",
                message=f"เรซูเม่มีเนื้อหาค่อนข้างน้อย (~{word_count} คำ) อาจมีคีย์เวิร์ดไม่พอสำหรับระบบคัดกรอง",
                recommendation="เพิ่มรายละเอียดผลงาน ทักษะที่ใช้ และตัวเลขวัดผลในแต่ละประสบการณ์ทำงาน",
            )
        )
    elif word_count > 1200:
        score -= 5
        issues.append(
            AtsIssue(
                code="HIGH_WORD_COUNT",
                severity="info",
                message=f"เรซูเม่มีเนื้อหาค่อนข้างหนาแน่น (~{word_count} คำ)",
                recommendation="สรุปแต่ละหัวข้อย่อยให้กระชับ 1–2 บรรทัดโดยเน้นผลลัพธ์ที่วัดได้",
            )
        )

    clamped_score = max(0, min(100, score))
    has_critical = any(issue.severity == "critical" for issue in issues)
    is_ats_friendly = clamped_score >= 70 and not has_critical

    return AtsLayoutCheck(
        is_ats_friendly=is_ats_friendly,
        page_count=artifacts.page_count,
        warnings=[issue.message for issue in issues if issue.severity in ("critical", "warning")],
        ats_readability_score=clamped_score,
        is_scanned_pdf=artifacts.is_scanned_pdf,
        has_multi_column=artifacts.has_multi_column,
        has_tables=artifacts.has_tables,
        has_images=artifacts.has_images,
        has_header_footer_contact=has_header_footer_contact,
        has_broken_encoding=artifacts.has_broken_encoding,
        issues=issues,
    )
