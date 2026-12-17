import io
import zipfile

import cv2
import fitz
import numpy as np

from app.services.reading.photo_extractor import extract_candidate_photo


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
        "app.services.reading.photo_extractor._detect_faces_bgr",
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


def test_face_detector_uses_local_contrast_not_global_equalize(monkeypatch) -> None:
    """A global equalizeHist on a mostly white page washed out the portrait so no face was found.
    The detector must hand the cascade a CLAHE (local contrast) image instead."""
    from app.services.reading import photo_extractor as pe

    page = np.full((1000, 700, 3), 250, dtype=np.uint8)
    page[100:300, 80:240] = _make_portrait_bgr(160, 200)

    seen: list[np.ndarray] = []

    class _RecordingCascade:
        def detectMultiScale(self, gray, **_kwargs):  # noqa: N802 - OpenCV name
            seen.append(gray.copy())
            return []

    monkeypatch.setattr(pe, "_get_cascades", lambda: [_RecordingCascade()])
    assert pe._detect_faces_bgr(page) == []
    assert len(seen) == 1

    gray = cv2.cvtColor(page, cv2.COLOR_BGR2GRAY)
    expected = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    assert np.array_equal(seen[0], expected)
    assert not np.array_equal(seen[0], cv2.equalizeHist(gray))


def test_face_crop_stops_at_photo_edges_not_heading_below() -> None:
    """The padded head-and-shoulders box used to run past the photo into the heading under it."""
    from app.services.reading.photo_extractor import _crop_face_portrait

    page = np.full((900, 700, 3), 255, dtype=np.uint8)
    px1, py1, px2, py2 = 100, 60, 315, 305  # photo on the page
    page[py1:py2, px1:px2] = _make_portrait_bgr(px2 - px1, py2 - py1)
    cv2.putText(page, "SUMMARY", (78, 335), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 3)
    cv2.putText(page, "4th-year Computer Science student", (78, 380), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)

    face = (148, 107, 123, 123)
    crop = _crop_face_portrait(page, [face])
    assert crop is not None
    assert crop.shape[0] <= py2 - py1 and crop.shape[1] <= px2 - px1
    # Nothing of the page (white paper or black text) along the crop's edges
    for edge in (crop[0], crop[-1], crop[:, 0], crop[:, -1]):
        assert (edge.max(axis=1) < 250).mean() > 0.9
        assert (edge.max(axis=1) < 30).mean() < 0.05


def test_face_crop_keeps_padding_when_photo_fills_the_image() -> None:
    from app.services.reading.photo_extractor import _crop_face_portrait

    photo = _make_portrait_bgr(400, 500)
    crop = _crop_face_portrait(photo, [(140, 120, 120, 120)])
    assert crop is not None
    # Same box as before the trim: 0.55/0.48/0.92 face-width padding, clipped to the image
    assert crop.shape[:2] == (min(500, 240 + 110) - (120 - 58), min(400, 260 + 66) - (140 - 66))
