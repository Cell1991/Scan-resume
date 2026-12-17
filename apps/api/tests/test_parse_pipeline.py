import io

from docx import Document
from fastapi.testclient import TestClient
import fitz

from app.main import app
from app.services.reading.pdf_parser import parse_resume_bytes

client = TestClient(app)


def _build_clean_single_column_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 75
    lines = [
        ("JANE DOE", 14),
        ("jane.doe@example.com | +1 415-555-0199 | https://github.com/janedoe", 10),
        ("Summary", 12),
        (
            "Backend software engineer with 5 years of experience designing scalable APIs, "
            "distributed data pipelines, and cloud infrastructure using Python and FastAPI.",
            10,
        ),
        ("Work Experience", 12),
        ("Senior Backend Engineer - Acme Corp", 10),
        (
            "- Architected a high-throughput resume ingestion microservice in FastAPI, "
            "cutting average p95 latency by 42% across 120k daily requests.",
            10,
        ),
        (
            "- Implemented automated PostgreSQL indexing and query tuning pipelines, "
            "reducing monthly cloud database expenditure by 28%.",
            10,
        ),
        (
            "- Led a cross-functional squad of 4 engineers to deliver containerized Docker "
            "deployments with zero-downtime CI/CD releases.",
            10,
        ),
        ("Education", 12),
        ("B.S. in Computer Science, State University (2016 - 2020)", 10),
        ("Skills", 12),
        ("Python, FastAPI, PostgreSQL, Docker, AWS, PyMuPDF, TypeScript, Git, CI/CD", 10),
    ]
    for text, size in lines:
        rect = fitz.Rect(50, y, 545, y + 40)
        page.insert_textbox(rect, text, fontsize=size)
        y += 38 if len(text) > 85 else 24

    # Add a right-aligned date on the same line as the role title (should NOT trigger multi-column)
    page.insert_text((455, 223), "Jan 2022 - Present", fontsize=9)
    return doc.tobytes()


def _build_two_column_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)

    # Full-width top barrier
    page.insert_textbox(
        fitz.Rect(40, 80, 555, 130),
        "ALEX SMITH\nalex.smith@example.com | 081-999-8888",
        fontsize=11,
    )

    # Left sidebar column
    page.insert_textbox(
        fitz.Rect(40, 150, 210, 520),
        (
            "Skills\n"
            "- Python\n- FastAPI\n- Docker\n- PostgreSQL\n- Kubernetes\n\n"
            "Education\n"
            "B.Eng. Software Engineering\nChulalongkorn University\nGPA 3.75"
        ),
        fontsize=10,
    )

    # Right main column
    page.insert_textbox(
        fitz.Rect(240, 150, 555, 520),
        (
            "Work Experience\n"
            "Backend Developer at TechCorp\n"
            "- Engineered RESTful APIs serving 50,000 active users with 99.95% uptime.\n"
            "- Built automated PDF document processing pipelines and search indexing.\n"
            "- Collaborated with product and frontend engineers across agile sprints."
        ),
        fontsize=10,
    )
    return doc.tobytes()


def _build_scanned_empty_text_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # Draw a vector rectangle without selectable text
    page.draw_rect(fitz.Rect(50, 50, 500, 700), color=(0, 0, 0))
    return doc.tobytes()


def _build_docx_with_table_and_header_contact() -> bytes:
    doc = Document()
    # Trap contact info inside Word Header (classic ATS failure mode)
    header = doc.sections[0].header
    header.paragraphs[0].text = "trapped.email@example.com | 089-555-1234"

    doc.add_paragraph("สมหญิง วิศวกรซอฟต์แวร์")
    doc.add_paragraph("ประสบการณ์ทำงาน")
    doc.add_paragraph(
        "- พัฒนาและปรับปรุงระบบหลังบ้านด้วย Python และ FastAPI ให้รองรับผู้ใช้งานพร้อมกันมากกว่า 20,000 คน"
    )
    doc.add_paragraph(
        "- ลดเวลาการประมวลผลไฟล์เอกสาร PDF ลง 55% ด้วยการปรับโครงสร้างคิวงานและแคชข้อมูล"
    )
    doc.add_paragraph("การศึกษา")
    doc.add_paragraph("วิทยาศาสตรบัณฑิต สาขาวิทยาการคอมพิวเตอร์ มหาวิทยาลัยชั้นนำ")
    doc.add_paragraph("ทักษะ")

    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Backend"
    table.cell(0, 1).text = "Python, FastAPI, PostgreSQL"
    table.cell(1, 0).text = "DevOps"
    table.cell(1, 1).text = "Docker, Linux, GitHub Actions"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_clean_single_column_pdf_passes_ats_without_false_multicolumn() -> None:
    pdf_bytes = _build_clean_single_column_pdf()
    parsed = parse_resume_bytes(pdf_bytes, "jane_doe.pdf")

    assert parsed.ats_check.is_ats_friendly is True
    assert parsed.ats_check.ats_readability_score >= 85
    assert parsed.ats_check.has_multi_column is False
    assert parsed.ats_check.is_scanned_pdf is False
    assert parsed.contact.email == "jane.doe@example.com"
    assert parsed.contact.github_url == "https://github.com/janedoe"
    assert parsed.missing_standard_sections == []
    assert len(parsed.bullets) == 3
    # Verify PDF-wrapped continuation lines were rejoined cleanly (critical for Phase 3 XYZ metrics!)
    assert "42% across 120k daily requests" in parsed.bullets[0]
    assert "28%" in parsed.bullets[1]
    assert parsed.metadata.detected_language == "en"


