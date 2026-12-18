"""API-only OCR adapter for scanned PDFs, broken-encoding PDFs, and image resumes.

Delegates page image transcription to the external UAT Job Scoring OCR endpoint
(`POST /api/v1/ocr`) via `ocr_image_uat`, returning PyMuPDF-compatible text blocks
and `page_dict` metadata.
"""

from __future__ import annotations

import io
import re
from typing import Any

import fitz  # PyMuPDF
from PIL import Image, ImageOps

from app.core.config import get_settings
from app.services.jobs.job_score_client import JobScoreUpstreamError, ocr_image_uat

TextBlock = tuple[float, float, float, float, str]

_IMAGE_DPI = 300
_MAX_UPLOAD_LONG_SIDE = 5000
LOW_RES_LONG_SIDE = 1600
_LOW_RES_TARGET_LONG_SIDE = 2400
_LOW_RES_MAX_FACTOR = 3.0
_API_OCR_MAX_LONG_SIDE = 2400

_SARA_AM_RE = re.compile("ํ\\s*า")


class OcrUnavailableError(RuntimeError):
    """Raised when OCR is disabled, unconfigured, or the upstream OCR API fails."""


def is_ocr_available() -> bool:
    cfg = get_settings()
    return bool(
        cfg.ocr_enabled
        and cfg.job_score_enabled
        and cfg.job_score_api_key.strip()
    )


def clean_ocr_text(text: str) -> str:
    return _SARA_AM_RE.sub("ำ", text)


def image_long_side(content: bytes) -> int | None:
    """Longest side in pixels of an uploaded image, or None if unreadable."""
    try:
        with Image.open(io.BytesIO(content)) as img:
            return max(img.size)
    except Exception:
        return None


def upscale_low_resolution(img: Image.Image) -> Image.Image:
    """Enlarge a small upload (long side < LOW_RES_LONG_SIDE) for clearer OCR."""
    long_side = max(img.size)
    if long_side <= 0 or long_side >= LOW_RES_LONG_SIDE:
        return img
    factor = min(_LOW_RES_MAX_FACTOR, _LOW_RES_TARGET_LONG_SIDE / long_side)
    return img.resize(
        (max(1, round(img.width * factor)), max(1, round(img.height * factor))),
        Image.Resampling.LANCZOS,
    )


def image_to_pdf_document(content: bytes) -> fitz.Document:
    """Wrap an uploaded image (PNG/JPEG/WebP) as a one-page PDF at 300 DPI.

    Applies EXIF rotation (phone photos), flattens transparency and caps extreme sizes.
    """
    with Image.open(io.BytesIO(content)) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            background = Image.new("RGB", img.size, "white")
            rgba = img.convert("RGBA")
            background.paste(rgba, mask=rgba.split()[-1])
            img = background

        img = upscale_low_resolution(img)

        long_side = max(img.size)
        if long_side > _MAX_UPLOAD_LONG_SIDE:
            scale = _MAX_UPLOAD_LONG_SIDE / long_side
            img = img.resize(
                (max(1, round(img.width * scale)), max(1, round(img.height * scale))),
                Image.Resampling.LANCZOS,
            )

        buf = io.BytesIO()
        img.save(buf, format="PNG", dpi=(_IMAGE_DPI, _IMAGE_DPI))

    with fitz.open(stream=buf.getvalue(), filetype="png") as img_doc:
        pdf_bytes = img_doc.convert_to_pdf()
    return fitz.open(stream=pdf_bytes, filetype="pdf")


def _render_page_for_api(page: fitz.Page) -> bytes:
    """Render a PDF page to PNG bytes capped cleanly for API upload."""
    rect = page.rect
    long_side = max(rect.width, rect.height, 1.0)
    zoom = min(_API_OCR_MAX_LONG_SIDE / long_side, max(float(get_settings().ocr_dpi) / 72.0, 1.0))
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, colorspace=fitz.csRGB)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _plain_text_to_blocks_and_dict(
    raw_text: str, page_rect: fitz.Rect
) -> tuple[list[TextBlock], dict[str, Any]]:
    """Convert plain OCR text lines into PyMuPDF-compatible text blocks and page_dict."""
    lines = [clean_ocr_text(ln.strip()) for ln in (raw_text or "").splitlines() if ln.strip()]
    if not lines:
        return [], {"blocks": []}

    x0 = float(page_rect.x0) + float(page_rect.width) * 0.05
    x1 = float(page_rect.x1) - float(page_rect.width) * 0.05
    y_start = float(page_rect.y0) + float(page_rect.height) * 0.10
    y_span = float(page_rect.height) * 0.80
    step = y_span / max(len(lines), 1)

    text_blocks: list[TextBlock] = []
    dict_lines: list[dict[str, Any]] = []
    for i, text in enumerate(lines):
        ly0 = y_start + i * step
        ly1 = ly0 + min(step * 0.85, 18.0)
        font_size = 18.0 if i == 0 else 10.5
        text_blocks.append((x0, ly0, x1, ly1, text + "\n"))
        dict_lines.append(
            {
                "bbox": (x0, ly0, x1, ly1),
                "spans": [{"text": text, "size": font_size}],
            }
        )

    page_dict = {
        "blocks": [
            {
                "type": 0,
                "bbox": (x0, y_start, x1, y_start + y_span),
                "lines": dict_lines,
            }
        ]
    }
    return text_blocks, page_dict


def ocr_page(page: fitz.Page) -> tuple[list[TextBlock], dict[str, Any]]:
    """OCR one page via the UAT /api/v1/ocr endpoint."""
    cfg = get_settings()
    if not cfg.ocr_enabled:
        raise OcrUnavailableError("OCR is disabled")
    if not cfg.job_score_enabled or not cfg.job_score_api_key.strip():
        raise OcrUnavailableError("UAT OCR API is not enabled or configured")

    png_bytes = _render_page_for_api(page)
    try:
        text = ocr_image_uat(png_bytes, filename="page.png", content_type="image/png")
    except JobScoreUpstreamError as exc:
        raise OcrUnavailableError(str(exc)) from exc

    blocks, page_dict = _plain_text_to_blocks_and_dict(text, page.rect)
    page_dict["_ocr_meta"] = {
        "engine": "uat_ocr_api",
        "confidence": 0.99 if blocks else 0.0,
        "orientation_deg": 0,
        "skew_deg": 0.0,
        "effective_page_size": (float(page.rect.width), float(page.rect.height)),
    }
    return blocks, page_dict
