"""Multi-tier OCR engine for scanned PDFs, broken-encoding PDFs, and image resumes.

Engine hierarchy:
1. **Primary — UAT OCR API** (`POST /api/v1/ocr` via `job_score_client.ocr_image_uat`),
   used whenever `JOB_SCORE_ENABLED=true` and `JOB_SCORE_API_KEY` is configured.
2. **Fallback — Local OCR (`OCR_ENGINE`, default `"auto"`)** when the UAT OCR API is
   disabled, unconfigured, unreachable, or returns an upstream/security error:
   - **PP-OCRv5 Neural Dual-Model Engine** (`ocr_ppocr.py`, default in `"auto"`):
     - Document orientation (PP-LCNet 0/90/180/270 deg) + fine skew deskewing
     - High-recall text detection (`PP-OCRv5_server_det`) for dark sidebars, colored pills,
       display fonts, and small text
     - Dual Thai + English recognition (`th_PP-OCRv5_mobile_rec` + `en_PP-OCRv5_mobile_rec`)
       with CTC-frame-aligned word-level English repair inside mixed Thai+English lines
     - Visual bullet recovery & column-aware reading-order reconstruction
   - **Legacy Tesseract Fallback** (PyMuPDF built-in Tesseract when neural models are
     unavailable or `OCR_ENGINE="tesseract"`).

Output is PyMuPDF-style text blocks in page coordinates + a PyMuPDF-style `page_dict`
(with optional `_ocr_meta` describing engine, confidence, orientation, and skew).
"""

from collections import deque
from functools import lru_cache
import io
import logging
import os
from pathlib import Path
import re
from typing import Any

import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from app.core.config import get_settings
from app.services.jobs.job_score_client import (
    JobScoreSecurityError,
    JobScoreUpstreamError,
    ocr_image_uat,
)
from app.services.reading.ocr_ppocr import (
    get_ppocr_engine,
    normalize_ocr_line,
    resolve_ppocr_models_dir,
)

logger = logging.getLogger(__name__)

TextBlock = tuple[float, float, float, float, str]
Rect = tuple[float, float, float, float]

_API_ROOT = Path(__file__).resolve().parents[3]
_IMAGE_DPI = 300
_MAX_UPLOAD_LONG_SIDE = 5000  # cap huge phone photos before anything else
_API_OCR_MAX_LONG_SIDE = 2400
# Uploads smaller than this (about A4 at 140 DPI) have text only a few pixels tall. Enlarging
# them with Lanczos before OCR measurably helps (75 DPI test page: e-mail read correctly,
# Thai line accuracy 92.9% -> 95.3%); sharpening on top made 60 DPI worse, so it is not used.
LOW_RES_LONG_SIDE = 1600
_LOW_RES_TARGET_LONG_SIDE = 2400
_LOW_RES_MAX_FACTOR = 3.0
_TARGET_LONG_SIDE_PX = 3000  # Tesseract sweet spot
_PPOCR_MIN_LONG_SIDE_PX = 1800
_PPOCR_MAX_LONG_SIDE_PX = 2800
_MAX_LONG_SIDE_PX = 4500
_MIN_ZOOM = _IMAGE_DPI / 72

_MAX_LINE_REREADS = 20
_LARGE_LINE_RATIO = 1.8  # a line this many times taller than the median is display text
_TARGET_LINE_PX = 64  # row height Tesseract reads most reliably
_LARGE_REREAD_PX = 120  # Thai marks above/below the line vanish if shrunk further
_ABSOLUTE_LARGE_LINE_PX = 75
_MAX_REGION_REREADS = 10

# Tesseract emits SARA AM as NIKHAHIT + SARA AA, sometimes split across lines.
_SARA_AM_RE = re.compile("ํ\\s*า")
_THAI_RUN_RE = re.compile(r"[\u0e00-\u0e7f]+")
_LATIN_RE = re.compile(r"[A-Za-z]")
_ASCII_ALNUM_RE = re.compile(r"[A-Za-z0-9]")
_THAI_DIGIT_IN_WORD_RE = re.compile(r"[\u0e01-\u0e4e][\u0e50-\u0e59]|[\u0e50-\u0e59][\u0e01-\u0e4e]")
_EMAIL_OR_URL_HINT_RE = re.compile(r"@|www|\.(?:com|net|org|io|dev|ac|co|th)\b|/", re.IGNORECASE)
_ALNUM_RE = re.compile(r"[0-9A-Za-zก-ฮ]")
_BULLET_ONLY_RE = re.compile(r"^\s*[๑๐•●©®¢«°·eo*]\s*$")
_LEADING_THAI_BULLET_RE = re.compile(r"^\s*[๑๐](?:\s+(?=\S)|(?=[A-Za-z0-9\"“(]))")
_LEADING_LATIN_BULLET_RE = re.compile(r"^\s*[eo©®¢]\s+(?=[A-Z])")


