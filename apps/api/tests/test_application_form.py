from datetime import date

from app.services.extraction.application_form import (
    extract_application_form,
    extract_work_history,
    parse_address,
)
from app.services.extraction.section_parser import (
    extract_contact_info,
    extract_date_of_birth,
    normalize_text,
    segment_sections,
)


def _form(text: str):
    text = normalize_text(text)
    sections, _, _ = segment_sections(text)
    return extract_application_form(text, sections)


THAI_RESUME = """นายสมชาย ใจดี (ป๊อป)
โทร 081-234-5678 | somchai.jaidee@example.com
ข้อมูลส่วนตัว
วันเกิด: 12 มีนาคม 2540
เพศ ชาย  สัญชาติ ไทย  เชื้อชาติ ไทย  ศาสนา พุทธ
สถานภาพ: โสด
สถานภาพทางทหาร: ผ่านการเกณฑ์ทหารแล้ว
ที่อยู่: 99/12 หมู่ 5 ถนนพหลโยธิน แขวงลาดยาว เขตจตุจักร
กรุงเทพมหานคร 10900
Line ID: somchai.pop
ตำแหน่งที่สนใจ: นักพัฒนาซอฟต์แวร์
เงินเดือนที่ต้องการ: 35,000 บาท
เริ่มงานได้: ทันที
ประสบการณ์ทำงาน
บริษัท เอบีซี เทคโนโลยี จำกัด
นักพัฒนาซอฟต์แวร์ | ม.ค. 2564 - ปัจจุบัน
- พัฒนาระบบหลังบ้านด้วย Python
- ดูแลข้อมูลที่อยู่ลูกค้าในระบบ CRM
ประวัติการศึกษา
มหาวิทยาลัยเกษตรศาสตร์
วิศวกรรมศาสตรบัณฑิต สาขาวิศวกรรมคอมพิวเตอร์ เกรดเฉลี่ย 3.25
2558 - 2562
"""


def test_thai_resume_personal_fields():
    form = _form(THAI_RESUME)
    assert form.date_of_birth == "1997-03-12"
    assert form.gender == "ชาย"
    assert form.nationality == "ไทย"
    assert form.religion == "พุทธ"
    assert form.marital_status == "โสด"
    assert form.military_status == "ผ่านการเกณฑ์ทหารแล้ว"
    assert form.line_id == "somchai.pop"
    assert form.desired_position == "นักพัฒนาซอฟต์แวร์"
    assert form.expected_salary == "35,000 บาท"
    assert form.available_start == "ทันที"


def test_thai_address_continues_to_next_line_and_is_split():
    form = _form(THAI_RESUME)
    assert form.address is not None
    assert form.address.full.endswith("กรุงเทพมหานคร 10900")
    assert form.address.subdistrict == "ลาดยาว"
    assert form.address.district == "จตุจักร"
    assert form.address.province == "กรุงเทพมหานคร"
    assert form.address.postal_code == "10900"


def test_thai_work_history():
    form = _form(THAI_RESUME)
    assert len(form.work_history) == 1
    job = form.work_history[0]
    assert job.company == "บริษัท เอบีซี เทคโนโลยี จำกัด"
    assert job.position == "นักพัฒนาซอฟต์แวร์"
    assert job.start == "01/2021"
    assert job.end == "ปัจจุบัน"
    assert len(job.responsibilities) == 2


ENGLISH_RESUME = """Jane Doe
99/1 Sukhumvit Rd, Khlong Toei, Bangkok 10110 | +66 81 234 5678 | jane.doe@example.com
Summary
Backend engineer who loves to address customer pain points.
Gender: Female | Nationality: Thai | Marital Status: Married
Expected Salary: 80,000 THB
Notice Period: 30 days
Experience
Senior Software Engineer | Acme Co., Ltd. | Jan 2021 - Present
- Led migration to AWS
Software Engineer at Globex Corporation
2018 - 2020
- Built REST APIs
Education
B.Eng. in Computer Engineering, Chulalongkorn University, 2014 - 2018, GPA 3.45
"""


def test_english_resume_fields_and_unlabeled_header_address():
    form = _form(ENGLISH_RESUME)
    assert form.gender == "หญิง"
    assert form.nationality == "ไทย"
    assert form.marital_status == "สมรส"
    assert form.religion is None
    assert form.military_status is None
    assert form.expected_salary == "80,000 THB"
    assert form.available_start == "30 days"
    assert form.address is not None
    assert form.address.full == "99/1 Sukhumvit Rd, Khlong Toei, Bangkok 10110"
    assert form.address.province == "Bangkok"
    assert form.address.district == "Khlong Toei"
    assert form.address.postal_code == "10110"


