import io
import fitz  # PyMuPDF
from docx import Document

from app.schemas.scan import AtsLayoutCheck, ParsedResume


def parse_resume_bytes(content: bytes, filename: str) -> ParsedResume:
    """Extract raw text and run basic ATS layout checks for PDF/DOCX."""
    warnings: list[str] = []

    if filename.endswith(".pdf"):
        doc = fitz.open(stream=content, filetype="pdf")
        page_count = len(doc)
        text_parts = [page.get_text("text") for page in doc]
        raw_text = "\n".join(text_parts).strip()
        if not raw_text:
            warnings.append("No selectable text found (file may be an image/scanned PDF).")
        if page_count > 2:
            warnings.append(f"Resume has {page_count} pages; consider keeping it to 1-2 pages.")
    else:
        doc = Document(io.BytesIO(content))
        raw_text = "\n".join(p.text for p in doc.paragraphs).strip()
        page_count = 1
        if doc.tables:
            warnings.append("Tables detected; some legacy ATS parsers struggle with table layouts.")

    return ParsedResume(
        raw_text=raw_text,
        ats_check=AtsLayoutCheck(
            is_ats_friendly=len(warnings) == 0,
            page_count=page_count,
            warnings=warnings,
        ),
    )