class OcrUnavailableError(RuntimeError):
    """Raised when OCR is disabled or no OCR backend/models are installed."""


@lru_cache
def _resolve_ocr_config() -> tuple[str, str] | None:
    """Return (tessdata_dir, language_string) for Tesseract fallback, or None."""
    cfg = get_settings()
    if not cfg.ocr_enabled:
        return None

    candidates = [
        cfg.tessdata_dir,
        os.environ.get("TESSDATA_PREFIX"),
        str(_API_ROOT / "tessdata"),
    ]
    for directory in candidates:
        if not directory or not os.path.isdir(directory):
            continue
        langs = [
            lang
            for lang in cfg.ocr_languages.split("+")
            if os.path.isfile(os.path.join(directory, f"{lang}.traineddata"))
        ]
        if langs:
            return directory, "+".join(langs)
    return None


def _resolve_ppocr_dir(auto_download: bool | None = None) -> Path | None:
    cfg = get_settings()
    if not cfg.ocr_enabled:
        return None
    allow_dl = cfg.ocr_auto_download_models if auto_download is None else auto_download
    return resolve_ppocr_models_dir(configured_dir=cfg.ocr_models_dir, auto_download=allow_dl)


def _is_uat_ocr_configured() -> bool:
    cfg = get_settings()
    return bool(cfg.job_score_enabled and cfg.job_score_api_key.strip())


def is_ocr_available() -> bool:
    cfg = get_settings()
    if not cfg.ocr_enabled:
        return False
    if _is_uat_ocr_configured():
        return True
    mode = cfg.ocr_engine.lower().strip()
    if mode == "tesseract":
        return _resolve_ocr_config() is not None
    if mode == "ppocr":
        return _resolve_ppocr_dir(auto_download=False) is not None
    return (
        _resolve_ppocr_dir(auto_download=False) is not None
        or _resolve_ocr_config() is not None
    )


def clean_ocr_text(text: str) -> str:
    return _SARA_AM_RE.sub("ำ", text)


# --------------------------------------------------------------------------- public API


def _render_page_for_neural_ocr(page: fitz.Page) -> Image.Image:
    """Render page to a sharp RGB PIL Image suited for PP-OCRv5 / VLM.

    When a page wraps a single high-res uploaded image, prefer its native pixel
    dimensions (clamped safely) to avoid unnecessary double-resampling blur.
    """
    rect = page.rect
    long_side = max(rect.width, rect.height, 1.0)
    target = _PPOCR_MAX_LONG_SIDE_PX

    images = page.get_images(full=True)
    if len(images) == 1:
        # images[0] = (xref, smask, width, height, ...)
        native_long = max(int(images[0][2]), int(images[0][3]), 1)
        target = min(_PPOCR_MAX_LONG_SIDE_PX, max(_PPOCR_MIN_LONG_SIDE_PX, native_long))
    else:
        target = min(_PPOCR_MAX_LONG_SIDE_PX, max(_PPOCR_MIN_LONG_SIDE_PX, round(long_side * _MIN_ZOOM)))

    zoom = target / long_side
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, colorspace=fitz.csRGB)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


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


def _ocr_page_local(page: fitz.Page) -> tuple[list[TextBlock], dict[str, Any]]:
    """Fallback local OCR using PP-OCRv5 neural engine -> Tesseract."""
    cfg = get_settings()
    mode = cfg.ocr_engine.lower().strip() or "auto"

    if mode == "tesseract":
        return _ocr_page_tesseract(page)

    models_dir = _resolve_ppocr_dir()
    if models_dir is not None:
        img = _render_page_for_neural_ocr(page)
        engine = get_ppocr_engine(models_dir)
        out = engine.ocr_image(img, page.rect, languages=cfg.ocr_languages)
        out.page_dict["_ocr_meta"] = {
            "engine": "ppocr_v5",
            "confidence": out.mean_confidence,
            "orientation_deg": out.orientation_deg,
            "skew_deg": out.skew_deg,
            "effective_page_size": out.effective_page_size,
            "has_embedded_photo": out.has_embedded_photo,
            "has_visual_tables": out.has_visual_tables,
        }
        return out.text_blocks, out.page_dict

    if mode == "ppocr":
        raise OcrUnavailableError("PP-OCRv5 ONNX models not found")

    return _ocr_page_tesseract(page)


