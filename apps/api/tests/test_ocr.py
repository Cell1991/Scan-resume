import io
from pathlib import Path

import fitz
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
import pytest

from app.main import app
from app.services.reading import ocr
from app.services.reading.pdf_parser import parse_resume_bytes

client = TestClient(app)

THAI_FONT_CANDIDATES = (
    "C:/Windows/Fonts/tahoma.ttf",
    "/usr/share/fonts/truetype/tlwg/Garuda.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
)
THAI_FONT = next((p for p in THAI_FONT_CANDIDATES if Path(p).exists()), None)

needs_ocr = pytest.mark.skipif(
    THAI_FONT is None or not ocr.is_ocr_available(),
    reason="needs a Thai font and tessdata (python scripts/download_tessdata.py)",
)

RESUME_LINES = [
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


def _resume_png() -> bytes:
    img = Image.new("L", (2480, 1600), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(THAI_FONT, 52)
    for i, line in enumerate(RESUME_LINES):
        draw.text((150, 120 + i * 140), line, font=font, fill=0)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _pdf_with_image_page(text_first_page: bool) -> bytes:
    doc = fitz.open()
    if text_first_page:
        page = doc.new_page()
        page.insert_text(
            (72, 72),
            "Jane Doe\njane@example.com +66 81 234 5678\nExperience\n" + "Built data pipelines. " * 20,
        )
    page = doc.new_page(width=595, height=384)
    page.insert_image(page.rect, stream=_resume_png())
    return doc.tobytes()


def test_clean_ocr_text_joins_split_sara_am():
    assert ocr.clean_ocr_text("ทํ\nางาน ประมวลผลทํา") == "ทำงาน ประมวลผลทำ"


@needs_ocr
def test_image_resume_is_read_with_ocr():
    parsed = parse_resume_bytes(_resume_png(), "resume.png")

    assert parsed.metadata.text_source == "ocr"
    assert parsed.metadata.file_type == "image"
    assert parsed.ats_check.ocr_applied is True
    assert parsed.contact.email == "somchai@example.com"
    assert "081" in (parsed.contact.phone or "")
    assert "FastAPI" in parsed.raw_text
    assert "ประสบการณ์ทำงาน" in parsed.raw_text
    # OCR succeeded: layout is scored fairly without the -80 cliff penalty, with an advisory note.
    scanned = [i for i in parsed.ats_check.issues if i.code == "SCANNED_PDF"]
    assert scanned and scanned[0].severity == "info"
    assert "OCR" in scanned[0].message
    assert parsed.ats_check.ats_readability_score >= 70
    assert not any(i.code == "IMAGES_DETECTED" for i in parsed.ats_check.issues)


@needs_ocr
def test_scanned_pdf_is_read_with_ocr():
    parsed = parse_resume_bytes(_pdf_with_image_page(text_first_page=False), "scan.pdf")

    assert parsed.ats_check.is_scanned_pdf is True
    assert parsed.metadata.text_source == "ocr"
    assert parsed.contact.email == "somchai@example.com"


@needs_ocr
def test_mixed_pdf_only_ocrs_image_pages():
    parsed = parse_resume_bytes(_pdf_with_image_page(text_first_page=True), "mixed.pdf")

    assert parsed.ats_check.is_scanned_pdf is False
    assert parsed.metadata.text_source == "mixed"
    assert parsed.metadata.ocr_page_count == 1
    assert "jane@example.com" in parsed.raw_text  # native text kept
    assert "somchai@example.com" in parsed.raw_text  # OCR text added
    image_pages = [i for i in parsed.ats_check.issues if i.code == "IMAGE_ONLY_PAGES"]
    assert image_pages and "2" in image_pages[0].message


@needs_ocr
def test_scan_endpoint_reports_ocr_source():
    resp = client.post(
        "/api/scan",
        files={"file": ("resume.png", _resume_png(), "image/png")},
        data={"job_description": "Python, FastAPI, Docker"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ocrEngine"] is not None
    assert body["ocrConfidence"] is None or body["ocrConfidence"] >= 0.85
    info = {row["label"]: row["value"] for row in body["info"]}
    assert info["อีเมล"] == "somchai@example.com"
    assert body["score"] >= 70


def test_falls_back_cleanly_when_ocr_unavailable(monkeypatch):
    def unavailable(page):
        raise ocr.OcrUnavailableError("no tessdata")

    monkeypatch.setattr("app.services.reading.pdf_parser.ocr_page", unavailable)
    img = Image.new("RGB", (400, 300), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    parsed = parse_resume_bytes(buf.getvalue(), "resume.png")

    assert parsed.metadata.text_source == "none"
    assert parsed.ats_check.ocr_applied is False
    scanned = [i for i in parsed.ats_check.issues if i.code == "SCANNED_PDF"]
    assert scanned and "OCR ยังไม่พร้อม" in scanned[0].message


@pytest.mark.parametrize(
    "text",
    [
        "๒สทนด๐ทยชด66@ ทน.ลอ๐.ไท",  # email read as Thai
        "Designed with plans to extend into ลmobile application",  # Thai glued to English
        "Languages :, โทล1 (Native), English(Intermediate)",
        "AI-BASED WEB APPLICATION FOR DETECTING SCAM AND รเหเรหเพดMESSAGES",
    ],
)
def test_detects_english_misread_as_thai(text):
    assert ocr._looks_like_misread_english(text)


@pytest.mark.parametrize(
    "text",
    [
        "พัฒนา REST API ด้วย Python และ FastAPI",
        "ประสบการณ์ทำงาน",
        "มหาวิทยาลัยนเรศวร ปี 2566",
    ],
)
def test_keeps_genuine_thai_lines(text):
    assert not ocr._looks_like_misread_english(text)


def test_fix_bullets_joins_bullet_glyph_lines():
    def line(text, width=200):
        return {"bbox": (0, 0, width, 10), "text": text, "size": 10}

    block = {
        "bbox": (0, 0, 200, 60),
        "lines": [line("๑", width=5), line("Developed the frontend"), line("๑ Built APIs"), line("e Added LINE alerts")],
    }
    ocr._fix_bullets(block, bulleted=True)
    assert [l["text"] for l in block["lines"]] == [
        "• Developed the frontend",
        "• Built APIs",
        "• Added LINE alerts",
    ]


def test_mask_photos_blanks_photo_but_keeps_text():
    import numpy as np

    rng = np.random.default_rng(0)
    img = Image.new("RGB", (800, 400), "white")
    img.paste(Image.fromarray(rng.integers(0, 255, (200, 160, 3), dtype=np.uint8)), (40, 40))
    ImageDraw.Draw(img).text((300, 100), "Jane Doe", fill="black")

    out = np.asarray(ocr._mask_photos(img))
    assert (out[40:240, 40:200] == 255).all()  # photo gone
    assert (out[95:120, 300:360] < 128).any()  # text kept


# --- large display text (names) -------------------------------------------------

WIN_FONTS = Path("C:/Windows/Fonts")
needs_win_fonts = pytest.mark.skipif(
    not (WIN_FONTS / "arialbd.ttf").exists() or not ocr.is_ocr_available(),
    reason="needs Windows fonts and tessdata",
)


def _name_header_png(name: str, font_file: str, size: int) -> bytes:
    img = Image.new("RGB", (1414, 2000), "white")
    draw = ImageDraw.Draw(img)
    body = ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 26)
    draw.text((100, 90), name, font=ImageFont.truetype(str(WIN_FONTS / font_file), size), fill="black")
    draw.text((100, 90 + size + 30), "087-819-4290 | someone@gmail.com", font=body, fill="black")
    for i, line in enumerate(["EXPERIENCE", "• Built dashboards with Vue.js", "EDUCATION", "SKILLS", "Vue.js, Docker"]):
        draw.text((100, 420 + i * 60), line, font=body, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


@needs_win_fonts
@pytest.mark.parametrize(
    ("name", "font_file", "size"),
    [
        ("KITTIPONG WONGSA", "arialbd.ttf", 72),  # was read as "KITTIPONG พอพรรค"
        ("Kanokwan BOONMA", "verdanab.ttf", 110),  # was "(ล nokwan BOONMA"
        ("ARISA SRISUK", "impact.ttf", 110),  # heavy strokes: was not read at all
    ],
)
def test_large_english_names_are_read(name, font_file, size):
    parsed = parse_resume_bytes(_name_header_png(name, font_file, size), "resume.jpg")
    assert parsed.contact.candidate_name == name


@needs_win_fonts
def test_large_thai_name_split_into_pieces_is_rejoined():
    parsed = parse_resume_bytes(_name_header_png("พิมพ์ชนก รัตนกุล", "tahoma.ttf", 72), "resume.jpg")
    assert (parsed.contact.candidate_name or "").replace(" ", "") == "พิมพ์ชนกรัตนกุล"


def test_merge_same_row_lines_orders_left_to_right():
    block = {
        "bbox": (0, 0, 300, 40),
        "lines": [
            {"bbox": (40, 0, 120, 30), "text": "ากรวงศ์สา", "size": 20},
            {"bbox": (10, 2, 38, 30), "text": "ธน", "size": 20},
            {"bbox": (10, 40, 200, 50), "text": "next row", "size": 8},
        ],
    }
    ocr._merge_same_row_lines(block)
    assert [l["text"] for l in block["lines"]] == ["ธนากรวงศ์สา", "next row"]


def test_clean_latin_phrase_and_thai_marks_scoring():
    assert ocr._is_clean_latin_phrase("KITTIPONG WONGSA")
    assert ocr._is_clean_latin_phrase("Kanokwan Boonma")
    assert not ocr._is_clean_latin_phrase("UszUnis aowm")
    assert not ocr._is_clean_latin_phrase("asa")
    # Thai vowel/tone marks are letters, not junk symbols: no penalty for them
    assert ocr._text_score("อริสาศรีสุข") == len("อรสศรสข")


def test_email_token_allows_ocr_space_after_at():
    assert ocr._EMAIL_TOKEN_RE.search("9243| ๒สทนด๐ทยชด66@ ทน.ลอ๐.ไท |").group() == "๒สทนด๐ทยชด66@ ทน.ลอ๐.ไท"


@needs_win_fonts
def test_large_name_on_header_only_image():
    """Only two lines on the page: the large-line pass must still run."""
    img = Image.new("RGB", (1414, 2000), "white")
    draw = ImageDraw.Draw(img)
    draw.text((100, 90), "KITTIPONG WONGSA", font=ImageFont.truetype(str(WIN_FONTS / "arialbd.ttf"), 72), fill="black")
    draw.text((100, 200), "087-819-4290 | someone@gmail.com", font=ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 26), fill="black")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    assert parse_resume_bytes(buf.getvalue(), "r.jpg").contact.candidate_name == "KITTIPONG WONGSA"


# --- PP-OCRv5 neural engine: dark sidebars, pills, bullets, skew, rotation, broken PDFs ---


@needs_win_fonts
def test_canva_dark_sidebar_with_pills_photo_and_bullets():
    """Dark navy sidebar with white text, skill pills, profile photo, and Thai+EN bullets."""
    import numpy as np

    W, H = 1654, 2339
    img = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, 540, H], fill=(24, 39, 64))
    rng = np.random.default_rng(42)
    img.paste(Image.fromarray(rng.integers(30, 220, (240, 240, 3), dtype=np.uint8)), (150, 80))

    f_sh = ImageFont.truetype(str(WIN_FONTS / "tahomabd.ttf"), 28)
    f_s = ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 23)
    f_name = ImageFont.truetype(str(WIN_FONTS / "arialbd.ttf"), 62)
    f_sub = ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 28)
    f_sec = ImageFont.truetype(str(WIN_FONTS / "tahomabd.ttf"), 30)
    f_b = ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 24)

    for txt, font, y in [
        ("CONTACT", f_sh, 380),
        ("panupongp66@nu.ac.th", f_s, 430),
        ("087-819-4290", f_s, 470),
        ("github.com/panupong-dev", f_s, 510),
        ("พิษณุโลก, ประเทศไทย", f_s, 550),
        ("SKILLS", f_sh, 640),
        ("Python", f_s, 695),
        ("TypeScript", f_s, 745),
        ("React / Next.js", f_s, 795),
        ("PostgreSQL", f_s, 845),
        ("การศึกษา", f_sh, 940),
        ("มหาวิทยาลัยนเรศวร", f_s, 990),
    ]:
        if y in (695, 745, 795, 845):
            bb = draw.textbbox((50, y), txt, font=font)
            draw.rounded_rectangle([bb[0] - 12, bb[1] - 6, bb[2] + 12, bb[3] + 8], radius=10, fill=(45, 74, 118))
        draw.text((50, y), txt, font=font, fill=(245, 248, 255))

    draw.text((600, 90), "PANUPONG PHAIWAN", font=f_name, fill=(15, 23, 42))
    draw.text((600, 175), "Full-Stack Developer | นักพัฒนาซอฟต์แวร์", font=f_sub, fill=(100, 116, 139))
    for txt, font, y in [
        ("SUMMARY", f_sec, 260),
        ("เชี่ยวชาญการออกแบบ REST API และปรับปรุงประสิทธิภาพฐานข้อมูล PostgreSQL", f_b, 310),
        ("EXPERIENCE & PROJECTS", f_sec, 400),
        ("• พัฒนาระบบตรวจจับข้อความหลอกลวงด้วย Python, FastAPI และ PyTorch", f_b, 455),
        ("• ลดเวลาประมวลผลลง 42% และรองรับผู้ใช้งานพร้อมกันมากกว่า 10,000 คน", f_b, 495),
        ("• ออกแบบหน้าเว็บด้วย Next.js, TypeScript และ Tailwind CSS", f_b, 535),
        ("• ทำงานร่วมกับทีม Agile / Scrum และเขียนชุดทดสอบอัตโนมัติด้วย Pytest", f_b, 575),
    ]:
        draw.text((600, y), txt, font=font, fill=(30, 41, 59))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)

    parsed = parse_resume_bytes(buf.getvalue(), "canva_dark.jpg")
    assert parsed.metadata.ocr_engine == "ppocr_v5"
    assert (parsed.metadata.ocr_confidence or 0.0) >= 0.92
    assert parsed.ats_check.has_multi_column is True
    assert parsed.ats_check.has_images is True
    assert parsed.ats_check.ats_readability_score >= 70
    assert parsed.contact.candidate_name == "PANUPONG PHAIWAN"
    assert parsed.contact.email == "panupongp66@nu.ac.th"
    assert parsed.contact.phone == "087-819-4290"
    assert parsed.missing_standard_sections == []
    assert len(parsed.bullets) >= 4
    for expected in ("พิษณุโลก", "REST API", "PostgreSQL", "Tailwind CSS", "Scrum", "FastAPI"):
        assert expected in parsed.raw_text


