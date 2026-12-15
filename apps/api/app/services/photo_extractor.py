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
    faces = _detect_faces_bgr(bgr)
    if not faces:
        return None
    cropped = _crop_face_portrait(bgr, faces)
    if cropped is not None:
        return _bgr_to_data_url(cropped)
    # If the uploaded image ITSELF is already a standalone portrait photo, accept it
    h, w = bgr.shape[:2]
    if min(w, h) >= _MIN_SIDE_PX and _portrait_shape(w, h) and max(w, h) <= 900:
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
    # Local contrast (CLAHE), not a global equalizeHist: on a mostly white page the global
    # histogram is dominated by paper, which flattens the small portrait and hides the face.
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)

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
    return _crop_face_portrait(bgr, faces)


def _crop_face_portrait(
    bgr: np.ndarray,
    faces: list[tuple[int, int, int, int]],
) -> np.ndarray | None:
    h, w = bgr.shape[:2]
    # Prefer largest face in the upper 70% of the page (where resume portraits sit)
    ranked = sorted(
        faces,
        key=lambda b: (0 if (b[1] + b[3] / 2) <= h * 0.72 else 1, -(b[2] * b[3])),
    )
    fx, fy, fw, fh = ranked[0]

    # Expand face box into a natural head-and-shoulders resume portrait
    pad_x = int(round(fw * 0.55))
    pad_top = int(round(fh * 0.48))
    pad_bot = int(round(fh * 0.92))

    x1 = max(0, fx - pad_x)
    x2 = min(w, fx + fw + pad_x)
    y1 = max(0, fy - pad_top)
    y2 = min(h, fy + fh + pad_bot)

    x1, y1, x2, y2 = _trim_to_photo_edges(bgr, (x1, y1, x2, y2), (fx, fy, fw, fh))

    cw, ch = x2 - x1, y2 - y1
    if cw < 48 or ch < 48:
        return None
    crop = bgr[y1:y2, x1:x2]
    # Guard against flat false-positive crops (blank walls/boxes)
    if _count_quantized_colours(crop) < 80:
        return None
    return crop


_PAGE_BG_TOLERANCE = 24  # max per-channel distance from the paper colour
_EMPTY_LINE_FRACTION = 0.02  # a row/column with less "ink" than this counts as paper
_MIN_GAP_LINES = 3  # consecutive paper lines needed to call it the photo's edge


def _trim_to_photo_edges(
    bgr: np.ndarray,
    box: tuple[int, int, int, int],
    face: tuple[int, int, int, int],
) -> tuple[int, int, int, int]:
    """Shrink a padded portrait box so it stops at the photo's own edges.

    On a page, the portrait sits on paper with a small gap before the nearest text
    ("SUMMARY" just under it). Walking outward from the face, the first band of
    paper-coloured lines marks the photo's border; anything past it is page content.
    A photo that fills its area (no paper gap) keeps the original box.
    """
    x1, y1, x2, y2 = box
    fx, fy, fw, fh = face
    h, w = bgr.shape[:2]

    border = np.concatenate([bgr[0], bgr[-1], bgr[:, 0], bgr[:, -1]]).astype(np.int16)
    paper = np.median(border, axis=0)
    region = bgr[y1:y2, x1:x2].astype(np.int16)
    ink = np.abs(region - paper).max(axis=2) > _PAGE_BG_TOLERANCE  # True = not paper
    if not ink.any():
        return box


    def first_gap(profile: np.ndarray, start: int, step: int) -> int | None:
        run = 0
        i = start
        while 0 <= i < len(profile):
            if profile[i] < _EMPTY_LINE_FRACTION:
                run += 1
                if run >= _MIN_GAP_LINES:
                    return i - step * (_MIN_GAP_LINES - 1)  # first paper line of the gap
            else:
                run = 0
            i += step
        return None

    face_top, face_bot = max(0, fy - y1), min(y2 - y1 - 1, fy + fh - y1)
    face_left, face_right = max(0, fx - x1), min(x2 - x1 - 1, fx + fw - x1)

    # Rows first (text above/below the photo), then columns measured only over the rows
    # that are left, so a heading under the photo can't hide the paper beside it.
    # A second row pass then uses only the remaining columns.
    top, bot, left, right = 0, ink.shape[0], 0, ink.shape[1]
    for axis in ("rows", "cols", "rows"):
        sub = ink[top:bot, left:right]
        if axis == "rows":
            profile = sub.mean(axis=1)
            gap = first_gap(profile, face_bot - top, 1)
            new_bot = top + gap if gap is not None else bot
            gap = first_gap(profile, face_top - top, -1)
            top = top + gap + 1 if gap is not None else top
            bot = new_bot
        else:
            profile = sub.mean(axis=0)
            gap = first_gap(profile, face_right - left, 1)
            new_right = left + gap if gap is not None else right
            gap = first_gap(profile, face_left - left, -1)
            left = left + gap + 1 if gap is not None else left
            right = new_right

    new_x1, new_y1, new_x2, new_y2 = x1 + left, y1 + top, x1 + right, y1 + bot

    # Never cut into the face itself.
    new_x1, new_y1 = min(new_x1, fx), min(new_y1, fy)
    new_x2, new_y2 = max(new_x2, min(w, fx + fw)), max(new_y2, min(h, fy + fh))
    return new_x1, new_y1, new_x2, new_y2


def _count_quantized_colours(arr: np.ndarray) -> int:
    step_y = max(1, arr.shape[0] // 48)
    step_x = max(1, arr.shape[1] // 48)
    thumb = arr[::step_y, ::step_x] >> 3  # 5 bits per channel
    colours = np.unique(
        (thumb[..., 0].astype(np.int32) << 10)
        | (thumb[..., 1].astype(np.int32) << 5)
        | thumb[..., 2]
    )
    return int(colours.size)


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
    return _count_quantized_colours(_array(pix)) >= _MIN_COLOURS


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