def ocr_page(page: fitz.Page) -> tuple[list[TextBlock], dict[str, Any]]:
    """OCR one page: try UAT /api/v1/ocr first, then fall back to local OCR on failure."""
    cfg = get_settings()
    if not cfg.ocr_enabled:
        raise OcrUnavailableError("OCR is disabled")

    if _is_uat_ocr_configured():
        png_bytes = _render_page_for_api(page)
        try:
            text = ocr_image_uat(png_bytes, filename="page.png", content_type="image/png")
            blocks, page_dict = _plain_text_to_blocks_and_dict(text, page.rect)
            page_dict["_ocr_meta"] = {
                "engine": "uat_ocr_api",
                "confidence": 0.99 if blocks else 0.0,
                "orientation_deg": 0,
                "skew_deg": 0.0,
                "effective_page_size": (float(page.rect.width), float(page.rect.height)),
            }
            return blocks, page_dict
        except (JobScoreUpstreamError, JobScoreSecurityError) as exc:
            logger.warning("UAT OCR API failed (%s); falling back to local OCR", exc)

    return _ocr_page_local(page)


def _ocr_page_tesseract(page: fitz.Page) -> tuple[list[TextBlock], dict[str, Any]]:
    """Legacy PyMuPDF + Tesseract OCR fallback."""
    resolved = _resolve_ocr_config()
    if resolved is None:
        raise OcrUnavailableError("OCR language data not found")
    tessdata, language = resolved

    rect = page.rect
    long_side = max(rect.width, rect.height, 1.0)
    zoom = min(max(_TARGET_LONG_SIDE_PX / long_side, _MIN_ZOOM), _MAX_LONG_SIDE_PX / long_side)
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False, colorspace=fitz.csRGB)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    img = _mask_photos(img)

    ctx = _OcrContext(img=img, zoom=zoom, origin=(rect.x0, rect.y0), tessdata=tessdata)

    blocks = ctx.read(fitz.Rect(rect), language)
    _reread_large_lines(ctx, blocks, language)
    for extra in _reread_fragmented_rows(ctx, blocks, language):
        _place_block(blocks, extra)
    if "eng" in language.split("+") and language != "eng":
        _reread_garbled_emails(ctx, blocks)
        _reread_misread_english_lines(ctx, blocks)
    for extra in _read_skipped_regions(ctx, blocks, language):
        _place_block(blocks, extra)

    page_is_bulleted = sum(_is_bullet_line(l["text"]) for b in blocks for l in b["lines"]) >= 2
    for block in blocks:
        _fix_bullets(block, page_is_bulleted)

    text_blocks: list[TextBlock] = []
    for block in blocks:
        text = "\n".join(normalize_ocr_line(line["text"]) for line in block["lines"] if line["text"].strip())
        if text.strip():
            x0, y0, x1, y1 = block["bbox"]
            text_blocks.append((x0, y0, x1, y1, text + "\n"))

    page_dict: dict[str, Any] = {
        "blocks": [
            {
                "type": 0,
                "bbox": block["bbox"],
                "lines": [
                    {"bbox": line["bbox"], "spans": [{"text": line["text"], "size": line["size"]}]}
                    for line in block["lines"]
                ],
            }
            for block in blocks
        ],
        "_ocr_meta": {
            "engine": "tesseract",
            "confidence": None,
            "orientation_deg": 0,
            "skew_deg": 0.0,
            "effective_page_size": (float(rect.width), float(rect.height)),
        },
    }
    return text_blocks, page_dict


def image_long_side(content: bytes) -> int | None:
    """Longest side in pixels of an uploaded image after EXIF rotation, or None if unreadable."""
    try:
        with Image.open(io.BytesIO(content)) as img:
            return max(img.size)
    except Exception:
        return None


def upscale_low_resolution(img: Image.Image) -> Image.Image:
    """Enlarge a small upload (long side < LOW_RES_LONG_SIDE) so OCR sees bigger glyphs."""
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


# --------------------------------------------------------------------------- Tesseract core & helpers


