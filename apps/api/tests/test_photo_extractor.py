import io
import zipfile

import cv2
import fitz
import numpy as np

from app.services.photo_extractor import extract_candidate_photo


def _make_portrait_bgr(width: int = 240, height: int = 300) -> np.ndarray:
    """Create a synthetic textured portrait-like RGB/BGR image with >120 colours."""
    y = np.linspace(40, 220, height, dtype=np.uint8)[:, None]
    x = np.linspace(30, 210, width, dtype=np.uint8)[None, :]
    b = np.broadcast_to(x, (height, width)).copy()
    g = np.broadcast_to(y, (height, width)).copy()
    r = ((x.astype(np.int32) + y.astype(np.int32)) // 2).astype(np.uint8)
    img = np.stack([b, g, r], axis=-1)
    # Add a clear face-like oval + eyes/mouth gradient so it has realistic contrast
    cv2.ellipse(img, (width // 2, int(height * 0.42)), (width // 4, height // 4), 0, 0, 360, (175, 200, 230), -1)
    cv2.circle(img, (int(width * 0.42), int(height * 0.36)), 10, (40, 45, 55), -1)
    cv2.circle(img, (int(width * 0.58), int(height * 0.36)), 10, (40, 45, 55), -1)
    return img


def test_extract_photo_from_pdf_skips_flat_logo_and_returns_portrait() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "Candidate Resume", fontsize=16)

    # Flat monochrome square icon (should be rejected by colour variety filter)
    flat = np.full((120, 120, 3), 200, dtype=np.uint8)
    _, flat_png = cv2.imencode(".png", flat)
    page.insert_image(fitz.Rect(50, 90, 130, 170), stream=flat_png.tobytes())

    # Real textured portrait photo
    portrait = _make_portrait_bgr()
    _, port_jpg = cv2.imencode(".jpg", portrait)
    page.insert_image(fitz.Rect(420, 45, 540, 195), stream=port_jpg.tobytes())

    pdf_bytes = doc.tobytes()
    doc.close()

    result = extract_candidate_photo(pdf_bytes, "pdf")
    assert result is not None
    assert result.startswith("data:image/jpeg;base64,")


def test_extract_photo_from_docx_media() -> None:
    portrait = _make_portrait_bgr()
    _, port_jpg = cv2.imencode(".jpg", portrait)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("word/media/image1.jpg", port_jpg.tobytes())

    result = extract_candidate_photo(buf.getvalue(), "docx")
    assert result is not None
    assert result.startswith("data:image/jpeg;base64,")


def test_extract_photo_from_image_and_scanned_pdf_via_face_detector(monkeypatch) -> None:
    # Mock Haar face detection proportionally to verify image-resume & scanned-PDF crop pipeline
    monkeypatch.setattr(
        "app.services.photo_extractor._detect_faces_bgr",
        lambda bgr: [
            (
                int(420 * bgr.shape[1] / 600),
                int(60 * bgr.shape[0] / 800),
                int(100 * bgr.shape[1] / 600),
                int(100 * bgr.shape[0] / 800),
            )
        ],
    )

    page_img = np.zeros((800, 600, 3), dtype=np.uint8)
    # Paint rich portrait texture in the face crop region
    portrait_patch = _make_portrait_bgr(300, 320)
    page_img[10:330, 300:600] = portrait_patch
    _, img_png = cv2.imencode(".png", page_img)

    # 1) Direct image resume
    img_res = extract_candidate_photo(img_png.tobytes(), "image")
    assert img_res is not None
    assert img_res.startswith("data:image/jpeg;base64,")

    # 2) Scanned PDF (single full-page image > 45% page area -> hits Pass 2 face crop)
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_image(fitz.Rect(0, 0, 600, 800), stream=img_png.tobytes())
    scanned_pdf = doc.tobytes()
    doc.close()

    pdf_res = extract_candidate_photo(scanned_pdf, "pdf")
    assert pdf_res is not None
    assert pdf_res.startswith("data:image/jpeg;base64,")