@needs_win_fonts
def test_tilted_shadowed_and_rotated_phone_photo_resume():
    """90-degree sideways + 2.5-degree skewed + shadowed phone photo is auto-oriented and read."""
    import numpy as np

    W, H = 1400, 1980
    img = Image.new("RGB", (W, H), (252, 250, 245))
    draw = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(str(WIN_FONTS / "tahomabd.ttf"), 54)
    f_h = ImageFont.truetype(str(WIN_FONTS / "tahomabd.ttf"), 28)
    f_b = ImageFont.truetype(str(WIN_FONTS / "tahoma.ttf"), 22)

    for txt, font, y in [
        ("กนกวรรณ บุญมา (น้ำฝน)", f_title, 90),
        ("kanokwan.boonma@gmail.com | 089-456-7890", f_b, 175),
        ("ประวัติการทำงาน", f_h, 245),
        ("• ออกแบบ Data Pipeline ด้วย Python, SQL และ Docker", f_b, 295),
        ("การศึกษา", f_h, 370),
        ("จุฬาลงกรณ์มหาวิทยาลัย", f_b, 415),
        ("ทักษะความสามารถ", f_h, 485),
        ("Programming: Python, SQL, C++, C#, TypeScript", f_b, 530),
    ]:
        draw.text((100, y), txt, font=font, fill=(25, 25, 30))

    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    shadow = 1.0 - 0.22 * (xx / W) - 0.14 * (yy / H)
    arr = np.clip(arr * shadow[..., None], 0, 255).astype(np.uint8)
    # Tilt 2.5 degrees AND rotate 90 degrees sideways (like a sideways phone photo)
    photo = Image.fromarray(arr).rotate(2.5, resample=Image.Resampling.BICUBIC, fillcolor=(210, 205, 198))
    photo = photo.rotate(-90, expand=True)

    buf = io.BytesIO()
    photo.save(buf, format="JPEG", quality=84)

    parsed = parse_resume_bytes(buf.getvalue(), "phone_photo.jpg")
    assert parsed.metadata.ocr_engine == "ppocr_v5"
    assert parsed.contact.email == "kanokwan.boonma@gmail.com"
    assert parsed.contact.phone == "089-456-7890"
    assert "กนกวรรณ" in parsed.raw_text
    assert "C++" in parsed.raw_text
    assert "C#" in parsed.raw_text
    assert "จุฬาลงกรณ์มหาวิทยาลัย" in parsed.raw_text


