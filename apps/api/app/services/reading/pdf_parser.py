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

from app.core.config import get_settings
from app.schemas.scan import (
    AtsIssue,
    AtsLayoutCheck,
    ContactInfo,
    DocumentMetadata,
    ParsedResume,
)
from app.services.reading.ocr import (
    OcrUnavailableError,
    LOW_RES_LONG_SIDE,
    image_long_side,
    image_to_pdf_document,
    ocr_page,
)
from app.services.extraction.section_parser import (
    detect_language,
    estimate_word_count,
    extract_bullets,
    extract_contact_info,
    is_plausible_name,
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
    candidate_name_hint: str | None = None
    has_multi_column: bool = False
    has_tables: bool = False
    has_images: bool = False
    has_broken_encoding: bool = False
    is_scanned_pdf: bool = False
    fonts: list[str] = field(default_factory=list)
    link_uris: list[str] = field(default_factory=list)
    # 1-based numbers of pages whose text came from OCR instead of the native text layer
    ocr_pages: list[int] = field(default_factory=list)
    ocr_unavailable: bool = False
    ocr_engine: str | None = None
    ocr_confidence: float | None = None
    # Uploaded image was smaller than ocr.LOW_RES_LONG_SIDE (it is enlarged before OCR)
    low_resolution_image: bool = False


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
        artifacts = _extract_image(content)

    normalized_raw = normalize_text(artifacts.raw_text)
    normalized_body = normalize_text(artifacts.body_text)
    normalized_hf = normalize_text(artifacts.header_footer_text)

    contact_full = extract_contact_info(
        normalized_raw,
        name_hint=artifacts.candidate_name_hint,
        link_uris=artifacts.link_uris,
    )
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
        text_source=_text_source(artifacts, has_text=bool(normalized_raw)),
        ocr_page_count=len(artifacts.ocr_pages),
        ocr_engine=artifacts.ocr_engine,
        ocr_confidence=artifacts.ocr_confidence,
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


def _text_source(artifacts: _ExtractionArtifacts, has_text: bool) -> str:
    if not has_text:
        return "none"
    if not artifacts.ocr_pages:
        return "text"
    if len(artifacts.ocr_pages) >= artifacts.page_count:
        return "ocr"
    return "mixed"


def _extract_pdf_name_hint(
    page: fitz.Page,
    ocr_dict: dict | None = None,
    page_height: float | None = None,
) -> str | None:
    """Find the largest-font plausible person name in the upper 38% of page 1,
    joining stacked surname / nickname lines immediately below it.
    """
    if ocr_dict is not None:
        page_dict = ocr_dict
    else:
        try:
            page_dict = page.get_text("dict")
        except Exception:
            return None

    height = page_height or page.rect.height
    max_y = height * 0.38
    # 11 pt on an A4 page. An uploaded image becomes a page sized at 300 DPI, which is much
    # smaller than A4 in points, so the same visual size reads as fewer points: scale it.
    min_size = 11.0 * min(1.0, height / 842.0) if height > 0 else 11.0
    lines_info: list[tuple[float, float, float, float, float, str]] = []

    for block in page_dict.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            bbox = line.get("bbox", (0, 0, 0, 0))
            if bbox[1] > max_y:
                continue
            spans = line.get("spans", [])
            if not spans:
                continue
            line_text = "".join(s.get("text", "") for s in spans).strip()
            max_size = max((float(s.get("size", 0)) for s in spans), default=0.0)
            if max_size >= min_size and line_text:
                lines_info.append(
                    (max_size, float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3]), line_text)
                )

    plausible = [item for item in lines_info if is_plausible_name(item[5])]
    if not plausible:
        return None

    # Pick largest font size, preferring higher up on the page
    plausible.sort(key=lambda item: (item[0], -item[2]), reverse=True)
    best_size, best_x0, best_y0, best_x1, best_y1, _ = plausible[0]
    best_cx = (best_x0 + best_x1) / 2.0

    def _is_standalone_nickname_line(txt: str) -> bool:
        stripped = txt.strip()
        return bool(
            (stripped.startswith("(") and stripped.endswith(")"))
            or (stripped.startswith("（") and stripped.endswith("）"))
            or (stripped.startswith('"') and stripped.endswith('"'))
            or (stripped.startswith("'") and stripped.endswith("'"))
        )

    # Check stacked continuation lines immediately above (if surname had larger font) and below (surname / nickname)
    selected: list[tuple[float, float, float, float, float, str]] = [plausible[0]]

    # Look immediately above first
    above_candidates = sorted(
        (item for item in plausible if item[4] <= best_y0 + 6.0 and item is not plausible[0]),
        key=lambda item: item[4],
        reverse=True,
    )
    cur_y0 = best_y0
    for item in above_candidates:
        if len(selected) >= 3:
            break
        size, x0, y0, x1, y1, text = item
        vertical_gap = cur_y0 - y1
        cx = (x0 + x1) / 2.0
        aligned = abs(x0 - best_x0) <= 60.0 or abs(cx - best_cx) <= 60.0
        min_ratio = 0.35 if _is_standalone_nickname_line(text) else 0.68
        if -6.0 <= vertical_gap <= best_size * 1.8 and size >= best_size * min_ratio and aligned:
            combined = " ".join([text, *(s[5] for s in selected)])
            if is_plausible_name(combined):
                selected.insert(0, item)
                cur_y0 = y0

    # Look immediately below (also allow smaller parenthesized nickname lines such as '(Cell)' below name)
    cur_y1 = best_y1
    all_below = sorted(
        (
            item
            for item in lines_info
            if item[2] >= cur_y1 - 6.0 and item not in selected
            and (is_plausible_name(item[5]) or _is_standalone_nickname_line(item[5]))
        ),
        key=lambda item: item[2],
    )
    for item in all_below:
        if len(selected) >= 3:
            break
        size, x0, y0, x1, y1, text = item
        vertical_gap = y0 - cur_y1
        cx = (x0 + x1) / 2.0
        aligned = abs(x0 - best_x0) <= 60.0 or abs(cx - best_cx) <= 60.0
        min_ratio = 0.35 if _is_standalone_nickname_line(text) else 0.68
        if -6.0 <= vertical_gap <= best_size * 1.9 and size >= best_size * min_ratio and aligned:
            combined = " ".join([*(s[5] for s in selected), text])
            if is_plausible_name(combined):
                selected.append(item)
                cur_y1 = y1

    # Check same-row standalone nickname right beside any selected name line (e.g. "THANAPHAT   (Cell)")
    for item in lines_info:
        if item in selected or not _is_standalone_nickname_line(item[5]):
            continue
        size, x0, y0, x1, y1, text = item
        if size < max(8.0, best_size * 0.30):
            continue
        for _, sx0, sy0, sx1, sy1, _ in selected:
            y_overlap = min(y1, sy1) - max(y0, sy0)
            if y_overlap > 0 and x0 >= sx0 and (x0 - sx1) <= 260.0:
                combined = " ".join([*(s[5] for s in selected), text])
                if is_plausible_name(combined):
                    selected.append(item)
                    break

    return " ".join(item[5] for item in selected)