class _OcrContext:
    """A rendered page image plus the transform between page points and image pixels."""

    def __init__(self, img: Image.Image, zoom: float, origin: tuple[float, float], tessdata: str):
        self.img = img
        self.zoom = zoom
        self.origin = origin
        self.tessdata = tessdata
        self.rereads = 0

    def to_px(self, r: Rect, pad: float = 0) -> tuple[int, int, int, int]:
        ox, oy = self.origin
        return (
            max(0, int((r[0] - ox) * self.zoom - pad)),
            max(0, int((r[1] - oy) * self.zoom - pad)),
            min(self.img.width, int((r[2] - ox) * self.zoom + pad)),
            min(self.img.height, int((r[3] - oy) * self.zoom + pad)),
        )

    def to_pts(self, px: tuple[int, int, int, int]) -> fitz.Rect:
        ox, oy = self.origin
        return fitz.Rect(
            ox + px[0] / self.zoom,
            oy + px[1] / self.zoom,
            ox + px[2] / self.zoom,
            oy + px[3] / self.zoom,
        )

    def read(
        self,
        area: fitz.Rect,
        language: str,
        pad_px: int = 0,
        max_line_px: float | None = None,
        thin: bool = False,
    ) -> list[dict[str, Any]]:
        px = self.to_px(tuple(area), pad=pad_px)
        if px[2] - px[0] < 4 or px[3] - px[1] < 4:
            return []
        crop = self.img.crop(px)
        crop_rect = self.to_pts(px)
        if max_line_px and crop.height > max_line_px:
            scale = max_line_px / crop.height
            crop = crop.resize(
                (max(4, round(crop.width * scale)), max(4, round(crop.height * scale))),
                Image.Resampling.LANCZOS,
            )
        if thin:
            crop = crop.filter(ImageFilter.MaxFilter(max(3, int(crop.height / 24) | 1)))

        buf = io.BytesIO()
        crop.save(buf, format="PNG")
        with fitz.open() as doc:
            tmp = doc.new_page(width=crop_rect.width, height=crop_rect.height)
            tmp.insert_image(tmp.rect, stream=buf.getvalue())
            textpage = tmp.get_textpage_ocr(
                language=language,
                dpi=max(72, round(crop.width / crop_rect.width * 72)),
                full=True,
                tessdata=self.tessdata,
            )
            raw = tmp.get_text("rawdict", textpage=textpage)

        dx, dy = crop_rect.x0, crop_rect.y0
        blocks: list[dict[str, Any]] = []
        for b in raw.get("blocks", []):
            if b.get("type") != 0:
                continue
            lines = []
            for line in b.get("lines", []):
                spans = line.get("spans", [])
                lx0, ly0, lx1, ly1 = line["bbox"]
                text = clean_ocr_text(
                    "".join(ch.get("c", "") for sp in spans for ch in sp.get("chars", []))
                ).strip()
                if not text:
                    continue
                size = max((float(s.get("size", 0)) for s in spans), default=0.0)
                lines.append({
                    "bbox": (lx0 + dx, ly0 + dy, lx1 + dx, ly1 + dy),
                    "text": text,
                    "size": size or (ly1 - ly0) * 0.8,
                    "chars": [
                        (ch.get("c", ""), tuple(ch["bbox"][i] + (dx if i % 2 == 0 else dy) for i in range(4)))
                        for sp in spans for ch in sp.get("chars", [])
                    ],
                })
            if lines:
                bx0, by0, bx1, by1 = b["bbox"]
                blocks.append({"bbox": (bx0 + dx, by0 + dy, bx1 + dx, by1 + dy), "lines": lines})
        for block in blocks:
            _merge_same_row_lines(block)
        return blocks


