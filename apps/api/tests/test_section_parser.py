from datetime import date

from app.services.extraction.section_parser import (
    detect_language,
    estimate_word_count,
    extract_age,
    extract_bullets,
    extract_contact_info,
    format_candidate_name,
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


def test_format_candidate_name_normalizes_nicknames_titles_and_order() -> None:
    assert format_candidate_name("THANAPHAT (Cell) CHICHU") == "THANAPHAT CHICHU (Cell)"
    assert format_candidate_name("(Cell) THANAPHAT CHICHU") == "THANAPHAT CHICHU (Cell)"
    assert format_candidate_name('Mr. Somchai "Pop" Jaidee') == "Somchai Jaidee (Pop)"
    assert format_candidate_name("นายธนภัทร (เซลล์) ชิชู") == "ธนภัทร ชิชู (เซลล์)"
    assert (
        format_candidate_name("ชื่อ-นามสกุล: น.ส. พิมพ์ชนก รัตนกุล (ชื่อเล่น: มิ้นท์)")
        == "พิมพ์ชนก รัตนกุล (มิ้นท์)"
    )
    assert format_candidate_name("CHICHU, THANAPHAT") == "THANAPHAT CHICHU"
    assert format_candidate_name("Somchai Jaidee / Pop") == "Somchai Jaidee (Pop)"
    assert format_candidate_name("JANE DOE") == "JANE DOE"
    # Non-nickname metadata in parens must be stripped, not kept as nickname
    assert format_candidate_name("Somchai Jaidee (2024)") == "Somchai Jaidee"


def test_extract_candidate_name_pulls_nickname_from_body_and_skips_handles() -> None:
    text_en = """
    CONTACT INFORMATION
    +66 61 349 2857
    celleb1991@gmail.com
    Cell1991
    celleb
    Personal Info
    Nickname: Cell
    THANAPHAT CHICHU
    Frontend Developer
    Languages: Thai (Native), English (Intermediate)
    """
    contact_en = extract_contact_info(text_en, name_hint="THANAPHAT CHICHU")
    assert contact_en.candidate_name == "THANAPHAT CHICHU (Cell)"

    text_th = """
    ชื่อ-นามสกุล: นางสาว กนกวรรณ บุญมา
    ชื่อเล่น : น้ำฝน
    อีเมล: kanokwan@example.com
    """
    contact_th = extract_contact_info(text_th)
    assert contact_th.candidate_name == "กนกวรรณ บุญมา (น้ำฝน)"

    text_no_nick = """
    PANUPONG PHAIWAN
    panupong@example.com
    Languages: Thai (Native), English (Intermediate)
    """
    contact_plain = extract_contact_info(text_no_nick, name_hint="PANUPONG PHAIWAN")
    assert contact_plain.candidate_name == "PANUPONG PHAIWAN"


def test_extract_age_from_explicit_text_and_dob_ce_be() -> None:
    ref = date(2026, 12, 11)
    assert extract_age("Age: 23 years old", today=ref) == 23
    assert extract_age("ข้อมูลส่วนตัว | อายุ 24 ปี", today=ref) == 24
    assert extract_age("I am a 22-year-old developer", today=ref) == 22
    # Date of birth in English CE
    assert extract_age("Date of Birth: 15 May 2002", today=ref) == 24
    assert extract_age("DOB: 20/12/2002", today=ref) == 23  # birthday not yet reached on Dec 11
    # Date of birth in Thai BE (พ.ศ. 2545 = 2002)
    assert extract_age("วันเดือนปีเกิด: 15 พฤษภาคม 2545", today=ref) == 24
    assert extract_age("วันเกิด: 15/05/2545", today=ref) == 24
    # Must NOT confuse years of experience or graduation dates with age
    assert extract_age("Experience: 5 years of experience\nEducation: 2019 - 2023", today=ref) is None


def test_email_drops_separator_glyph_stuck_to_its_front() -> None:
    from app.services.extraction.section_parser import extract_contact_info

    info = extract_contact_info("SOMCHAI JAIDEE\n(+66) 81 234 5678|_somchai66@uni.ac.th | github.com/somchai")
    assert info.email == "somchai66@uni.ac.th"


def test_phone_with_ocr_letter_for_digit_swaps_is_recovered() -> None:
    from app.services.extraction.section_parser import extract_contact_info

    assert extract_contact_info("Somchai\nTel: O8l-234-5678").phone == "081-234-5678"
    assert extract_contact_info("Somchai\nTel: 08l 234 5678").phone == "081 234 5678"
    # Words and dates around it are not turned into digits
    info = extract_contact_info("Somchai\nOct 2019 - Dec 2023\nTel: 081-234-5678")
    assert info.phone == "081-234-5678"


def test_phone_icon_read_as_thai_digit_is_not_part_of_the_number() -> None:
    from app.services.extraction.section_parser import extract_contact_info

    info = extract_contact_info("ณัฐวุฒิ ใจดี\nx@example.com ๑ 092-887-1450 อายุ 23 ปี")
    assert info.phone == "092-887-1450"


def test_contact_heading_is_never_the_candidate_name() -> None:
    from app.services.extraction.section_parser import extract_candidate_name

    assert extract_candidate_name("ติดต่อ\nโทร: 086-512-3349\nทักษะ\nPython") != "ติดต่อ"
