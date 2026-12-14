"""Pull the candidate's portrait photo out of a resume file (PDF, DOCX, or image).

Strategy:
1. PDF:
   - Pass 1: inspect embedded images on pages 1-2; prefer any portrait-shaped
     image where a human face is detected, falling back to colour-rich
     portrait-shaped images.
   - Pass 2: if no embedded portrait was found (e.g. scanned PDF, phone photo
     PDF, or Canva/Figma vector-masked image), render page 1 and locate the
     candidate's face with OpenCV Haar cascades, then crop a clean 3:4 portrait.
2. Image (PNG/JPG/WEBP):
   - Detect the candidate's face and crop a clean 3:4 portrait.
3. DOCX:
   - Inspect embedded media images; prefer a face-containing portrait, falling
     back to colour-rich portrait-shaped images.
"""

from __future__ import annotations

import base64
import io
import logging
from pathlib import Path
import zipfile

import cv2
import fitz  # PyMuPDF
import numpy as np

logger = logging.getLogger(__name__)

_MIN_SIDE_PX = 70  # smaller than this is an icon
_MIN_ASPECT, _MAX_ASPECT = 0.72, 1.85  # height / width
_MIN_SIDE_PT = 36  # drawn size on the PDF page, in points
_MAX_PAGE_SHARE = 0.45  # covers more of the page than this: background / scan
_MIN_COLOURS = 120  # distinct quantised colours in a 48x48 thumbnail
_OUT_MAX_SIDE = 320
_PDF_PAGES = 2

_CASCADE_DEFAULT: cv2.CascadeClassifier | None = None
_CASCADE_ALT2: cv2.CascadeClassifier | None = None


def _get_cascades() -> list[cv2.CascadeClassifier]:
    global _CASCADE_DEFAULT, _CASCADE_ALT2
    if _CASCADE_DEFAULT is None:
        haar_dir = Path(cv2.data.haarcascades)
        c1 = cv2.CascadeClassifier(str(haar_dir / "haarcascade_frontalface_default.xml"))
        c2 = cv2.CascadeClassifier(str(haar_dir / "haarcascade_frontalface_alt2.xml"))
        _CASCADE_DEFAULT = c1 if not c1.empty() else cv2.CascadeClassifier()
        _CASCADE_ALT2 = c2 if not c2.empty() else cv2.CascadeClassifier()
    return [c for c in (_CASCADE_DEFAULT, _CASCADE_ALT2) if not c.empty()]


def extract_candidate_photo(content: bytes, file_type: str) -> str | None:
    """Return the candidate's portrait as a JPEG data URL, or None if not found."""
    try:
        if file_type == "pdf":
            return _extract_from_pdf(content)
        if file_type == "docx":
            return _extract_from_docx(content)
        if file_type == "image":
            return _extract_from_image_bytes(content)
        return None
    except Exception:  # a photo is a nice-to-have; never fail the scan over it
        logger.warning("candidate photo extraction failed", exc_info=True)
    return None


def _extract_from_pdf(content: bytes) -> str | None:
    fallback_pix: fitz.Pixmap | None = None
    with fitz.open(stream=content, filetype="pdf") as doc:
        for page in doc.pages(0, min(_PDF_PAGES, doc.page_count)):
            page_area = abs(page.rect)
            seen: set[int] = set()
            infos = page.get_image_info(xrefs=True)
            # Top of the page first, larger first on the same row
            infos.sort(key=lambda i: (round(i["bbox"][1] / 50), -abs(fitz.Rect(i["bbox"]))))
            for info in infos:
                xref = info.get("xref") or 0
                if not xref or xref in seen:
                    continue
                seen.add(xref)
                box = fitz.Rect(info["bbox"])
                if min(box.width, box.height) < _MIN_SIDE_PT:
                    continue
                if page_area and abs(box) / page_area > _MAX_PAGE_SHARE:
                    continue
                if not _portrait_shape(box.width, box.height):
                    continue
                try:
                    pix = _rgb(fitz.Pixmap(doc, xref))
                except Exception:
                    continue
                if not _looks_like_photo(pix):
                    continue
                bgr = cv2.cvtColor(_array(pix), cv2.COLOR_RGB2BGR)
                if _has_face(bgr):
                    return _bgr_to_data_url(bgr)
                if fallback_pix is None:
                    fallback_pix = pix

        if fallback_pix is not None:
            return _pix_to_data_url(fallback_pix)

        # Pass 2: Scanned / flattened / vector-masked PDF -> render page 1 & detect face
        if doc.page_count > 0:
            page0 = doc.load_page(0)
            scale = min(2.2, max(1.5, 1100.0 / max(1.0, page0.rect.width)))
            rendered = _rgb(page0.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False))
            page_bgr = cv2.cvtColor(_array(rendered), cv2.COLOR_RGB2BGR)
            cropped = _detect_face_crop_bgr(page_bgr)
            if cropped is not None:
                return _bgr_to_data_url(cropped)

    return None


def _extract_from_docx(content: bytes) -> str | None:
    fallback_pix: fitz.Pixmap | None = None
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        names = sorted(
            n for n in zf.namelist()
            if n.startswith("word/media/")
            and n.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        )
        for name in names:
            try:
                raw = zf.read(name)
                pix = _rgb(fitz.Pixmap(raw))
            except Exception:
                continue
            if not _looks_like_photo(pix):
                continue
            bgr = cv2.cvtColor(_array(pix), cv2.COLOR_RGB2BGR)
            if _has_face(bgr):
                return _bgr_to_data_url(bgr)
            if fallback_pix is None:
                fallback_pix = pix

    if fallback_pix is not None:
        return _pix_to_data_url(fallback_pix)
    return None


