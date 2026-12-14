import base64
import io
import zipfile

import fitz
import numpy as np

from app.services.photo_extractor import extract_candidate_photo


def _png(arr: np.ndarray) -> bytes:
    h, w, _ = arr.shape
    return fitz.Pixmap(fitz.csRGB, w, h, np.ascontiguousarray(arr).tobytes(), 0).tobytes("png")


def _photo(w: int = 240, h: int = 320) -> bytes:
    """Gradient plus noise: the colour variety of a photograph."""
    rng = np.random.default_rng(0)
    y, x = np.mgrid[0:h, 0:w]
    base = np.stack([x * 255 // w, y * 255 // h, (x + y) * 255 // (w + h)], axis=-1)
    noise = rng.integers(-30, 30, size=(h, w, 3))
    return _png(np.clip(base + noise, 0, 255).astype(np.uint8))


def _flat(w: int, h: int) -> bytes:
    """Two flat colours: a logo or icon."""
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:, : w // 2] = (20, 90, 200)
    arr[:, w // 2 :] = (255, 255, 255)
    return _png(arr)


def _pdf(*images: tuple[bytes, fitz.Rect]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()  # A4-ish 595x842
    page.insert_text((200, 80), "Somchai Jaidee")
    for data, rect in images:
        page.insert_image(rect, stream=data)
    return doc.tobytes()


def _decode(data_url: str) -> fitz.Pixmap:
    assert data_url.startswith("data:image/jpeg;base64,")
    return fitz.Pixmap(base64.b64decode(data_url.split(",", 1)[1]))


def test_pdf_portrait_is_extracted_and_logo_skipped():
    pdf = _pdf(
        (_flat(200, 200), fitz.Rect(450, 40, 550, 140)),  # logo first in the stream
        (_photo(600, 800), fitz.Rect(40, 40, 160, 200)),
    )
    url = extract_candidate_photo(pdf, "pdf")
    assert url is not None
    pix = _decode(url)
    assert max(pix.width, pix.height) <= 320
    assert pix.height > pix.width  # kept the portrait shape


def test_pdf_without_photo_returns_none():
    pdf = _pdf(
        (_flat(200, 200), fitz.Rect(450, 40, 550, 140)),
        (_photo(800, 200), fitz.Rect(40, 700, 560, 830)),  # wide banner
    )
    assert extract_candidate_photo(pdf, "pdf") is None


def test_full_page_scan_is_not_taken_as_photo():
    pdf = _pdf((_photo(1240, 1754), fitz.Rect(0, 0, 595, 842)))
    assert extract_candidate_photo(pdf, "pdf") is None


def test_docx_portrait_is_extracted():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("word/media/image1.png", _flat(120, 120))
        zf.writestr("word/media/image2.png", _photo())
    assert extract_candidate_photo(buf.getvalue(), "docx") is not None


def test_image_upload_and_garbage_return_none():
    assert extract_candidate_photo(_photo(), "image") is None
    assert extract_candidate_photo(b"not a pdf", "pdf") is None