def _merge_same_row_lines(block: dict[str, Any]) -> None:
    """Join pieces Tesseract split on one row."""
    rows: list[list[dict[str, Any]]] = []
    for line in sorted(block["lines"], key=lambda l: l["bbox"][1]):
        y0, y1 = line["bbox"][1], line["bbox"][3]
        h = y1 - y0
        for row in rows:
            ry0 = min(l["bbox"][1] for l in row)
            ry1 = max(l["bbox"][3] for l in row)
            rh = ry1 - ry0
            overlap = min(y1, ry1) - max(y0, ry0)
            if overlap > 0.6 * min(h, rh) and 0.5 < h / max(rh, 1e-6) < 2.0:
                row.append(line)
                break
        else:
            rows.append([line])

    merged: list[dict[str, Any]] = []
    for row in rows:
        row.sort(key=lambda l: l["bbox"][0])
        current = dict(row[0])
        for line in row[1:]:
            h = max(current["bbox"][3] - current["bbox"][1], line["bbox"][3] - line["bbox"][1])
            gap = line["bbox"][0] - current["bbox"][2]
            if gap > 1.5 * h:
                merged.append(current)
                current = dict(line)
                continue
            joiner = " " if gap > 0.25 * h else ""
            current["text"] = f"{current['text']}{joiner}{line['text']}"
            current["bbox"] = tuple(fitz.Rect(current["bbox"]) | fitz.Rect(line["bbox"]))
            current["size"] = max(current["size"], line["size"])
            current["chars"] = [*current.get("chars", []), *([(" ", None)] if joiner else []), *line.get("chars", [])]
        merged.append(current)
    merged.sort(key=lambda l: (round(l["bbox"][1] / 4.0), l["bbox"][0]))
    block["lines"] = merged


def _mask_photos(img: Image.Image, cell: int = 16) -> Image.Image:
    """Paint photographic regions white for Tesseract fallback."""
    rgb = np.asarray(img, dtype=np.uint8)
    h, w = rgb.shape[:2]
    gh, gw = h // cell, w // cell
    if gh < 4 or gw < 4:
        return img

    gray = rgb.mean(axis=2)
    sat = rgb.max(axis=2).astype(np.int16) - rgb.min(axis=2).astype(np.int16)
    pictorial = ((gray > 50) & (gray < 215)) | ((sat > 60) & (gray < 245))
    frac = pictorial[: gh * cell, : gw * cell].reshape(gh, cell, gw, cell).mean(axis=(1, 3))

    out = img
    for gy0, gx0, gy1, gx1 in _components(frac > 0.5):
        if gy1 - gy0 < 4 or gx1 - gx0 < 4:
            continue
        y0, x0, y1, x1 = gy0 * cell, gx0 * cell, gy1 * cell, gx1 * cell
        patch = rgb[y0:y1, x0:x1] >> 4
        colours = np.unique(
            (patch[..., 0].astype(np.int32) << 8) | (patch[..., 1].astype(np.int32) << 4) | patch[..., 2]
        ).size
        if colours < 150:
            continue
        if gy0 > 0 and frac[gy0 - 1, gx0:gx1].max() > 0.1:
            y0 -= cell
        if gy1 < gh and frac[gy1, gx0:gx1].max() > 0.1:
            y1 += cell
        if gx0 > 0 and frac[gy0:gy1, gx0 - 1].max() > 0.1:
            x0 -= cell
        if gx1 < gw and frac[gy0:gy1, gx1].max() > 0.1:
            x1 += cell
        if out is img:
            out = img.copy()
        out.paste((255, 255, 255), (x0, y0, x1, y1))
    return out


def _components(mask: np.ndarray) -> list[tuple[int, int, int, int]]:
    seen = np.zeros_like(mask, dtype=bool)
    h, w = mask.shape
    boxes = []
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        seen[sy, sx] = True
        queue = deque([(sy, sx)])
        y0 = y1 = sy
        x0 = x1 = sx
        while queue:
            y, x = queue.popleft()
            y0, y1, x0, x1 = min(y0, y), max(y1, y), min(x0, x), max(x1, x)
            for ny in (y - 1, y, y + 1):
                for nx in (x - 1, x, x + 1):
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        queue.append((ny, nx))
        boxes.append((int(y0), int(x0), int(y1) + 1, int(x1) + 1))
    return boxes


def _looks_like_misread_english(text: str) -> bool:
    thai_runs = list(_THAI_RUN_RE.finditer(text))
    if not thai_runs:
        return False
    if _THAI_DIGIT_IN_WORD_RE.search(text):
        return True
    if _EMAIL_OR_URL_HINT_RE.search(text):
        return True
    latin = len(_LATIN_RE.findall(text))
    thai = sum(len(m.group()) for m in thai_runs)
    if latin < 4 or latin < 2 * thai:
        return False
    for m in thai_runs:
        before = text[m.start() - 1] if m.start() > 0 else " "
        after = text[m.end()] if m.end() < len(text) else " "
        glued = bool(_ASCII_ALNUM_RE.match(before) or _ASCII_ALNUM_RE.match(after))
        if not glued and len(m.group()) >= 3:
            return False
    return True


_EMAIL_TOKEN_RE = re.compile(r"\S*@ ?\S+")