def test_pdf_contact_in_top_margin_flagged() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # Place email in extreme top 8% margin (y < 67.36)
    page.insert_text((50, 30), "margin.only@example.com | +66 81-222-3333", fontsize=10)
    page.insert_textbox(
        fitz.Rect(50, 120, 545, 700),
        (
            "Experience\n"
            "- Built scalable distributed backend systems in Python serving 100k requests daily.\n"
            "Education\n"
            "B.S. Computer Science\n"
            "Skills\n"
            "Python, FastAPI, Docker, PostgreSQL"
        ),
        fontsize=10,
    )
    parsed = parse_resume_bytes(doc.tobytes(), "margin_contact.pdf")
    doc.close()

    assert parsed.ats_check.has_header_footer_contact is True
    assert parsed.ats_check.is_ats_friendly is False
    assert any(i.code == "CONTACT_IN_HEADER_FOOTER" for i in parsed.ats_check.issues)


def test_two_column_pdf_detected_and_reading_order_preserved() -> None:
    pdf_bytes = _build_two_column_pdf()
    parsed = parse_resume_bytes(pdf_bytes, "alex_two_col.pdf")

    assert parsed.ats_check.has_multi_column is True
    issue_codes = {i.code for i in parsed.ats_check.issues}
    assert "MULTI_COLUMN_LAYOUT" in issue_codes
    # Top barrier appears before left column, and left column before right column
    assert parsed.raw_text.index("ALEX SMITH") < parsed.raw_text.index("Skills")
    assert parsed.raw_text.index("Chulalongkorn University") < parsed.raw_text.index(
        "Work Experience"
    )


def test_scanned_pdf_flagged_as_critical_ats_failure() -> None:
    pdf_bytes = _build_scanned_empty_text_pdf()
    parsed = parse_resume_bytes(pdf_bytes, "scanned.pdf")

    assert parsed.ats_check.is_scanned_pdf is True
    assert parsed.ats_check.is_ats_friendly is False
    assert parsed.ats_check.ats_readability_score <= 25
    assert any(
        i.code == "SCANNED_PDF" and i.severity == "critical"
        for i in parsed.ats_check.issues
    )


def test_docx_detects_tables_and_header_footer_contact_and_extracts_thai() -> None:
    docx_bytes = _build_docx_with_table_and_header_contact()
    parsed = parse_resume_bytes(docx_bytes, "somying_resume.docx")

    assert parsed.ats_check.has_tables is True
    assert parsed.ats_check.has_header_footer_contact is True
    assert parsed.ats_check.is_ats_friendly is False  # critical header/footer contact issue
    issue_codes = {i.code for i in parsed.ats_check.issues}
    assert "CONTACT_IN_HEADER_FOOTER" in issue_codes
    assert "TABLES_DETECTED" in issue_codes
    # Table text was still extracted
    assert "PostgreSQL" in parsed.raw_text
    assert parsed.missing_standard_sections == []
    assert parsed.metadata.detected_language in ("th", "mixed")


