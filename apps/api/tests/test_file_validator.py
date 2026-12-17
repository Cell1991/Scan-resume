import io
import zipfile

import fitz
import pytest

from app.core.config import Settings
from app.services.reading.file_validator import FileValidationError, validate_upload_bytes


def _make_minimal_pdf(text: str = "Hello Resume", encrypt: bool = False) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    if encrypt:
        return doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw="secret123",
            owner_pw="owner123",
        )
    return doc.tobytes()


def _make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_rejects_unsupported_extension() -> None:
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(b"hello", "malware.exe")
    assert exc.value.status_code == 400
    assert exc.value.code == "UNSUPPORTED_EXTENSION"


def test_rejects_empty_file() -> None:
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(b"", "resume.pdf")
    assert exc.value.status_code == 400
    assert exc.value.code == "EMPTY_FILE"


def test_rejects_oversized_file() -> None:
    tiny_settings = Settings(max_upload_size_bytes=128)
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(b"%PDF-" + b"A" * 200, "resume.pdf", settings=tiny_settings)
    assert exc.value.status_code == 413
    assert exc.value.code == "FILE_TOO_LARGE"


def test_rejects_spoofed_pdf_magic_bytes() -> None:
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(b"NOT_A_REAL_PDF_FILE", "fake.pdf")
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_PDF_SIGNATURE"


def test_rejects_encrypted_pdf() -> None:
    encrypted_bytes = _make_minimal_pdf("Secret", encrypt=True)
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(encrypted_bytes, "locked.pdf")
    assert exc.value.status_code == 422
    assert exc.value.code == "ENCRYPTED_PDF"


def test_accepts_pdf_mentioning_javascript_skill_in_text() -> None:
    """Developer resumes mentioning 'JavaScript' must NOT trigger active-content false positives."""
    pdf_bytes = _make_minimal_pdf("Skills: JavaScript, TypeScript, Python, FastAPI")
    validated = validate_upload_bytes(pdf_bytes, "dev_resume.pdf")
    assert validated.file_type == "pdf"


def test_rejects_pdf_with_embedded_javascript_action() -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Malicious Resume")
    catalog_xref = doc.pdf_catalog()
    doc.xref_set_key(
        catalog_xref,
        "OpenAction",
        "<< /S /JavaScript /JS (app.alert('xss')) >>",
    )
    js_pdf = doc.tobytes()
    doc.close()

    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(js_pdf, "xss.pdf")
    assert exc.value.status_code == 400
    assert exc.value.code == "ACTIVE_CONTENT_DETECTED"


def test_rejects_spoofed_docx_missing_ooxml_entries() -> None:
    fake_zip = _make_zip_bytes({"hello.txt": b"not a docx"})
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(fake_zip, "spoofed.docx")
    assert exc.value.status_code == 400
    assert exc.value.code == "INVALID_OOXML_STRUCTURE"


def test_rejects_macro_enabled_docx() -> None:
    macro_docx = _make_zip_bytes(
        {
            "[Content_Types].xml": b"<Types/>",
            "word/document.xml": b"<w:document/>",
            "word/vbaProject.bin": b"FAKE_MACRO_BINARY",
        }
    )
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(macro_docx, "macro.docx")
    assert exc.value.status_code == 400
    assert exc.value.code == "MACROS_NOT_ALLOWED"


def test_rejects_zip_bomb_ratio() -> None:
    bomb_payload = b"0" * (2 * 1024 * 1024)  # highly compressible 2 MB
    bomb_docx = _make_zip_bytes(
        {
            "[Content_Types].xml": b"<Types/>",
            "word/document.xml": bomb_payload,
        }
    )
    strict_settings = Settings(max_docx_compression_ratio=20.0)
    with pytest.raises(FileValidationError) as exc:
        validate_upload_bytes(bomb_docx, "bomb.docx", settings=strict_settings)
    assert exc.value.status_code == 413
    assert exc.value.code == "ZIP_BOMB_SUSPECTED"