def _reread_garbled_emails(ctx: _OcrContext, blocks: list[dict[str, Any]]) -> None:
    for block in blocks:
        for line in block["lines"]:
            chars = line.get("chars") or []
            if len(chars) != len(line["text"]):
                continue
            for m in list(_EMAIL_TOKEN_RE.finditer(line["text"])):
                token = m.group().strip("|,;()")
                if token.isascii() or ctx.rereads >= _MAX_LINE_REREADS:
                    continue
                boxes = [b for _, b in chars[m.start():m.end()] if b]
                if not boxes:
                    continue
                area = fitz.Rect(boxes[0])
                for b in boxes[1:]:
                    area |= fitz.Rect(b)
                ctx.rereads += 1
                found = ctx.read(area, "eng", pad_px=8)
                text = " ".join(l["text"] for b in found for l in b["lines"]).strip().strip("|,;()_")
                fixed = _EMAIL_TOKEN_RE.search(text)
                if fixed and fixed.group().isascii():
                    line["text"] = line["text"].replace(token.strip("_"), fixed.group().strip("_"), 1)
                    line["chars"] = None


def _reread_misread_english_lines(ctx: _OcrContext, blocks: list[dict[str, Any]]) -> None:
    for block in blocks:
        for line in block["lines"]:
            if ctx.rereads >= _MAX_LINE_REREADS:
                return
            if not _looks_like_misread_english(line["text"]):
                continue
            ctx.rereads += 1
            reread = ctx.read(fitz.Rect(line["bbox"]), "eng", pad_px=6)
            text = " ".join(l["text"] for b in reread for l in b["lines"]).strip()
            old_latin = len(_LATIN_RE.findall(line["text"]))
            new_latin = len(_LATIN_RE.findall(text))
            if new_latin >= max(3, old_latin * 0.8):
                line["text"] = text
                line["chars"] = None