def _extract_pdf(content: bytes) -> _ExtractionArtifacts:
    doc = fitz.open(stream=content, filetype="pdf")
    try:
        return _extract_document(doc)
    finally:
        doc.close()


def _extract_image(content: bytes) -> _ExtractionArtifacts:
    """OCR an uploaded image resume through the same layout pipeline as PDFs."""
    doc = image_to_pdf_document(content)
    try:
        artifacts = _extract_document(doc, force_ocr=True)
    finally:
        doc.close()
    artifacts.is_scanned_pdf = True
    long_side = image_long_side(content)
    artifacts.low_resolution_image = long_side is not None and long_side < LOW_RES_LONG_SIDE
    return artifacts


def _extract_document(doc: fitz.Document, force_ocr: bool = False) -> _ExtractionArtifacts:
    """Extract text page by page, falling back to OCR for pages without a usable text layer."""
    min_chars = get_settings().ocr_min_chars_per_page
    page_count = len(doc)
    all_pages_text: list[str] = []
    body_pages_text: list[str] = []
    hf_pages_text: list[str] = []

    has_multi_column = False
    has_tables = False
    has_images = False
    font_names: set[str] = set()
    link_uris: list[str] = []
    candidate_name_hint: str | None = None
    native_char_total = 0
    ocr_pages: list[int] = []
    ocr_unavailable = False
    ocr_engines: list[str] = []
    ocr_confidences: list[float] = []
    native_broken_encoding = False

    for page_index, page in enumerate(doc):
        if not force_ocr:
            for link in page.get_links():
                uri = link.get("uri")
                if isinstance(uri, str) and uri.strip() and uri.strip() not in link_uris:
                    link_uris.append(uri.strip())
        rect = page.rect
        eff_width, eff_height = float(rect.width), float(rect.height)
        blocks = page.get_text("blocks")
        text_blocks: list[tuple[float, float, float, float, str]] = []

        for b in blocks:
            x0, y0, x1, y1, text, _, block_type = b
            if block_type == 0 and isinstance(text, str) and text.strip():
                text_blocks.append((x0, y0, x1, y1, text))
            elif block_type == 1 and not force_ocr:
                has_images = True

        native_page_text = "\n".join(b[4] for b in text_blocks)
        page_broken = _has_broken_encoding(native_page_text)
        if page_broken:
            native_broken_encoding = True

        native_chars = sum(len(b[4].strip()) for b in text_blocks)
        native_char_total += native_chars
        ocr_dict: dict | None = None

        # Image-only page (scan, photo, vector outlines) or broken ToUnicode encoding: run OCR.
        if (force_ocr or native_chars < min_chars or page_broken) and not ocr_unavailable:
            try:
                ocr_blocks, ocr_dict = ocr_page(page)
            except OcrUnavailableError:
                ocr_unavailable = True
            else:
                ocr_char_count = sum(len(b[4].strip()) for b in ocr_blocks)
                if ocr_char_count > native_chars or (page_broken and ocr_char_count > 0):
                    text_blocks = ocr_blocks
                    ocr_pages.append(page_index + 1)
                    meta = ocr_dict.get("_ocr_meta") if isinstance(ocr_dict, dict) else None
                    if isinstance(meta, dict):
                        if meta.get("engine"):
                            ocr_engines.append(str(meta["engine"]))
                        if isinstance(meta.get("confidence"), (int, float)):
                            ocr_confidences.append(float(meta["confidence"]))
                        eff_sz = meta.get("effective_page_size")
                        if isinstance(eff_sz, (tuple, list)) and len(eff_sz) == 2 and eff_sz[0] and eff_sz[1]:
                            eff_width, eff_height = float(eff_sz[0]), float(eff_sz[1])
                        if force_ocr:
                            # For uploaded image files, judge embedded photos & tables visually
                            # rather than counting the wrapper page image itself.
                            has_images = has_images or bool(meta.get("has_embedded_photo"))
                            has_tables = has_tables or bool(meta.get("has_visual_tables"))
                else:
                    ocr_dict = None

        if page_index == 0:
            candidate_name_hint = _extract_pdf_name_hint(
                page, ocr_dict=ocr_dict, page_height=eff_height
            )

        if not force_ocr and page.get_images(full=False):
            has_images = True

        for font_entry in page.get_fonts(full=False):
            if len(font_entry) >= 4 and font_entry[3]:
                # Strip subset prefix like "ABCDEE+Calibri" -> "Calibri"
                clean_font = str(font_entry[3]).split("+")[-1]
                font_names.add(clean_font)

        if not force_ocr:
            try:
                tables = page.find_tables()
                if tables and len(tables.tables) > 0:
                    has_tables = True
            except Exception:
                pass

        split_x = _detect_column_split(text_blocks, eff_width, eff_height)
        if split_x is not None:
            has_multi_column = True

        page_text = _reconstruct_page_reading_order(text_blocks, split_x)
        all_pages_text.append(page_text)

        # Separate extreme top/bottom 8% margin zones for header/footer contact audit
        body_blocks = [
            b for b in text_blocks
            if b[3] > eff_height * 0.08 and b[1] < eff_height * 0.92
        ]
        hf_blocks = [
            b for b in text_blocks
            if b[3] <= eff_height * 0.08 or b[1] >= eff_height * 0.92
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

    # "Scanned" describes what a real ATS sees: judged on the native text layer, not OCR output.
    is_scanned_pdf = native_char_total / max(page_count, 1) < min_chars
    ocr_engine = ocr_engines[0] if ocr_engines else None
    ocr_confidence = (
        round(sum(ocr_confidences) / len(ocr_confidences), 4)
        if ocr_confidences
        else None
    )

    return _ExtractionArtifacts(
        raw_text=raw_text,
        body_text=body_text,
        header_footer_text=hf_text,
        page_count=page_count,
        candidate_name_hint=candidate_name_hint,
        has_multi_column=has_multi_column,
        has_tables=has_tables,
        has_images=has_images,
        has_broken_encoding=native_broken_encoding or _has_broken_encoding(raw_text),
        is_scanned_pdf=is_scanned_pdf,
        fonts=sorted(font_names),
        link_uris=link_uris,
        ocr_pages=ocr_pages,
        ocr_unavailable=ocr_unavailable,
        ocr_engine=ocr_engine,
        ocr_confidence=ocr_confidence,
    )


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

    link_uris: list[str] = []
    for rel in doc.part.rels.values():
        if "hyperlink" in getattr(rel, "reltype", "").lower():
            target = getattr(rel, "target_ref", None)
            if isinstance(target, str) and target.strip() and target.strip() not in link_uris:
                link_uris.append(target.strip())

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
        link_uris=link_uris,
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
    ocr_applied = bool(artifacts.ocr_pages)
    # Content checks need text: native text layer, or OCR output when the file is an image.
    has_content = not artifacts.is_scanned_pdf or ocr_applied

    if artifacts.is_scanned_pdf:
        if ocr_applied:
            # OCR read the image successfully: evaluate the actual layout structure fairly
            # (comparable to PDF) and surface an advisory note rather than a -80 cliff penalty.
            issues.append(
                AtsIssue(
                    code="SCANNED_PDF",
                    severity="info",
                    message=(
                        "ไฟล์นี้เป็นรูปภาพหรือภาพสแกน ระบบใช้ Neural OCR อ่านเนื้อหาและประเมินโครงสร้างให้ครบถ้วนแล้ว "
                        "(หมายเหตุ: ATS ของบางบริษัทอาจไม่รองรับไฟล์ภาพโดยตรง)"
                    ),
                    recommendation="หากต้องยื่นสมัครผ่านพอร์ทัลรับสมัครงาน แนะนำให้ส่งออกเป็นไฟล์ PDF แบบมีข้อความจาก Word, Google Docs หรือ LaTeX โดยตรงด้วย",
                )
            )
        else:
            score -= 80
            if artifacts.ocr_unavailable:
                message = (
                    "ไฟล์นี้ไม่มีข้อความที่ระบบคอมพิวเตอร์อ่านได้ (คาดว่าเกิดจากการสแกนหรือบันทึกเป็นไฟล์ภาพ) "
                    "และขณะนี้ระบบ OCR ยังไม่พร้อมใช้งาน จึงวิเคราะห์เนื้อหาไม่ได้"
                )
            else:
                message = (
                    "ไฟล์นี้ไม่มีข้อความที่ระบบคอมพิวเตอร์อ่านได้ และ OCR ก็อ่านข้อความไม่ออก "
                    "(ภาพอาจเบลอ เอียง หรือความละเอียดต่ำเกินไป)"
                )
            issues.append(
                AtsIssue(
                    code="SCANNED_PDF",
                    severity="critical",
                    message=message,
                    recommendation="แนะนำให้ส่งออกเป็น PDF จาก Word, Google Docs หรือ LaTeX โดยตรง (ทดสอบเบื้องต้นโดยลองลากเมาส์คลุมข้อความในไฟล์ ถ้าคลุมได้แสดงว่าใช้งานได้)",
                )
            )
    elif ocr_applied:
        pages = ", ".join(str(n) for n in artifacts.ocr_pages)
        score -= 15
        issues.append(
            AtsIssue(
                code="IMAGE_ONLY_PAGES",
                severity="warning",
                message=f"หน้า {pages} เป็นรูปภาพล้วน ไม่มีข้อความที่ ATS อ่านได้ (ระบบของเราใช้ OCR อ่านแทนเพื่อวิเคราะห์ให้)",
                recommendation="ATS จะข้ามเนื้อหาในหน้าดังกล่าว แนะนำให้สร้างหน้านั้นใหม่เป็นข้อความจริง แทนการแปะภาพสแกนหรือภาพหน้าจอ",
            )
        )

    if artifacts.low_resolution_image and ocr_applied:
        issues.append(
            AtsIssue(
                code="LOW_RESOLUTION_IMAGE",
                severity="warning",
                message="รูปภาพมีความละเอียดต่ำ ระบบขยายภาพก่อนอ่านแล้ว แต่ตัวอักษรเล็ก ๆ (อีเมล เบอร์โทร วรรณยุกต์) อาจยังอ่านผิดได้",
                recommendation="ตรวจข้อมูลติดต่อกับไฟล์ต้นฉบับ หรือขอไฟล์ที่ชัดกว่านี้ (ด้านยาวอย่างน้อย 1600 พิกเซล หรือ PDF ต้นฉบับ)",
            )
        )

    if artifacts.has_broken_encoding:
        score -= 40
        issues.append(
            AtsIssue(
                code="BROKEN_ENCODING",
                severity="critical",
                message="พบรหัสฟอนต์ผิดเพี้ยนบางส่วน ทำให้ข้อความภาษาไทยหรือสัญลักษณ์อ่านเป็นภาษาต่างดาวเมื่อระบบดึงข้อมูล",
                recommendation="หลีกเลี่ยงการส่งออกจากโปรแกรมกราฟิกที่ฝังฟอนต์ไม่สมบูรณ์ แนะนำให้เปลี่ยนไปใช้ฟอนต์มาตรฐาน เช่น Sarabun, TH Sarabun New, Arial หรือ Calibri แล้วบันทึกเป็น PDF ใหม่อีกครั้ง",
            )
        )

    if has_header_footer_contact:
        score -= 20
        issues.append(
            AtsIssue(
                code="CONTACT_IN_HEADER_FOOTER",
                severity="critical",
                message="พบอีเมลหรือเบอร์โทรศัพท์ถูกวางไว้เฉพาะในส่วนหัวหรือท้ายกระดาษ",
                recommendation="ระบบคัดกรองหลายตัวมักข้ามส่วนหัวและท้ายกระดาษ แนะนำให้ตรวจสอบข้อมูลติดต่อจากไฟล์ต้นฉบับควบคู่",
            )
        )

    if has_content and (not contact.email or not contact.phone):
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
                message=f"ตรวจไม่พบข้อมูลติดต่อพื้นฐาน ได้แก่ {', '.join(missing_fields)}",
                recommendation="ควรตรวจสอบว่าข้อมูลติดต่อไม่ได้ถูกฝังเป็นรูปภาพหรือไอคอนเพียงอย่างเดียว",
            )
        )

    if artifacts.has_multi_column:
        score -= 15
        issues.append(
            AtsIssue(
                code="MULTI_COLUMN_LAYOUT",
                severity="warning",
                message="เรซูเม่จัดหน้าแบบแบ่งหลายคอลัมน์หรือมีแถบด้านข้าง",
                recommendation="ระบบอ่านเอกสารอัตโนมัติบางรุ่นอาจอ่านลำดับข้อความซ้ายและขวาปนกัน การจัดหน้าแบบคอลัมน์เดียวจะช่วยให้ระบบอ่านได้แม่นยำกว่า",
            )
        )

    if artifacts.has_tables:
        score -= 10
        issues.append(
            AtsIssue(
                code="TABLES_DETECTED",
                severity="warning",
                message="พบการใช้ตารางในการจัดวางข้อความในเอกสาร",
                recommendation="ระบบอ่านเอกสารบางระบบอาจอ่านข้อความในตารางสลับช่องหรือข้ามข้อมูลบางส่วน แนะนำให้เปิดดูไฟล์ต้นฉบับควบคู่",
            )
        )

    if artifacts.has_images:
        score -= 5
        issues.append(
            AtsIssue(
                code="IMAGES_DETECTED",
                severity="info",
                message="พบรูปภาพ ไอคอน หรือกราฟิกแทรกอยู่ในเอกสาร",
                recommendation="รูปถ่ายโปรไฟล์ใช้งานได้ตามปกติ แต่ควรตรวจสอบว่าไม่ได้ใส่ข้อมูลสำคัญอย่างระดับทักษะหรือเบอร์โทรไว้ในรูปกราฟิกเพียงอย่างเดียว",
            )
        )

    if has_content and missing_sections:
        penalty = min(20, len(missing_sections) * 10)
        score -= penalty
        issues.append(
            AtsIssue(
                code="MISSING_STANDARD_SECTIONS",
                severity="warning",
                message=f"ไม่พบหัวข้อหลักมาตรฐานที่ระบบ ATS ใช้จำแนกประวัติ: {', '.join(missing_sections)}",
                recommendation="ควรตั้งชื่อหัวข้อให้ชัดเจนและเป็นมาตรฐาน เช่น Experience / ประสบการณ์ทำงาน, Education / การศึกษา และ Skills / ทักษะ เพื่อไม่ให้ระบบจัดหมวดหมู่ประวัติผิดพลาด",
            )
        )

    if artifacts.page_count > 2:
        score -= 10
        issues.append(
            AtsIssue(
                code="EXCESSIVE_PAGE_COUNT",
                severity="warning",
                message=f"เอกสารมีความยาว {artifacts.page_count} หน้า ซึ่งค่อนข้างยาวสำหรับการคัดกรองรอบแรก",
                recommendation="โดยทั่วไป HR ใช้เวลาสแกนรอบแรกไม่เกิน 10 วินาที แนะนำให้คัดเฉพาะประสบการณ์และผลงานที่ตรงกับตำแหน่งที่สมัคร ให้กระชับอยู่ใน 1–2 หน้า",
            )
        )

    if has_content and word_count < 120:
        score -= 10
        issues.append(
            AtsIssue(
                code="LOW_WORD_COUNT",
                severity="warning",
                message=f"เนื้อหาในเรซูเม่ค่อนข้างสั้น (~{word_count} คำ) อาจมีคีย์เวิร์ดไม่เพียงพอต่อการคัดกรอง",
                recommendation="ลองขยายความในส่วนประสบการณ์หรือโปรเจกต์ โดยระบุเครื่องมือที่ใช้ บทบาทหน้าที่ และผลลัพธ์ที่ทำได้จริงให้ชัดเจนขึ้น",
            )
        )
    elif word_count > 1200:
        score -= 5
        issues.append(
            AtsIssue(
                code="HIGH_WORD_COUNT",
                severity="info",
                message=f"เนื้อหาในเรซูเม่ค่อนข้างหนาแน่น (~{word_count} คำ)",
                recommendation="แนะนำให้ตัดรายละเอียดที่ซ้ำซ้อนหรือเก่าเกินไปออก และสรุปแต่ละข้อย่อยให้เหลือ 1–2 บรรทัดโดยเน้นผลลัพธ์หลัก",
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
        ocr_applied=ocr_applied,
        issues=issues,
    )