@needs_ocr
def test_scan_endpoint_returns_extracted_text_and_ocr_metadata():
    resp = client.post(
        "/api/scan",
        files={"file": ("resume.png", _resume_png(), "image/png")},
        data={"job_description": "Python, FastAPI, Docker"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["extractedText"] and "FastAPI" in body["extractedText"]
    assert body["ocrEngine"] is not None
    assert body["ocrConfidence"] is None or body["ocrConfidence"] >= 0.85


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("interest in web development and Al", "interest in web development and AI"),
        ("Developed Al-Smishing, a web app that uses Al to detect scams", "Developed AI-Smishing, a web app that uses AI to detect scams"),
        ("Al/ML Engineer", "AI/ML Engineer"),
        ("Al Engineer intern", "AI Engineer intern"),
        ("Al Pacino", "Al Pacino"),  # a first name stays
        ("Albert, Alpine, et al.", "Albert, Alpine, et al."),
    ],
)
def test_ocr_line_fixes_ai_read_as_al(raw, expected):
    from app.services.reading.ocr_ppocr import normalize_ocr_line

    assert normalize_ocr_line(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("integrated them with RESTful APls for data fetching", "integrated them with RESTful APIs for data fetching"),
        ("Built Ul components and a CLl tool", "Built UI components and a CLI tool"),
        ("Tracked KPls in Power Bl", "Tracked KPIs in Power BI"),
        ("Hello world, Apple pie, APlication", "Hello world, Apple pie, APlication"),  # not acronyms
    ],
)
def test_ocr_line_fixes_acronyms_with_i_read_as_l(raw, expected):
    from app.services.reading.ocr_ppocr import normalize_ocr_line

    assert normalize_ocr_line(raw) == expected


