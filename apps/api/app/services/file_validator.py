"""OWASP-aligned file upload validation for PDF and DOCX resumes.

References:
- OWASP File Upload Cheat Sheet (allow-list, magic bytes, zip-bomb & macro checks)
- ISO 32000-1 (PDF header signature)
- ECMA-376 (Office Open XML package structure)
"""

from dataclasses import dataclass
import io
import os
import re
from typing import Literal
import zipfile

import fitz  # PyMuPDF
from PIL import Image, UnidentifiedImageError

from app.core.config import Settings, get_settings

PDF_MAGIC = b"%PDF-"
ZIP_MAGIC = b"PK\x03\x04"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
REQUIRED_OOXML_ENTRIES = {"[Content_Types].xml", "word/document.xml"}
PDF_ACTIVE_CONTENT_RE = re.compile(
    r"/S\s*/(?:JavaScript|Launch)\b|/JS\s*[\(<]",
    re.IGNORECASE,
)


class FileValidationError(Exception):
    """Raised when an uploaded resume fails security or structural checks."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ValidatedUpload:
    filename: str
    file_type: Literal["pdf", "docx", "image"]
    content: bytes


def validate_upload_bytes(
    content: bytes,
    filename: str | None,
    settings: Settings | None = None,
) -> ValidatedUpload:
    """Validate extension, file size, magic bytes, container integrity, and active threats."""
    cfg = settings or get_settings()

    safe_name = os.path.basename((filename or "").strip())
    if not safe_name:
        raise FileValidationError(400, "MISSING_FILENAME", "Uploaded file must have a filename.")

    _, ext = os.path.splitext(safe_name.lower())
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            400,
            "UNSUPPORTED_EXTENSION",
            "รองรับเฉพาะไฟล์ .pdf, .docx หรือรูปภาพ (.png, .jpg, .jpeg, .webp) เท่านั้น",
        )

    size = len(content)
    if size == 0:
        raise FileValidationError(400, "EMPTY_FILE", "ไฟล์ที่อัปโหลดว่างเปล่า")

    if size > cfg.max_upload_size_bytes:
        max_mb = cfg.max_upload_size_bytes / (1024 * 1024)
        raise FileValidationError(
            413,
            "FILE_TOO_LARGE",
            f"ไฟล์มีขนาดใหญ่เกินกำหนด ({max_mb:.0f} MB)",
        )

    if ext == ".pdf":
        _validate_pdf(content, cfg)
        return ValidatedUpload(filename=safe_name, file_type="pdf", content=content)

    if ext in IMAGE_EXTENSIONS:
        _validate_image(content, ext)
        return ValidatedUpload(filename=safe_name, file_type="image", content=content)

    _validate_docx(content, cfg)
    return ValidatedUpload(filename=safe_name, file_type="docx", content=content)


def _validate_pdf(content: bytes, cfg: Settings) -> None:
    header_window = content[:16].lstrip(b"\xef\xbb\xbf\r\n\t ")
    if not header_window.startswith(PDF_MAGIC):
        raise FileValidationError(
            400,
            "INVALID_PDF_SIGNATURE",
            "File signature does not match a valid PDF document (%PDF-).",
        )

    try:
        doc = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise FileValidationError(
            422,
            "CORRUPTED_PDF",
            "Unable to open PDF document; the file may be corrupted.",
        ) from exc

    try:
        if doc.is_encrypted and not doc.authenticate(""):
            raise FileValidationError(
                422,
                "ENCRYPTED_PDF",
                "Password-protected PDFs cannot be parsed by ATS systems. Please upload an unlocked PDF.",
            )

        page_count = len(doc)
        if page_count == 0:
            raise FileValidationError(422, "EMPTY_PDF", "PDF document contains no pages.")
        if page_count > cfg.max_pdf_pages:
            raise FileValidationError(
                422,
                "TOO_MANY_PAGES",
                f"PDF exceeds maximum supported limit of {cfg.max_pdf_pages} pages.",
            )

        # Inspect PDF object dictionaries (excluding compressed text streams) for embedded JS/Launch actions.
        for xref in range(1, doc.xref_length()):
            try:
                obj_def = doc.xref_object(xref, compressed=False)
            except Exception:
                continue
            if PDF_ACTIVE_CONTENT_RE.search(obj_def):
                raise FileValidationError(
                    400,
                    "ACTIVE_CONTENT_DETECTED",
                    "PDF contains embedded JavaScript or Launch actions, which are rejected for security.",
                )
    finally:
        doc.close()


def _validate_docx(content: bytes, cfg: Settings) -> None:
    if not content.startswith(ZIP_MAGIC):
        raise FileValidationError(
            400,
            "INVALID_DOCX_SIGNATURE",
            "File signature does not match a valid DOCX archive.",
        )

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            infos = zf.infolist()
            names = {info.filename for info in infos}

            # Zip Bomb / decompression ratio guard (OWASP)
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > cfg.max_docx_uncompressed_bytes:
                raise FileValidationError(
                    413,
                    "ZIP_BOMB_SUSPECTED",
                    "DOCX uncompressed content exceeds safety limits.",
                )

            compression_ratio = total_uncompressed / max(len(content), 1)
            if compression_ratio > cfg.max_docx_compression_ratio:
                raise FileValidationError(
                    413,
                    "ZIP_BOMB_SUSPECTED",
                    "DOCX compression ratio exceeds safety limits.",
                )

            if not REQUIRED_OOXML_ENTRIES.issubset(names):
                raise FileValidationError(
                    400,
                    "INVALID_OOXML_STRUCTURE",
                    "Archive is missing required DOCX XML entries.",
                )

            # Reject macro-bearing archives
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise FileValidationError(
                    400,
                    "MACROS_NOT_ALLOWED",
                    "Macro-enabled Word documents are not permitted for security reasons.",
                )
    except FileValidationError:
        raise
    except zipfile.BadZipFile as exc:
        raise FileValidationError(
            422,
            "CORRUPTED_DOCX",
            "Unable to open DOCX archive; the file may be corrupted.",
        ) from exc


def _validate_image(content: bytes, ext: str) -> None:
    if ext == ".png" and not content.startswith(PNG_MAGIC):
        raise FileValidationError(400, "INVALID_IMAGE_SIGNATURE", "ไฟล์ PNG ไม่ถูกต้อง")
    if ext in (".jpg", ".jpeg") and not content.startswith(JPEG_MAGIC):
        raise FileValidationError(400, "INVALID_IMAGE_SIGNATURE", "ไฟล์ JPEG ไม่ถูกต้อง")
    if ext == ".webp" and not (content.startswith(b"RIFF") and content[8:12] == b"WEBP"):
        raise FileValidationError(400, "INVALID_IMAGE_SIGNATURE", "ไฟล์ WebP ไม่ถูกต้อง")

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
    except (UnidentifiedImageError, Exception) as exc:
        raise FileValidationError(
            422,
            "CORRUPTED_IMAGE",
            "ไม่สามารถอ่านไฟล์รูปภาพได้ ไฟล์อาจเสียหาย",
        ) from exc
