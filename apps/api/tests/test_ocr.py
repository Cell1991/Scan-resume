import io
from types import SimpleNamespace

import fitz
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app.main import app
from app.services.reading import ocr
from app.services.reading.pdf_parser import parse_resume_bytes

client = TestClient(app)

SAMPLE_OCR_TEXT = "\n".join(
    [
        "สมชาย ใจดี",
        "somchai@example.com  081-234-5678",
        "ประสบการณ์ทำงาน",
        "Developed REST APIs with Python and FastAPI",
        "ลดเวลาประมวลผลลง 35%",
        "การศึกษา",
        "Chulalongkorn University",
        "ทักษะ",
        "Python, Docker, PostgreSQL",
    ]
)


def _blank_png(width: int = 1200, height: int = 1600) -> bytes:
    img = Image.new("RGB", (width, height), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _scanned_pdf_bytes() -> bytes:
    with ocr.image_to_pdf_document(_blank_png()) as doc:
        return doc.tobytes()


def _fake_settings(*, ocr_enabled: bool = True, job_score_enabled: bool = True, api_key: str = "test-key"):
    return SimpleNamespace(
        ocr_enabled=ocr_enabled,
        ocr_dpi=300,
        ocr_min_chars_per_page=50,
        job_score_enabled=job_score_enabled,
        job_score_api_key=api_key,
    )


def _enable_mock_ocr(monkeypatch: pytest.MonkeyPatch, text: str = SAMPLE_OCR_TEXT) -> None:
    monkeypatch.setattr(ocr, "get_settings", lambda: _fake_settings())
    monkeypatch.setattr(ocr, "ocr_image_uat", lambda *args, **kwargs: text)


def test_clean_ocr_text_joins_split_sara_am():
    assert ocr.clean_ocr_text("ทํ างาน ประจํ า") == "ทำงาน ประจำ"


def test_small_upload_is_enlarged_before_ocr_and_large_one_is_not():
    small = Image.new("RGB", (620, 877), "white")
    big = ocr.upscale_low_resolution(small)
    assert max(big.size) == 2400 and big.size[0] / big.size[1] == pytest.approx(620 / 877, rel=0.01)

    large = Image.new("RGB", (2000, 2800), "white")
    assert ocr.upscale_low_resolution(large) is large


def test_image_resume_is_read_with_api_ocr(monkeypatch: pytest.MonkeyPatch):
    _enable_mock_ocr(monkeypatch)
    parsed = parse_resume_bytes(_blank_png(), "resume.png")

    assert parsed.metadata.text_source == "ocr"
    assert parsed.metadata.ocr_page_count == 1
    assert parsed.metadata.ocr_engine == "uat_ocr_api"
    assert parsed.contact.email == "somchai@example.com"
    assert "Python" in parsed.raw_text


def test_scanned_pdf_is_read_with_api_ocr(monkeypatch: pytest.MonkeyPatch):
    _enable_mock_ocr(monkeypatch)
    parsed = parse_resume_bytes(_scanned_pdf_bytes(), "scanned.pdf")

    assert parsed.metadata.text_source == "ocr"
    assert parsed.metadata.ocr_page_count == 1
    assert parsed.metadata.ocr_engine == "uat_ocr_api"
    assert "Chulalongkorn University" in parsed.raw_text


def test_mixed_pdf_only_ocrs_image_pages(monkeypatch: pytest.MonkeyPatch):
    calls: list[int] = []

    def fake_ocr_image(*args, **kwargs):
        calls.append(1)
        return "สมหญิง มั่นคง\nsomying@example.com\nทักษะ: Figma, SQL"

    monkeypatch.setattr(ocr, "get_settings", lambda: _fake_settings())
    monkeypatch.setattr(ocr, "ocr_image_uat", fake_ocr_image)

    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text(
        (72, 72),
        "Somchai Jaidee\nsomchai@example.com\n"
        "Experience: Senior Backend Developer building APIs with Python, FastAPI and PostgreSQL.",
    )
    img_doc = ocr.image_to_pdf_document(_blank_png())
    doc.insert_pdf(img_doc)
    img_doc.close()
    mixed_bytes = doc.tobytes()
    doc.close()

    parsed = parse_resume_bytes(mixed_bytes, "mixed.pdf")
    assert len(calls) == 1
    assert parsed.metadata.ocr_page_count == 1
    assert parsed.metadata.text_source == "mixed"
    assert "somchai@example.com" in parsed.raw_text
    assert "Figma" in parsed.raw_text


def test_scan_endpoint_reports_api_ocr_source(monkeypatch: pytest.MonkeyPatch):
    _enable_mock_ocr(monkeypatch)
    response = client.post(
        "/api/scan",
        files={"file": ("resume.png", _blank_png(), "image/png")},
        data={"job_title": "Backend Engineer", "required_hard_skills": "Python,FastAPI,PostgreSQL"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ocrEngine"] == "uat_ocr_api"
    assert body["ocrConfidence"] > 0
    assert "Python" in body["extractedText"]


def test_falls_back_cleanly_when_ocr_unavailable(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(ocr, "get_settings", lambda: _fake_settings(job_score_enabled=False, api_key=""))
    parsed = parse_resume_bytes(_scanned_pdf_bytes(), "scanned.pdf")
    assert parsed.metadata.ocr_page_count == 0
    assert parsed.metadata.text_source == "none"
    assert parsed.ats_check.is_ats_friendly is False
    assert parsed.ats_check.warnings