def test_small_upload_is_enlarged_before_ocr_and_large_one_is_not():
    small = Image.new("RGB", (620, 877), "white")
    big = ocr.upscale_low_resolution(small)
    assert max(big.size) == 2400 and big.size[0] / big.size[1] == pytest.approx(620 / 877, rel=0.01)

    tiny = Image.new("RGB", (300, 400), "white")
    assert ocr.upscale_low_resolution(tiny).size == (900, 1200)  # capped at 3x

    normal = Image.new("RGB", (1414, 2000), "white")
    assert ocr.upscale_low_resolution(normal) is normal


def _small_resume_png() -> bytes:
    full = Image.open(io.BytesIO(_resume_png()))
    small = full.resize((full.width // 2, full.height // 2), Image.Resampling.LANCZOS)  # 1240 px long side
    buf = io.BytesIO()
    small.save(buf, format="PNG")
    return buf.getvalue()


@needs_ocr
def test_low_resolution_image_is_flagged_but_still_read():
    parsed = parse_resume_bytes(_small_resume_png(), "small.png")

    low = [i for i in parsed.ats_check.issues if i.code == "LOW_RESOLUTION_IMAGE"]
    assert low and low[0].severity == "warning"
    assert parsed.contact.email == "somchai@example.com"

    normal = parse_resume_bytes(_resume_png(), "resume.png")
    assert not any(i.code == "LOW_RESOLUTION_IMAGE" for i in normal.ats_check.issues)


def test_mixed_thai_line_keeps_thai_words_and_takes_address_from_english_read():
    from app.services.reading.ocr_ppocr import graft_contact_tokens

    # Thai read keeps the label but garbles "rn"; English read gets the address but not the label
    assert graft_contact_tokens("อีเมละthanakorm.dev@example.com", "Swa: thanakorn.dev@example.com") == (
        "อีเมละ thanakorn.dev@example.com"
    )
    assert graft_contact_tokens(
        "chanida.w@example.com · 085-770-2918 · อายุ 27 ปี", "chanida.w@example.com · 085-770-2918 ·27"
    ) == "chanida.w@example.com · 085-770-2918 · อายุ 27 ปี"
    assert graft_contact_tokens("อีเมล a@b.com", "Swa: nothing here") is None


def test_name_hint_found_on_image_page_with_small_point_sizes():
    """An image upload becomes a 300 DPI page (~half of A4 in points), so a 7 pt name is the headline."""
    from app.services.reading.pdf_parser import _extract_pdf_name_hint

    def line(text, size, y):
        return {"bbox": (95, y, 200, y + size), "spans": [{"text": text, "size": size}]}

    page_dict = {"blocks": [{"type": 0, "lines": [
        line("ติดต่อ", 5.0, 30), line("ธีรภัทร สุขสวัสดิ์", 7.3, 12), line("DevOps Engineer", 5.0, 22),
    ]}]}
    assert _extract_pdf_name_hint(None, page_dict, page_height=421.0) == "ธีรภัทร สุขสวัสดิ์"


def test_ocr_page_uses_uat_api_first_and_falls_back_to_local_on_failure(monkeypatch):
    from types import SimpleNamespace
    from app.services.jobs.job_score_client import JobScoreUpstreamError

    doc = fitz.open()
    page = doc.new_page(width=200, height=200)

    fake_cfg = SimpleNamespace(
        ocr_enabled=True,
        ocr_dpi=300,
        ocr_engine="auto",
        job_score_enabled=True,
        job_score_api_key="test-key",
    )
    monkeypatch.setattr(ocr, "get_settings", lambda: fake_cfg)

    # 1. Primary UAT OCR API succeeds
    monkeypatch.setattr(ocr, "ocr_image_uat", lambda *args, **kwargs: "Jane Doe\njane@example.com")
    blocks, page_dict = ocr.ocr_page(page)
    assert page_dict["_ocr_meta"]["engine"] == "uat_ocr_api"
    assert any("Jane Doe" in b[4] for b in blocks)

    # 2. Primary UAT OCR API fails -> falls back to _ocr_page_local
    def failing_uat(*args, **kwargs):
        raise JobScoreUpstreamError("UAT timeout")

    monkeypatch.setattr(ocr, "ocr_image_uat", failing_uat)
    monkeypatch.setattr(
        ocr,
        "_ocr_page_local",
        lambda p: (
            [(10.0, 10.0, 100.0, 30.0, "Local Fallback\n")],
            {"blocks": [], "_ocr_meta": {"engine": "ppocr_v5", "confidence": 0.95}},
        ),
    )
    blocks_fb, page_dict_fb = ocr.ocr_page(page)
    assert page_dict_fb["_ocr_meta"]["engine"] == "ppocr_v5"
    assert any("Local Fallback" in b[4] for b in blocks_fb)

