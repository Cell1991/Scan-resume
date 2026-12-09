from app.services.section_parser import (
    detect_language,
    estimate_word_count,
    extract_bullets,
    extract_contact_info,
    normalize_text,
    segment_sections,
)


def test_contact_extraction_and_date_range_rejection() -> None:
    text = """
    Somchai Dev
    somchai.dev@example.com | +66 81-234-5678
    https://linkedin.com/in/somchai-dev | https://github.com/somchaidev
    https://somchai.dev
    Work Experience 2020-2024
    """
    contact = extract_contact_info(text)
    assert contact.email == "somchai.dev@example.com"
    assert contact.phone == "+66 81-234-5678"
    assert contact.linkedin_url == "https://linkedin.com/in/somchai-dev"
    assert contact.github_url == "https://github.com/somchaidev"
    assert contact.portfolio_urls == ["https://somchai.dev"]


def test_phone_ignores_year_range_when_no_phone_present() -> None:
    contact = extract_contact_info("Software Engineer 2020-2024 Bangkok")
    assert contact.phone is None


def test_candidate_name_skips_contact_information_heading() -> None:
    text = """
    CONTACT INFORMATION
    celleb1991@gmail.com
    +66 61 349 2857
    Kittipong Dev
    """
    contact = extract_contact_info(text)
    assert contact.candidate_name == "Kittipong Dev"


def test_layer2_rejects_job_title_and_matches_email_token() -> None:
    text = """
    CONTACT INFORMATION
    somchai.jaidee@gmail.com
    Frontend Developer
    Somchai Jaidee
    """
    contact = extract_contact_info(text, name_hint="Frontend Developer")
    assert contact.candidate_name == "Somchai Jaidee"


def test_bilingual_thai_and_english_section_segmentation() -> None:
    raw = normalize_text(
        """
        สมชาย พัฒนาซอฟต์แวร์
        somchai@example.com | 089-111-2222

        สรุปประวัติ
        วิศวกรซอฟต์แวร์ฝั่งหลังบ้านประสบการณ์ 4 ปี

        ประสบการณ์ทำงาน
        - พัฒนาระบบ Backend API ด้วย Python FastAPI ลดเวลาตอบสนองลง 40%
        - ออกแบบฐานข้อมูล PostgreSQL รองรับผู้ใช้งาน 50,000 คนต่อวัน

        การศึกษา
        ปริญญาตรี วิศวกรรมคอมพิวเตอร์

        ทักษะ
        Python, FastAPI, Docker, PostgreSQL
        """
    )
    sections, headings, missing = segment_sections(raw)
    assert missing == []
    assert {"header", "summary", "experience", "education", "skills"}.issubset(sections.keys())
    assert "ประสบการณ์ทำงาน" in headings

    bullets = extract_bullets(sections, raw)
    assert len(bullets) == 2
    assert "Python FastAPI" in bullets[0]

    assert detect_language(raw) in ("th", "mixed")
    assert estimate_word_count(raw) > 40