def test_english_work_history_inline_and_next_line_dates():
    form = _form(ENGLISH_RESUME)
    assert [(j.position, j.company, j.start, j.end) for j in form.work_history] == [
        ("Senior Software Engineer", "Acme Co., Ltd.", "01/2021", "ปัจจุบัน"),
        ("Software Engineer", "Globex Corporation", "2018", "2020"),
    ]


def test_prose_mentions_of_labels_are_ignored():
    # "address" in prose (no colon) and "ที่อยู่" inside a job bullet must not become the address
    text = normalize_text(
        "Somchai Jaidee\nSummary\nI address customer needs quickly.\n"
        "Experience\nAnalyst | Foo Co., Ltd. | 2020 - 2022\n- ดูแลข้อมูลที่อยู่ลูกค้า"
    )
    sections, _, _ = segment_sections(text)
    form = extract_application_form(text, sections)
    assert form.address is None
    assert form.gender is None


def test_military_status_written_under_marital_label_is_moved():
    form = _form("Somchai Jaidee\nสถานภาพ: ได้รับการยกเว้น (เรียน ร.ด. ปี 3)\n")
    assert form.marital_status is None
    assert form.military_status == "ได้รับการยกเว้น (เรียน ร.ด.)"


def test_label_value_on_next_line_table_layout():
    form = _form("Somchai Jaidee\nศาสนา\nคริสต์\nสัญชาติ\nไทย\n")
    assert form.religion == "คริสต์"
    assert form.nationality == "ไทย"


def test_parse_thai_province_address_with_abbreviations():
    addr = parse_address("12 ม.3 ต.สุเทพ อ.เมืองเชียงใหม่ จ.เชียงใหม่ 50200")
    assert (addr.subdistrict, addr.district, addr.province, addr.postal_code) == (
        "สุเทพ",
        "เมืองเชียงใหม่",
        "เชียงใหม่",
        "50200",
    )


def test_date_of_birth_formats():
    today = date(2026, 12, 14)
    assert extract_date_of_birth("Date of Birth: 5 May 1998", today) == "1998-05-05"
    assert extract_date_of_birth("วันเกิด 01/02/2541", today) == "1998-02-01"
    assert extract_date_of_birth("เกิดปี พ.ศ. 2540", today) == "1997"
    assert extract_date_of_birth("Born: 2020", today) is None  # implausible age


def test_pdf_nbsp_and_soft_hyphen_text_is_normalized():
    # Thai-font PDF exports emit NBSP for spaces and U+00AD for '-'
    raw = (
        "นายสมชาย\xa0ใจดี\nโทร\xa0081\xad234\xad5678\n"
        "ประสบการณ์ทำงาน\nนักพัฒนา\xa0|\xa0ม.ค.\xa02564\xa0\xad\xa0ปัจจุบัน\n\xad\xa0ดูแลระบบ\n"
        "infor\xadmation"
    )
    text = normalize_text(raw)
    assert "081-234-5678" in text
    assert "ม.ค. 2564 - ปัจจุบัน" in text
    assert "\n- ดูแลระบบ" in text
    assert text.endswith("information")  # in-word soft hyphen is only a hyphenation hint
    assert extract_contact_info(text).phone == "081-234-5678"
    form = _form(raw)
    assert form.work_history[0].start == "01/2021"


def test_empty_sections_return_empty_work_history():
    assert extract_work_history({}) == []


def test_parse_address_street_keeps_only_house_soi_road():
    addr = parse_address(
        "128/45 ซอยลาดพร้าว 71 ถนนนาคนิวาส แขวงลาดพร้าว เขตลาดพร้าว กรุงเทพมหานคร 10230"
    )
    assert addr.street == "128/45 ซอยลาดพร้าว 71 ถนนนาคนิวาส"
    assert addr.subdistrict == "ลาดพร้าว"
    assert addr.district == "ลาดพร้าว"
    assert addr.province == "กรุงเทพมหานคร"
    assert addr.postal_code == "10230"

    assert parse_address("99/1 Sukhumvit Rd, Khlong Toei, Bangkok 10110").street == "99/1 Sukhumvit Rd"
    assert parse_address("แขวงลาดยาว เขตจตุจักร กรุงเทพฯ 10900").street is None
