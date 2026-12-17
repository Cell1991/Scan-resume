from datetime import date
import json
from pathlib import Path

from fastapi.testclient import TestClient
import fitz
import pytest

from app.core.config import Settings
from app.main import app
from app.services.scoring.hr_analyzer import extract_candidate_profile
from app.services.extraction.section_parser import extract_contact_info, segment_sections

client = TestClient(app)


def _make_pdf_bytes(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    for idx, line in enumerate(lines):
        size = 16 if idx == 0 else 10
        page.insert_textbox(fitz.Rect(50, y, 545, y + 40), line, fontsize=size)
        y += 30 if len(line) > 80 else 22
    pdf = doc.tobytes()
    doc.close()
    return pdf


def test_extract_candidate_profile_experience_education_languages_links() -> None:
    raw = """
    SOMCHAI JAIDEE (Pop)
    Age: 26
    somchai@example.com | 081-234-5678 | github.com/somchaidev | linkedin.com/in/somchai-j
    Work Experience
    Frontend Engineer - Siam Tech (Jan 2023 - Dec 2025)
    - Built React and TypeScript web apps serving 50,000 users, cutting load time by 40%.
    Software Intern - ABC Co. (Jun 2022 - Sep 2022)
    - Developed UI components with Tailwind CSS.
    Education
    B.Sc. Computer Science, Chulalongkorn University
    GPAX: 3.72
    Languages
    Thai (Native), English (Fluent), TOEIC 820
    Skills
    React, TypeScript, Next.js, Docker, PostgreSQL, Git
    """
    sections, _, _ = segment_sections(raw)
    contact = extract_contact_info(raw)
    profile = extract_candidate_profile(raw, sections, contact, today=date(2026, 12, 11))

    assert profile.experience_months >= 30
    assert profile.seniority_level == "ระดับกลาง"
    assert profile.gpax == "3.72"
    assert profile.education and "Computer Science" in profile.education
    assert any("TOEIC 820" in lang for lang in profile.languages)
    assert profile.github_url == "https://github.com/somchaidev"
    assert profile.linkedin_url == "https://linkedin.com/in/somchai-j"


def test_scan_endpoint_returns_hr_decision_must_have_evidence_and_questions() -> None:
    strong_pdf = _make_pdf_bytes([
        "SOMCHAI JAIDEE (Pop)",
        "Age: 26 | somchai@example.com | 081-234-5678 | github.com/somchaidev",
        "Experience",
        "Frontend Developer - Tech Co (Jan 2023 - Present)",
        "- Engineered dashboards with React, TypeScript, HTML/CSS, and Git, reducing latency by 35%.",
        "- Collaborated with team using Agile sprint and Docker CI/CD deployments.",
        "Education",
        "B.Sc. Computer Science, Chulalongkorn University, GPAX 3.75",
        "Skills",
        "React, TypeScript, HTML/CSS, Git, Docker, PostgreSQL",
    ])

    resp = client.post(
        "/api/scan",
        files={"file": ("somchai.pdf", strong_pdf, "application/pdf")},
        data={
            "job_title": "Frontend Developer",
            "required_hard_skills": json.dumps(["React", "TypeScript", "HTML/CSS", "Git", "Next.js"]),
            "required_soft_skills": json.dumps(["Teamwork", "Agile / Scrum"]),
            "must_have_skills": json.dumps(["React", "TypeScript", "HTML/CSS", "Git"]),
            "nice_to_have_skills": json.dumps(["Next.js"]),
            "min_experience_years": "2",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    decision = body["hrDecision"]
    profile = body["candidateProfile"]

    assert decision is not None
    assert decision["verdict"] == "strong_match"
    assert decision["must_have_matched"] == ["React", "TypeScript", "HTML/CSS", "Git"]
    assert decision["must_have_missing"] == []
    assert decision["nice_to_have_missing"] == ["Next.js"]
    assert "Docker" in decision["bonus_skills"]
    assert len(decision["skill_evidence"]) >= 3
    assert len(decision["interview_questions"]) >= 3
    assert profile["gpax"] == "3.75"
    assert profile["github_url"] == "https://github.com/somchaidev"


def test_batch_scan_ranks_strong_above_weak_and_isolates_invalid_file() -> None:
    strong_pdf = _make_pdf_bytes([
        "ALICE STRONG",
        "alice@example.com | 081-111-2222",
        "Experience",
        "Senior Frontend Engineer (2021 - Present)",
        "- Architected React, TypeScript, Next.js, and Git workflows, boosting speed by 45%.",
        "Education",
        "B.Eng. Computer Engineering, GPA 3.80",
        "Skills",
        "React, TypeScript, Next.js, HTML/CSS, Git",
    ])
    weak_pdf = _make_pdf_bytes([
        "BOB JUNIOR",
        "bob@example.com | 081-333-4444",
        "Experience",
        "Marketing Coordinator (2024 - 2025)",
        "- Managed social media posts and Excel reports.",
        "Education",
        "B.A. Communication Arts",
        "Skills",
        "Excel, PowerPoint",
    ])

    resp = client.post(
        "/api/scan/batch",
        files=[
            ("files", ("bob.pdf", weak_pdf, "application/pdf")),
            ("files", ("alice.pdf", strong_pdf, "application/pdf")),
            ("files", ("broken.pdf", b"not-a-real-pdf", "application/pdf")),
        ],
        data={
            "job_title": "Frontend Developer",
            "required_hard_skills": json.dumps(["React", "TypeScript", "Next.js", "Git"]),
            "must_have_skills": json.dumps(["React", "TypeScript"]),
            "nice_to_have_skills": json.dumps(["Next.js", "Git"]),
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_files"] == 3
    assert body["succeeded"] == 2
    assert body["failed"] == 1
    assert body["strong_match_count"] == 1

    ranked = body["items"]
    assert ranked[0]["rank"] == 1
    assert ranked[0]["candidate_name"] == "ALICE STRONG"
    assert ranked[0]["verdict"] == "strong_match"
    assert ranked[1]["rank"] == 2
    assert ranked[1]["candidate_name"] == "BOB JUNIOR"
    assert ranked[1]["score"] < ranked[0]["score"]
    assert ranked[2]["rank"] is None
    assert ranked[2]["error"] is not None


def test_history_shortlist_status_filter_and_patch_notes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "hr_pipeline.db"
    test_settings = Settings(history_db_path=str(db_file))
    monkeypatch.setattr("app.services.history_store.get_settings", lambda: test_settings)
    c = TestClient(app)

    sample_report = {
        "score": 84,
        "atsPassed": True,
        "metrics": [{"label": "โครงสร้าง ATS", "value": 90}],
        "info": [
            {"label": "ชื่อผู้สมัคร", "value": "ALICE STRONG"},
            {"label": "อีเมล", "value": "alice@example.com"},
        ],
        "matched": ["React", "TypeScript"],
        "missing": [],
        "tips": [],
    }

    created = c.post(
        "/api/scans",
        json={
            "job_title": "Frontend Developer",
            "filename": "alice.pdf",
            "status": "shortlisted",
            "notes": "รอโทรนัดคุย",
            "report": sample_report,
        },
    )
    assert created.status_code == 201
    rec = created.json()
    assert rec["status"] == "shortlisted"
    assert rec["notes"] == "รอโทรนัดคุย"

    filtered = c.get("/api/scans", params={"status": "shortlisted"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    patched = c.patch(
        f"/api/scans/{rec['id']}",
        json={"status": "interview", "notes": "นัดสัมภาษณ์วันศุกร์ 10:00"},
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "interview"
    assert patched.json()["notes"] == "นัดสัมภาษณ์วันศุกร์ 10:00"

    detail = c.get(f"/api/scans/{rec['id']}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "interview"
    assert detail.json()["notes"] == "นัดสัมภาษณ์วันศุกร์ 10:00"


def test_batch_scan_supports_per_candidate_criteria() -> None:
    fe_pdf = _make_pdf_bytes(
        [
            "ALICE FRONTEND",
            "alice@example.com | +66 89-111-2222",
            "EXPERIENCE",
            "Frontend Engineer (2021 - Present)",
            "- Built web apps using React, TypeScript, Next.js and CSS.",
        ]
    )
    be_pdf = _make_pdf_bytes(
        [
            "BOB BACKEND",
            "bob@example.com | +66 81-333-4444",
            "EXPERIENCE",
            "Backend Engineer (2020 - Present)",
            "- Built microservices using Python, FastAPI, PostgreSQL and Docker.",
        ]
    )

    per_file = [
        {
            "job_title": "Frontend Developer",
            "required_hard_skills": ["React", "TypeScript", "Next.js"],
            "must_have_skills": ["React", "TypeScript"],
            "min_experience_years": 2,
        },
        {
            "job_title": "Backend Developer",
            "required_hard_skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "must_have_skills": ["Python", "FastAPI"],
            "min_experience_years": 2,
        },
    ]

    resp = client.post(
        "/api/scan/batch",
        files=[
            ("files", ("alice.pdf", fe_pdf, "application/pdf")),
            ("files", ("bob.pdf", be_pdf, "application/pdf")),
        ],
        data={"item_criteria_json": json.dumps(per_file)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["succeeded"] == 2
    assert "หลายตำแหน่ง" in body["job_title"]
    by_file = {it["filename"]: it for it in body["items"]}
    assert by_file["alice.pdf"]["job_title"] == "Frontend Developer"
    assert by_file["alice.pdf"]["must_have_matched"] == 2
    assert by_file["bob.pdf"]["job_title"] == "Backend Developer"
    assert by_file["bob.pdf"]["must_have_matched"] == 2


def test_reevaluate_endpoint_updates_scores_and_skills_on_position_switch() -> None:
    pdf_bytes = _make_pdf_bytes(
        [
            "THANAPHAT CHICHU (Cell)",
            "celleb1991@gmail.com | +66 61-349-2857",
            "EXPERIENCE",
            "Software Developer (2024 - Present)",
            "- Built interfaces with React, TypeScript, Next.js and Tailwind CSS.",
        ]
    )
    first = client.post(
        "/api/scan",
        files={"file": ("cv.pdf", pdf_bytes, "application/pdf")},
        data={
            "job_title": "Backend Developer",
            "required_hard_skills": json.dumps(["Python", "FastAPI", "PostgreSQL"]),
            "must_have_skills": json.dumps(["Python", "FastAPI"]),
        },
    )
    assert first.status_code == 200
    first_report = first.json()
    assert first_report["hrDecision"]["must_have_matched"] == []

    switched = client.post(
        "/api/scan/reevaluate",
        json={
            "report": first_report,
            "job_title": "Frontend Developer",
            "required_hard_skills": ["React", "TypeScript", "Next.js", "Tailwind CSS"],
            "must_have_skills": ["React", "TypeScript"],
        },
    )
    assert switched.status_code == 200
    second_report = switched.json()
    assert second_report["score"] > first_report["score"]
    assert set(second_report["hrDecision"]["must_have_matched"]) == {"React", "TypeScript"}
    assert second_report["hrDecision"]["must_have_missing"] == []


def test_pdf_hyperlink_uri_and_cefr_language_extraction() -> None:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "THANAPHAT CHICHU (Cell)", fontsize=16)
    page.insert_text((50, 85), "celleb1991@gmail.com | +66 61 349 2857", fontsize=10)
    link_rect = fitz.Rect(50, 95, 130, 115)
    page.insert_text((50, 108), "Cell1991", fontsize=10)
    page.insert_link({"kind": fitz.LINK_URI, "from": link_rect, "uri": "https://github.com/Cell1991"})
    page.insert_text((50, 135), "SOFT SKILL", fontsize=11)
    page.insert_text((50, 155), "English : CEFR B1", fontsize=10)
    pdf_bytes = doc.tobytes()
    doc.close()

    resp = client.post(
        "/api/scan",
        files={"file": ("cell.pdf", pdf_bytes, "application/pdf")},
        data={"job_title": "Frontend Developer"},
    )
    assert resp.status_code == 200
    profile = resp.json()["candidateProfile"]
    assert profile["github_url"] == "https://github.com/Cell1991"
    assert any("CEFR B1" in lang for lang in profile["languages"])


@pytest.mark.parametrize(
    ("education_text", "expected"),
    [
        (
            "มหาวิทยาลัยเกษตรศาสตร์\nวิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์ เกรดเฉลี่ย 3.25\n2558 - 2562",
            ("มหาวิทยาลัยเกษตรศาสตร์", "วิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์"),
        ),
        (
            "คณะวิศวกรรมศาสตร์ มหาวิทยาลัยเกษตรศาสตร์\nวศ.บ. วิศวกรรมคอมพิวเตอร์ เกรดเฉลี่ย 3.25",
            ("มหาวิทยาลัยเกษตรศาสตร์", "คณะวิศวกรรมศาสตร์"),
        ),
        (
            "B.Eng. in Computer Engineering, Chulalongkorn University, 2014 - 2018, GPA 3.45",
            ("Chulalongkorn University", "B.Eng. in Computer Engineering"),
        ),
        (
            "Faculty of Engineering Chulalongkorn University\nB.Eng. Computer Engineering GPAX 3.50/4.00",
            ("Chulalongkorn University", "Faculty of Engineering"),
        ),
        (
            "Bachelor of Science, Faculty of Science, Mahidol University (2016-2020)",
            ("Mahidol University", "Faculty of Science"),
        ),
        (
            "University of the Thai Chamber of Commerce | BBA Marketing | 2019",
            ("University of the Thai Chamber of Commerce", "BBA Marketing"),
        ),
        # University name cut out of a line that also holds the faculty/major
        ("Chulalongkorn University Faculty of Engineering", ("Chulalongkorn University", "Faculty of Engineering")),
        ("Bachelor of Engineering Chulalongkorn University", ("Chulalongkorn University", "Bachelor of Engineering")),
        (
            "King Mongkut's University of Technology Thonburi Faculty of Science",
            ("King Mongkut's University of Technology Thonburi", "Faculty of Science"),
        ),
        ("Computer Engineering, Kasetsart University", ("Kasetsart University", "Computer Engineering")),
        (
            "มหาวิทยาลัยเกษตรศาสตร์ คณะวิศวกรรมศาสตร์ สาขาวิศวกรรมคอมพิวเตอร์",
            ("มหาวิทยาลัยเกษตรศาสตร์", "คณะวิศวกรรมศาสตร์"),
        ),
        ("วิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยมหิดล", ("มหาวิทยาลัยมหิดล", "วิศวกรรมคอมพิวเตอร์")),
        ("Asian Institute of Technology, Master of Engineering", ("Asian Institute of Technology", "Master of Engineering")),
        # Places and abbreviations next to the name are not a faculty
        ("Kasetsart University, Bangkok", ("Kasetsart University", None)),
        (
            "Mahidol University International College (MUIC) Business Administration",
            ("Mahidol University International College", "Business Administration"),
        ),
        (
            "มหาวิทยาลัยเกษตรศาสตร์ กรุงเทพฯ\nวิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์",
            ("มหาวิทยาลัยเกษตรศาสตร์", "วิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์"),
        ),
        (
            "B.Sc. Computer Science, Naresuan\nUniversity\nThanaphat Test",
            ("Naresuan University", "B.Sc. Computer Science"),
        ),
    ],
)
def test_profile_splits_university_and_faculty(education_text: str, expected: tuple[str, str | None]) -> None:
    text = "Somchai Jaidee\nEducation\n" + education_text
    sections, _, _ = segment_sections(text)
    profile = extract_candidate_profile(
        raw_text=text, sections=sections, contact=extract_contact_info(text)
    )
    assert (profile.university, profile.faculty) == expected


def test_reevaluate_fills_university_and_faculty_on_reports_saved_before_split() -> None:
    pdf = _make_pdf_bytes(
        ["John Smith", "john@example.com", "Education", "Bachelor of Computer Science, GPA: 3.10", "Naresuan University"]
    )
    report = client.post("/api/scan", files={"file": ("cv.pdf", pdf, "application/pdf")}).json()
    # Simulate a report stored before the split existed
    del report["candidateProfile"]["university"]
    del report["candidateProfile"]["faculty"]

    out = client.post("/api/scan/reevaluate", json={"report": report, "job_title": "Developer"}).json()
    assert out["candidateProfile"]["university"] == "Naresuan University"
    assert out["candidateProfile"]["faculty"] == "Bachelor of Computer Science"
    assert out["candidateProfile"]["gpax"] == "3.10"


def test_extracts_multiple_education_degrees_bachelor_master_phd() -> None:
    text = "\n".join([
        "Dr. Somchai Jaidee",
        "Education",
        "Ph.D. in Computer Engineering, Chulalongkorn University (2020 - 2024) GPA 3.92",
        "M.Eng. Computer Engineering, King Mongkut's University of Technology Thonburi (2018 - 2020) GPA 3.85",
        "วิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยเกษตรศาสตร์ (2557 - 2561) เกรดเฉลี่ย 3.55",
    ])
    sections, _, _ = segment_sections(text)
    profile = extract_candidate_profile(
        raw_text=text, sections=sections, contact=extract_contact_info(text)
    )
    assert profile.education_level == "ปริญญาเอก"
    assert len(profile.education_entries) == 3
    assert [e.level for e in profile.education_entries] == [
        "ปริญญาเอก",
        "ปริญญาโท",
        "ปริญญาตรี",
    ]
    assert profile.education_entries[0].university == "Chulalongkorn University"
    assert profile.education_entries[0].gpax == "3.92"
    assert profile.education_entries[2].university == "มหาวิทยาลัยเกษตรศาสตร์"
    assert profile.education_entries[2].gpax == "3.55"


def test_gpax_accepts_decimal_comma_and_rejects_values_above_four() -> None:
    from app.services.scoring.hr_analyzer import _GPAX_RE, _valid_gpax

    def read(text: str) -> str | None:
        m = _GPAX_RE.search(text)
        return _valid_gpax(m.group(1)) if m else None

    assert read("GPA: 3,10") == "3.10"
    assert read("GPAX 3.75 / 4.00") == "3.75"
    assert read("GPA 4.50") is None


def test_gpax_label_found_when_ocr_drops_its_tone_mark() -> None:
    from app.services.scoring.hr_analyzer import _GPAX_RE

    assert _GPAX_RE.search("เกรดเฉลีย: 3.65").group(1) == "3.65"


def test_thai_university_name_wrapped_in_a_narrow_column_is_rejoined() -> None:
    from app.services.scoring.hr_analyzer import _extract_university_and_faculty

    text = "การศึกษา\nสถาบันเทคโนโลยีพระจอมเกล้าเจ้าคุณทหาร\nลาดกระบัง\nวิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรม\nเกรดเฉลี่ย: 2.95"
    uni, _ = _extract_university_and_faculty(text, {})
    assert uni == "สถาบันเทคโนโลยีพระจอมเกล้าเจ้าคุณทหารลาดกระบัง"

    # A short heading after the university is not glued on
    uni, _ = _extract_university_and_faculty("มหาวิทยาลัยมหิดล\nทักษะ\nPython", {})
    assert uni == "มหาวิทยาลัยมหิดล"
