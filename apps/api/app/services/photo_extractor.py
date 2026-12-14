"""Pull the candidate's portrait photo out of a resume file.

Works on images embedded in PDF and DOCX files. A resume uploaded as a single
picture (or a scanned PDF) is one big image, so there is nothing to pick from
without face detection and those return None.

A portrait is told apart from logos, icons and backgrounds by shape and
content: portrait or square, not tiny, not covering most of the page, and
with the colour variety of a photograph rather than flat artwork.
"""

from __future__ import annotations

import base64
import io
import logging
import zipfile

import fitz  # PyMuPDF
import numpy as np

logger = logging.getLogger(__name__)

_MIN_SIDE_PX = 80  # smaller than this is an icon
_MIN_ASPECT, _MAX_ASPECT = 0.85, 1.7  # height / width: square up to tall portrait
_MIN_SIDE_PT = 40  # drawn size on the PDF page, in points
_MAX_PAGE_SHARE = 0.35  # covers more of the page than this: background / scan
_MIN_COLOURS = 120  # distinct quantised colours in a 48x48 thumbnail
_OUT_MAX_SIDE = 320
_PDF_PAGES = 2  # the photo sits at the top of the resume


def extract_candidate_photo(content: bytes, file_type: str) -> str | None:
    """Return the portrait as a JPEG data URL, or None when none is found."""
    try:
        if file_type == "pdf":
            images = _pdf_images(content)
        elif file_type == "docx":
            images = _docx_images(content)
        else:
            return None
        for pix in images:
            if _looks_like_photo(pix):
                return _to_data_url(pix)
    except Exception:  # a photo is a nice-to-have; never fail the scan over it
        logger.warning("candidate photo extraction failed", exc_info=True)
    return None


def _pdf_images(content: bytes):
    with fitz.open(stream=content, filetype="pdf") as doc:
        for page in doc.pages(0, min(_PDF_PAGES, doc.page_count)):
            page_area = abs(page.rect)
            seen: set[int] = set()
            infos = page.get_image_info(xrefs=True)
            # top of the page first, larger first on the same row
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
                    pix = fitz.Pixmap(doc, xref)
                except Exception:
                    continue
                yield _rgb(pix)


def _docx_images(content: bytes):
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        names = sorted(
            n for n in zf.namelist()
            if n.startswith("word/media/") and n.lower().endswith((".png", ".jpg", ".jpeg"))
        )
        for name in names:
            try:
                pix = fitz.Pixmap(zf.read(name))
            except Exception:
                continue
            yield _rgb(pix)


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


def _to_data_url(pix: fitz.Pixmap) -> str:
    import cv2

    arr = cv2.cvtColor(_array(pix), cv2.COLOR_RGB2BGR)
    scale = min(1.0, _OUT_MAX_SIDE / max(pix.width, pix.height))
    if scale < 1.0:
        size = (max(1, round(pix.width * scale)), max(1, round(pix.height * scale)))
        arr = cv2.resize(arr, size, interpolation=cv2.INTER_AREA)
    ok, jpeg = cv2.imencode(".jpg", arr, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise ValueError("JPEG encoding failed")
    return "data:image/jpeg;base64," + base64.b64encode(jpeg.tobytes()).decode("ascii")