def _reread_fragmented_rows(
    ctx: _OcrContext,
    blocks: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    lines = [(block, line) for block in blocks for line in block["lines"]]
    groups: list[list[int]] = []
    assigned: dict[int, int] = {}
    for i, (_, a) in enumerate(lines):
        ra = fitz.Rect(a["bbox"])
        ra = fitz.Rect(ra.x0 - 15, ra.y0, ra.x1 + 15, ra.y1)
        for j in range(i):
            if fitz.Rect(lines[j][1]["bbox"]).intersects(ra) and j in assigned:
                g = assigned[j]
                if i in assigned and assigned[i] != g:
                    old = assigned[i]
                    for k in groups[old]:
                        assigned[k] = g
                    groups[g].extend(groups[old])
                    groups[old] = []
                elif i not in assigned:
                    assigned[i] = g
                    groups[g].append(i)
        if i not in assigned:
            assigned[i] = len(groups)
            groups.append([i])

    found: list[dict[str, Any]] = []
    for group in groups:
        if len(group) < 3 or ctx.rereads >= _MAX_LINE_REREADS:
            continue
        members = [lines[k] for k in group]
        if sum(len(line["text"]) for _, line in members) / len(members) > 8:
            continue
        area = fitz.Rect(members[0][1]["bbox"])
        for _, line in members:
            area |= fitz.Rect(line["bbox"])
        ctx.rereads += 1
        reread = ctx.read(area, language, pad_px=12)
        new_lines = [l for b in reread for l in b["lines"]]
        if not new_lines or len(new_lines) >= len(members):
            continue
        old_text = " ".join(line["text"] for _, line in sorted(members, key=lambda m: m[1]["bbox"][0]))
        new_text = " ".join(l["text"] for l in new_lines)
        if _looks_like_misread_english(new_text) or _text_score(new_text) < 0.6 * _text_score(old_text):
            continue
        for block, line in members:
            if line in block["lines"]:
                block["lines"].remove(line)
        found.extend(reread)
    blocks[:] = [b for b in blocks if b["lines"]]
    return found


_CLEAN_LATIN_RE = re.compile(r"^[A-Za-z][A-Za-z'.&-]*(?: [A-Za-z][A-Za-z'.&-]*)*$")
_SYMBOL_RE = re.compile(r"[^\w\s\u0e00-\u0e7f.,'@/:()&+|•%-]")


def _text_score(text: str) -> float:
    score = len(_ALNUM_RE.findall(text)) - 3 * len(_SYMBOL_RE.findall(text))
    if _looks_like_misread_english(text):
        score -= 15
    return score


def _is_clean_latin_phrase(text: str) -> bool:
    if not _CLEAN_LATIN_RE.match(text) or len(_LATIN_RE.findall(text)) < 4:
        return False
    for word in text.split():
        letters = re.sub(r"[^A-Za-z]", "", word)
        if len(letters) >= 3 and not re.search(r"[AEIOUYaeiouy]", letters):
            return False
        if not (letters.isupper() or letters.islower() or letters[0].isupper() and letters[1:].islower()):
            return False
    return True


def _band_limit(area: fitz.Rect, ctx: "_OcrContext") -> float | None:
    height_px = area.height * ctx.zoom
    return _TARGET_LINE_PX * 1.6 if height_px > _TARGET_LINE_PX * 2 else None


def _reread_large_lines(ctx: _OcrContext, blocks: list[dict[str, Any]], language: str) -> None:
    heights = sorted(l["bbox"][3] - l["bbox"][1] for b in blocks for l in b["lines"])
    if not heights:
        return
    median = heights[len(heights) // 2] if len(heights) >= 3 else heights[0]
    want_eng = "eng" in language.split("+") and language != "eng"

    for block in blocks:
        for line in block["lines"]:
            h = line["bbox"][3] - line["bbox"][1]
            relatively_large = h >= _LARGE_LINE_RATIO * median and len(heights) >= 2
            absolutely_large = h * ctx.zoom > _ABSOLUTE_LARGE_LINE_PX
            if not (relatively_large or absolutely_large) or ctx.rereads >= _MAX_LINE_REREADS:
                continue
            ctx.rereads += 1
            area = fitz.Rect(line["bbox"])
            row_mates = []
            for other_block in blocks:
                for other in other_block["lines"]:
                    if other is line:
                        continue
                    oy0, oy1 = other["bbox"][1], other["bbox"][3]
                    overlap = min(oy1, line["bbox"][3]) - max(oy0, line["bbox"][1])
                    if overlap > 0.5 * min(h, oy1 - oy0) and (oy1 - oy0) > 0.5 * h:
                        row_mates.append((other_block, other))
                        area |= fitz.Rect(other["bbox"])
            pad = int(h * ctx.zoom * 0.2)
            limit = _LARGE_REREAD_PX

            def read_as(lang: str, thin: bool = False) -> str:
                found = ctx.read(area, lang, pad_px=pad, max_line_px=limit, thin=thin)
                return " ".join(l["text"] for b in found for l in b["lines"]).strip()

            row_mates.sort(key=lambda bo: bo[1]["bbox"][0])
            pieces = sorted([line, *(o for _, o in row_mates)], key=lambda l: l["bbox"][0])
            original = " ".join(l["text"] for l in pieces)
            candidates = [line["text"], original, read_as(language)]
            if max(map(_text_score, candidates)) < 4:
                candidates.append(read_as(language, thin=True))
            best = max(candidates, key=_text_score)
            if want_eng and _THAI_RUN_RE.search(best) and (
                len(_LATIN_RE.findall(best)) >= 3 or not _is_plausible_thai_display(best)
            ):
                english = read_as("eng")
                if _is_clean_latin_phrase(english) and not _is_plausible_thai_display(best):
                    best = english
            if best == line["text"]:
                for other_block, other in row_mates:
                    if _text_score(other["text"]) <= 1 and other in other_block["lines"]:
                        other_block["lines"].remove(other)
                continue
            if best == original:
                continue
            line["text"] = best
            line["chars"] = None
            line["bbox"] = tuple(area)
            for other_block, other in row_mates:
                if other in other_block["lines"]:
                    other_block["lines"].remove(other)
    blocks[:] = [b for b in blocks if b["lines"]]


def _is_plausible_thai_display(text: str) -> bool:
    thai = sum(len(m.group()) for m in _THAI_RUN_RE.finditer(text))
    other = len(re.sub(r"[\s\u0e00-\u0e7f]", "", text))
    if thai < 4 or other > thai * 0.3:
        return False
    return bool(re.search(r"[\u0e30-\u0e3a\u0e40-\u0e4e]", text))


def _read_skipped_regions(
    ctx: _OcrContext,
    blocks: list[dict[str, Any]],
    language: str,
    cell: int = 16,
) -> list[dict[str, Any]]:
    gray = np.asarray(ctx.img.convert("L"))
    residual = gray < 128
    for block in blocks:
        for line in block["lines"]:
            x0, y0, x1, y1 = ctx.to_px(line["bbox"], pad=6)
            residual[y0:y1, x0:x1] = False

    h, w = residual.shape
    gh, gw = h // cell, w // cell
    if gh == 0 or gw == 0:
        return []
    ink = residual[: gh * cell, : gw * cell].reshape(gh, cell, gw, cell).sum(axis=(1, 3))
    inked = ink >= cell
    bridged = inked.copy()
    for shift in (1, 2, 3):
        bridged[:, shift:] |= inked[:, :-shift]
        bridged[:, :-shift] |= inked[:, shift:]
    candidates = []
    for gy0, gx0, gy1, gx1 in _components(bridged):
        real = inked[gy0:gy1, gx0:gx1]
        if gy1 - gy0 < 2 or gx1 - gx0 < 3 or not real.any():
            continue
        candidates.append((int(ink[gy0:gy1, gx0:gx1].sum()), (gx0 * cell, gy0 * cell, gx1 * cell, gy1 * cell)))

    found: list[dict[str, Any]] = []
    for _, px in sorted(candidates, reverse=True)[:_MAX_REGION_REREADS]:
        area = ctx.to_pts(px)
        touch = fitz.Rect(area.x0 - 8, area.y0 - 2, area.x1 + 8, area.y1 + 2)
        taken: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for block in blocks:
            for line in block["lines"]:
                if fitz.Rect(line["bbox"]).intersects(touch):
                    taken.append((block, line))
                    area |= fitz.Rect(line["bbox"])
        old_alnum = sum(len(_ALNUM_RE.findall(line["text"])) for _, line in taken)

        def attempt(thin: bool) -> tuple[list[dict[str, Any]], int]:
            found_inner = ctx.read(area, language, pad_px=12, max_line_px=_band_limit(area, ctx), thin=thin)
            for block in found_inner:
                block["lines"] = [
                    line for line in block["lines"] if len(_ALNUM_RE.findall(line["text"])) >= 2
                ]
            found_inner = [b for b in found_inner if b["lines"]]
            return found_inner, sum(len(_ALNUM_RE.findall(l["text"])) for b in found_inner for l in b["lines"])

        reread, new_alnum = attempt(thin=False)
        if new_alnum <= old_alnum:
            reread, new_alnum = attempt(thin=True)
        if new_alnum <= old_alnum:
            continue
        for block, line in taken:
            if line in block["lines"]:
                block["lines"].remove(line)
        found.extend(reread)
    blocks[:] = [b for b in blocks if b["lines"]]
    return found


def _place_block(blocks: list[dict[str, Any]], extra: dict[str, Any]) -> None:
    for line in extra["lines"]:
        lx0, ly0, lx1, ly1 = line["bbox"]
        cy = (ly0 + ly1) / 2
        host = None
        for block in blocks:
            bx0, by0, bx1, by1 = block["bbox"]
            if by0 <= cy <= by1:
                gap = max(bx0 - lx1, lx0 - bx1, 0)
                if host is None or gap < host[0]:
                    host = (gap, block)
        if host is None:
            blocks.append({"bbox": line["bbox"], "lines": [line]})
            continue
        block = host[1]
        block["lines"].append(line)
        block["lines"].sort(key=lambda l: (round(l["bbox"][1] / 4.0), l["bbox"][0]))
        block["bbox"] = tuple(fitz.Rect(block["bbox"]) | fitz.Rect(line["bbox"]))


def _is_bullet_line(text: str) -> bool:
    return bool(
        _BULLET_ONLY_RE.match(text)
        or _LEADING_THAI_BULLET_RE.match(text)
        or _LEADING_LATIN_BULLET_RE.match(text)
        or text.lstrip().startswith("•")
    )


def _fix_bullets(block: dict[str, Any], bulleted: bool) -> None:
    merged: list[dict[str, Any]] = []
    pending_bullet = False
    for line in block["lines"]:
        text = line["text"]
        if _BULLET_ONLY_RE.match(text) and (line["bbox"][2] - line["bbox"][0]) < 20:
            pending_bullet = True
            continue
        text = _LEADING_THAI_BULLET_RE.sub("• ", text)
        if bulleted:
            text = _LEADING_LATIN_BULLET_RE.sub("• ", text)
        if pending_bullet and not text.startswith("•"):
            text = "• " + text
        pending_bullet = False
        merged.append({**line, "text": text})
    block["lines"] = merged