def _extract_from_image_bytes(content: bytes) -> str | None:
    arr = np.frombuffer(content, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None or bgr.size == 0:
        return None
    cropped = _detect_face_crop_bgr(bgr)
    if cropped is not None:
        return _bgr_to_data_url(cropped)
    # If the uploaded image ITSELF is already a standalone portrait photo, accept it
    h, w = bgr.shape[:2]
    if min(w, h) >= _MIN_SIDE_PX and _portrait_shape(w, h) and max(w, h) <= 900:
        if _has_face(bgr):
            return _bgr_to_data_url(bgr)
    return None


def _detect_faces_bgr(bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    cascades = _get_cascades()
    if not cascades:
        return []
    h, w = bgr.shape[:2]
    if min(w, h) < 40:
        return []

    max_dim = 1200.0
    scale = min(1.0, max_dim / max(w, h))
    small = cv2.resize(bgr, (max(1, round(w * scale)), max(1, round(h * scale))), interpolation=cv2.INTER_AREA) if scale < 1.0 else bgr
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)

    min_face = max(28, round(min(small.shape[:2]) * 0.04))
    detections: list[tuple[int, int, int, int]] = []
    for cascade in cascades:
        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(min_face, min_face),
        )
        if len(faces) > 0:
            for (fx, fy, fw, fh) in faces:
                detections.append((
                    round(fx / scale),
                    round(fy / scale),
                    round(fw / scale),
                    round(fh / scale),
                ))
            break
    return detections


def _has_face(bgr: np.ndarray) -> bool:
    return len(_detect_faces_bgr(bgr)) > 0


def _detect_face_crop_bgr(bgr: np.ndarray) -> np.ndarray | None:
    """Locate the primary candidate face and crop a clean ~3:4 portrait around it."""
    faces = _detect_faces_bgr(bgr)
    if not faces:
        return None
    h, w = bgr.shape[:2]
    # Prefer largest face in the upper 70% of the page (where resume portraits sit)
    faces.sort(key=lambda b: (0 if (b[1] + b[3] / 2) <= h * 0.72 else 1, -(b[2] * b[3])))
    fx, fy, fw, fh = faces[0]

    # Expand face box into a natural head-and-shoulders resume portrait
    pad_x = int(round(fw * 0.55))
    pad_top = int(round(fh * 0.48))
    pad_bot = int(round(fh * 0.92))

    x1 = max(0, fx - pad_x)
    x2 = min(w, fx + fw + pad_x)
    y1 = max(0, fy - pad_top)
    y2 = min(h, fy + fh + pad_bot)

    cw, ch = x2 - x1, y2 - y1
    if cw < 48 or ch < 48:
        return None
    crop = bgr[y1:y2, x1:x2]
    # Guard against flat false-positive crops (blank walls/boxes)
    if not _bgr_looks_colourful(crop):
        return None
    return crop


def _bgr_looks_colourful(bgr: np.ndarray) -> bool:
    step_y = max(1, bgr.shape[0] // 48)
    step_x = max(1, bgr.shape[1] // 48)
    thumb = bgr[::step_y, ::step_x] >> 3
    colours = np.unique(
        (thumb[..., 0].astype(np.int32) << 10)
        | (thumb[..., 1].astype(np.int32) << 5)
        | thumb[..., 2]
    )
    return colours.size >= 80


def _rgb(pix: fitz.Pixmap) -> fitz.Pixmap:
    if pix.colorspace is None or pix.colorspace.n != 3 or pix.alpha:
        pix = fitz.Pixmap(fitz.csRGB, pix, 0)
    return pix


def _portrait_shape(width: float, height: float) -> bool:
    return width > 0 and _MIN_ASPECT <= height / width <= _MAX_ASPECT


def _looks_like_photo(pix: fitz.Pixmap) -> bool:
    if min(pix.width, pix.height) < _MIN_SIDE_PX:
        return False
    if not _portrait_shape(pix.width, pix.height):
        return False
    arr = _array(pix)
    step_y = max(1, arr.shape[0] // 48)
    step_x = max(1, arr.shape[1] // 48)
    thumb = arr[::step_y, ::step_x] >> 3  # 5 bits per channel
    colours = np.unique(
        (thumb[..., 0].astype(np.int32) << 10)
        | (thumb[..., 1].astype(np.int32) << 5)
        | thumb[..., 2]
    )
    return colours.size >= _MIN_COLOURS


def _array(pix: fitz.Pixmap) -> np.ndarray:
    arr = np.frombuffer(pix.samples, dtype=np.uint8)
    return arr.reshape(pix.height, pix.stride)[:, : pix.width * 3].reshape(pix.height, pix.width, 3)


def _pix_to_data_url(pix: fitz.Pixmap) -> str:
    bgr = cv2.cvtColor(_array(pix), cv2.COLOR_RGB2BGR)
    return _bgr_to_data_url(bgr)


def _bgr_to_data_url(bgr: np.ndarray) -> str:
    h, w = bgr.shape[:2]
    scale = min(1.0, _OUT_MAX_SIDE / max(w, h))
    if scale < 1.0:
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        bgr = cv2.resize(bgr, size, interpolation=cv2.INTER_AREA)
    ok, jpeg = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 88])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return "data:image/jpeg;base64," + base64.b64encode(jpeg.tobytes()).decode("ascii")