def test_api_parse_endpoint_end_to_end() -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    pdf_bytes = _build_clean_single_column_pdf()
    resp = client.post(
        "/api/parse",
        files={"file": ("jane_doe.pdf", pdf_bytes, "application/pdf")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ats_check"]["is_ats_friendly"] is True
    assert body["contact"]["email"] == "jane.doe@example.com"
    assert "experience" in body["sections"]

    # Reject invalid magic bytes via HTTP
    bad_resp = client.post(
        "/api/parse",
        files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
    )
    assert bad_resp.status_code == 400
    assert bad_resp.json()["detail"]["code"] == "INVALID_PDF_SIGNATURE"


def test_api_scan_endpoint_with_and_without_jd() -> None:
    pdf_bytes = _build_clean_single_column_pdf()

    # 1) Without JD -> matched & missing must be null
    resp_no_jd = client.post(
        "/api/scan",
        files={"file": ("jane_doe.pdf", pdf_bytes, "application/pdf")},
        data={"job_title": "", "job_description": ""},
    )
    assert resp_no_jd.status_code == 200
    no_jd_body = resp_no_jd.json()
    assert no_jd_body["atsPassed"] is True
    assert 0 <= no_jd_body["score"] <= 100
    assert no_jd_body["matched"] is None
    assert no_jd_body["missing"] is None
    assert any(r["label"] == "ชื่อผู้สมัคร" and r["value"] == "JANE DOE" for r in no_jd_body["info"])

    # 2) With JD -> matched & missing lists populated with canonical skills
    resp_with_jd = client.post(
        "/api/scan",
        files={"file": ("jane_doe.pdf", pdf_bytes, "application/pdf")},
        data={
            "job_title": "Backend Engineer",
            "job_description": "Looking for Python, FastAPI, PostgreSQL, Docker, Kubernetes, and Redis.",
        },
    )
    assert resp_with_jd.status_code == 200
    jd_body = resp_with_jd.json()
    assert "Python" in jd_body["matched"]
    assert "FastAPI" in jd_body["matched"]
    assert "Kubernetes" in jd_body["missing"]
    assert "Redis" in jd_body["missing"]
    assert len(jd_body["metrics"]) == 3


def test_api_scan_accepts_png_image_and_flags_ats_unfriendly() -> None:
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (100, 100), color="white").save(buf, format="PNG")
    resp = client.post(
        "/api/scan",
        files={"file": ("resume.png", buf.getvalue(), "image/png")},
        data={"job_title": "", "job_description": ""},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["atsPassed"] is False
    assert any(tip["level"] == "important" for tip in body["tips"])


def test_two_column_sidebar_extracts_right_column_large_font_name() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # Left sidebar with CONTACT INFORMATION + EDUCATION before name
    page.insert_textbox(
        fitz.Rect(35, 80, 200, 450),
        (
            "CONTACT INFORMATION\n"
            "celleb1991@gmail.com\n"
            "+66 61 349 2857\n\n"
            "EDUCATION\n"
            "B.Sc. Computer Science, Naresuan University\n"
            "2019 - 2023"
        ),
        fontsize=9.5,
    )
    # Right main column with large candidate name at top
    page.insert_textbox(
        fitz.Rect(230, 80, 560, 450),
        "Chaiwat Boonmee\n",
        fontsize=20,
    )
    page.insert_textbox(
        fitz.Rect(230, 130, 560, 450),
        "Frontend Developer\nExperience\n- Built React and TypeScript web applications.",
        fontsize=10,
    )
    parsed = parse_resume_bytes(doc.tobytes(), "sidebar_resume.pdf")
    doc.close()

    assert parsed.contact.candidate_name == "Chaiwat Boonmee"


def test_stacked_two_line_name_and_nickname_joined() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((230, 85), "THANAPHAT", fontsize=22)
    page.insert_text((230, 112), "JAIDEE (Chu)", fontsize=18)
    page.insert_text((230, 145), "Frontend Developer", fontsize=11)
    page.insert_text((50, 200), "Experience\n- Built React apps.", fontsize=10)

    parsed = parse_resume_bytes(doc.tobytes(), "stacked_name.pdf")
    doc.close()

    assert parsed.contact.candidate_name == "THANAPHAT JAIDEE (Chu)"


def test_middle_stacked_nickname_reordered_to_end() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((230, 85), "THANAPHAT", fontsize=24)
    page.insert_text((230, 108), "(Cell)", fontsize=12)
    page.insert_text((230, 136), "CHICHU", fontsize=24)
    page.insert_text((50, 200), "Experience\n- Built React apps.", fontsize=10)

    parsed = parse_resume_bytes(doc.tobytes(), "middle_nick.pdf")
    doc.close()

    assert parsed.contact.candidate_name == "THANAPHAT CHICHU (Cell)"


def test_same_row_right_aligned_nickname_captured_in_pdf() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((230, 85), "THANAPHAT", fontsize=22)
    page.insert_text((440, 85), "(Cell)", fontsize=14)
    page.insert_text((230, 112), "CHICHU", fontsize=22)
    page.insert_text((50, 200), "Experience\n- Built React apps.", fontsize=10)

    parsed = parse_resume_bytes(doc.tobytes(), "same_row_nick.pdf")
    doc.close()

    assert parsed.contact.candidate_name == "THANAPHAT CHICHU (Cell)"
