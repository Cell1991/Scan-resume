"""Text normalization, contact extraction, bilingual (EN/TH) section segmentation,
and bullet point extraction for resume analysis.
"""

from datetime import date
import re
import unicodedata
from typing import Literal

from app.schemas.scan import ContactInfo

ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
UNICODE_SPACE_RE = re.compile(r"[\u00a0\u2000-\u200a\u202f\u205f\u3000]")
# A soft hyphen next to a digit/space/line edge stands for a visible dash; inside a word it's a hint
SOFT_HYPHEN_AS_DASH_RE = re.compile(r"(?:(?<=[\d\s])|^)\u00ad|\u00ad(?=[\d\s]|$)", re.MULTILINE)
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
# ASCII digits only: Python's \d also matches Thai digits, and OCR reads a ☎ icon as "๑".
PHONE_CANDIDATE_RE = re.compile(
    r"(?<![0-9])(?:\(?\+?[0-9]{1,3}\)?[\s.-]?)?(?:\(?[0-9]{2,4}\)?[\s.-]?)[0-9]{3,4}[\s.-]?[0-9]{3,4}(?![0-9])"
)
# A run that looks like a phone number but has OCR letter-for-digit swaps: O/o for 0, I/l for 1.
# It must start on a digit (or the O of a leading 0), end on a digit, and hold at least 7 real digits, so words are left alone.
_PHONE_CONFUSABLE_RUN_RE = re.compile(r"(?<![A-Za-z0-9])\+?\(?[0-9O][0-9\s().\-OoIl]{7,}[0-9](?![A-Za-z0-9])")
_PHONE_DIGIT_FIX = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1"})


def _fix_phone_confusables(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        run = m.group(0)
        if sum(ch.isdigit() for ch in run) < 7:
            return run
        return run.translate(_PHONE_DIGIT_FIX)

    return _PHONE_CONFUSABLE_RUN_RE.sub(repl, text)


DATE_RANGE_RE = re.compile(r"^(?:19|20)\d{2}[\s.-]+(?:19|20)\d{2}$")
LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9\-_%]+/?",
    re.IGNORECASE,
)
GITHUB_RE = re.compile(
    r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9\-_]+/?",
    re.IGNORECASE,
)
URL_RE = re.compile(r"https?://[^\s<>)\"']+", re.IGNORECASE)
BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•●▪◦‣⁃➢➤▸►✓\uf0b7–—]|\d+[.)])\s+(.+)$")

NON_NAME_LINES = frozenset({
    "contact",
    "contact information",
    "contact info",
    "contact details",
    "personal information",
    "personal details",
    "resume",
    "curriculum vitae",
    "cv",
    "ข้อมูลติดต่อ",
    "ติดต่อ",
    "ช่องทางการติดต่อ",
    "ข้อมูลส่วนตัว",
    "ประวัติย่อ",
})

CORE_SECTIONS = ("experience", "education", "skills")

SECTION_SYNONYMS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "executive summary",
        "profile",
        "career objective",
        "objective",
        "about me",
        "about",
        "ข้อมูลส่วนตัว",
        "สรุปประวัติ",
        "วัตถุประสงค์",
        "แนะนำตัว",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "technical experience",
        "employment history",
        "work history",
        "career history",
        "relevant experience",
        "experience & projects",
        "projects & experience",
        "internship",
        "internships",
        "ประสบการณ์ทำงาน",
        "ประสบการณ์การทำงาน",
        "ประวัติการทำงาน",
        "การฝึกงาน",
    ),
    "education": (
        "education",
        "academic background",
        "academic qualifications",
        "educational background",
        "การศึกษา",
        "ประวัติการศึกษา",
        "วุฒิการศึกษา",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "competencies",
        "technologies",
        "tech stack",
        "skills & technologies",
        "ทักษะ",
        "ทักษะความสามารถ",
        "ความสามารถ",
        "ความสามารถพิเศษ",
    ),
    "projects": (
        "projects",
        "key projects",
        "personal projects",
        "selected projects",
        "academic projects",
        "โปรเจกต์",
        "โครงการ",
        "ผลงาน",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "ใบรับรอง",
        "ประกาศนียบัตร",
        "ใบอนุญาต",
    ),
    "languages": (
        "languages",
        "language skills",
        "ภาษา",
        "ทักษะด้านภาษา",
    ),
    "awards": (
        "awards",
        "honors",
        "honors & awards",
        "achievements",
        "รางวัล",
        "เกียรติประวัติ",
    ),
}

# Precomputed normalized heading -> canonical section key
_HEADING_LOOKUP: dict[str, str] = {
    synonym.lower(): canonical
    for canonical, synonyms in SECTION_SYNONYMS.items()
    for synonym in synonyms
}


def normalize_text(text: str) -> str:
    """Normalize Unicode, remove zero-width characters, and clean excessive blanks."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = ZERO_WIDTH_RE.sub("", normalized)
    normalized = normalized.replace("\r\n", "\n").replace("\r", "\n")
    # PDF exports (often Thai fonts) emit NBSP/odd spaces for ' ' and a soft hyphen for '-'
    normalized = UNICODE_SPACE_RE.sub(" ", normalized)
    normalized = SOFT_HYPHEN_AS_DASH_RE.sub("-", normalized).replace("­", "")

    cleaned_lines: list[str] = []
    blank_streak = 0
    for line in normalized.split("\n"):
        stripped = re.sub(r"[ \t]+", " ", line).strip()
        if not stripped:
            blank_streak += 1
            if blank_streak <= 1:
                cleaned_lines.append("")
        else:
            blank_streak = 0
            cleaned_lines.append(stripped)
    return "\n".join(cleaned_lines).strip()


DEGREE_OR_ORG_RE = re.compile(
    r"\b(?:b\.?sc|b\.?eng|b\.?a|m\.?sc|m\.?eng|m\.?b\.?a|ph\.?d|bachelor|master|university|college|institute|school|gpa)\b",
    re.IGNORECASE,
)

JOB_TITLE_RE = re.compile(
    r"\b(?:developer|engineer|designer|manager|architect|analyst|consultant|intern|specialist|lead|director|coordinator|administrator|programmer|scientist|officer|executive|full[\s-]?stack|front[\s-]?end|back[\s-]?end|devops|qa|tester)\b",
    re.IGNORECASE,
)

_NAME_LABEL_RE = re.compile(
    r"^\s*(?:full\s*name|candidate\s*name|name|ชื่อ\s*[-–—]?\s*(?:นาม)?สกุล|ชื่อจริง(?:และนามสกุล)?)\s*[:\-–—]\s*(.+)$",
    re.IGNORECASE,
)
_NICKNAME_INLINE_LABEL_RE = re.compile(
    r"^\s*(?:nick\s*name|aka|call\s+me|ชื่อเล่น)\s*[:=\-–—]?\s*",
    re.IGNORECASE,
)
_NICKNAME_FIELD_EN_RE = re.compile(
    r"(?:^|[\s|•●,;])(?:nick\s*name|call\s+me|aka)\s*[:=\-–—]\s*[\"'“‘(\[]?\s*([A-Za-z\u0e00-\u0e7f][A-Za-z\u0e00-\u0e7f' -]{0,18})",
    re.IGNORECASE,
)
_NICKNAME_FIELD_TH_RE = re.compile(
    r"(?:^|[\s|•●,;])ชื่อเล่น\s*(?:[:=\-–—]|\s+)\s*[\"'“‘(\[]?\s*([A-Za-z\u0e00-\u0e7f][A-Za-z\u0e00-\u0e7f' -]{0,18})",
)
_INLINE_PAREN_NICK_RE = re.compile(r"[\(\[（]\s*([^\)\]）]{1,32}?)\s*[\)\]）]")
_INLINE_QUOTE_NICK_RE = re.compile(
    r"(?:^|\s)[\"'“‘]\s*([A-Za-z\u0e00-\u0e7f][A-Za-z\u0e00-\u0e7f' -]{0,18}?)\s*[\"'”’](?=\s|$)"
)
_EN_HONORIFIC_RE = re.compile(r"^(?:mr|mrs|ms|miss)\.?\s+", re.IGNORECASE)
_TH_HONORIFIC_STRICT_RE = re.compile(r"^(?:นางสาว|น\.ส\.|ด\.ช\.|ด\.ญ\.|ว่าที่\s*ร\.ต\.)\s*")
_TH_HONORIFIC_SPACED_RE = re.compile(r"^(?:นาย|นาง)\s+")
_TH_HONORIFIC_ATTACHED_RE = re.compile(r"^(?:นาย|นาง)(?=[\u0e01-\u0e4e]{2,}\s+[\u0e01-\u0e4e]{2,})")
_NICKNAME_STOP_TRAIL_RE = re.compile(
    r"\s+(?:age|dob|birth|gender|sex|email|tel|phone|mobile|address|nationality|status|อายุ|วันเกิด|เพศ|อีเมล|เบอร์|โทร|ที่อยู่|สัญชาติ|สถานภาพ)\b.*$",
    re.IGNORECASE,
)
_NON_NICKNAME_WORDS = frozenset({
    "native", "fluent", "intermediate", "basic", "beginner", "advanced", "proficient",
    "remote", "hybrid", "onsite", "on-site", "full-time", "part-time", "freelance",
    "thai", "english", "bangkok", "thailand", "gpa", "gpax", "honors", "honours",
    "present", "current", "now", "cv", "resume", "male", "female", "single",
    "mr", "ms", "mrs", "miss", "dr", "new", "fresh", "graduate",
    "เกียรตินิยม", "ปัจจุบัน", "ชาย", "หญิง", "โสด", "ไทย", "อังกฤษ",
    "กรุงเทพ", "กรุงเทพฯ", "ประเทศไทย", "ดีมาก", "ดี", "พอใช้", "พื้นฐาน",
})
_USERNAME_TOKEN_RE = re.compile(r"^[A-Za-z0-9._-]+$")

# --- Age & Date of Birth extraction (EN + TH, CE + BE) ---
_MIN_RESUME_AGE = 15
_MAX_RESUME_AGE = 85

_EXPLICIT_AGE_EN_RE = re.compile(
    r"(?:^|[\s|•●,;(\[])age\s*(?:[:=\-–—]|\s+)\s*(\d{2})\b(?:\s*(?:years?\s*old|yrs?\s*old|years?|yrs?)\b)?",
    re.IGNORECASE,
)
_EXPLICIT_AGE_TH_RE = re.compile(
    r"(?:^|[\s|•●,;(\[])อายุ\s*(?:[:=\-–—]|\s*)\s*(\d{2})(?:\s*(?:ปี|ขวบ))?(?!\d)"
)
_INLINE_YEARS_OLD_RE = re.compile(r"(?<!\d)(\d{2})\s*[-\s]?(?:years?|yrs?)[-\s]+old\b", re.IGNORECASE)
_DOB_LABEL_RE = re.compile(
    r"(?:date\s+of\s+birth|d\.?\s*o\.?\s*b\.?|birth\s*date|birth\s*day|born(?:\s+on)?|birth\s+year|"
    r"วัน\s*/?\s*เดือน\s*/?\s*ปี\s*เกิด|วันเดือนปีเกิด|วันเกิด|เกิดวันที่|เกิดเมื่อ|เกิดปี|เกิด\s*พ\.?\s*ศ\.?)"
    r"\s*[:=\-–—]?\s*(.+)$",
    re.IGNORECASE,
)
_MONTH_MAP: dict[str, int] = {
    # English
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
    # Thai full & abbreviated
    "มกราคม": 1, "ม.ค.": 1, "ม.ค": 1, "มค": 1,
    "กุมภาพันธ์": 2, "ก.พ.": 2, "ก.พ": 2, "กพ": 2,
    "มีนาคม": 3, "มี.ค.": 3, "มี.ค": 3, "มีค": 3,
    "เมษายน": 4, "เม.ย.": 4, "เม.ย": 4, "เมย": 4,
    "พฤษภาคม": 5, "พ.ค.": 5, "พ.ค": 5, "พค": 5,
    "มิถุนายน": 6, "มิ.ย.": 6, "มิ.ย": 6, "มิย": 6,
    "กรกฎาคม": 7, "ก.ค.": 7, "ก.ค": 7, "กค": 7,
    "สิงหาคม": 8, "ส.ค.": 8, "ส.ค": 8, "สค": 8,
    "กันยายน": 9, "ก.ย.": 9, "ก.ย": 9, "กย": 9,
    "ตุลาคม": 10, "ต.ค.": 10, "ต.ค": 10, "ตค": 10,
    "พฤศจิกายน": 11, "พ.ย.": 11, "พ.ย": 11, "พย": 11,
    "ธันวาคม": 12, "ธ.ค.": 12, "ธ.ค": 12, "ธค": 12,
}
_MONTH_PATTERN = "|".join(sorted((re.escape(k) for k in _MONTH_MAP), key=len, reverse=True))
_DATE_ISO_RE = re.compile(r"\b((?:19|20|24|25)\d{2})[/.-](\d{1,2})[/.-](\d{1,2})\b")
_DATE_DMY_RE = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-]((?:19|20|24|25)\d{2})\b")
_DATE_D_MON_Y_RE = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+({_MONTH_PATTERN})\.?,?\s+(?:พ\.?\s*ศ\.?\s*)?((?:19|20|24|25)\d{{2}})\b",
    re.IGNORECASE,
)
_DATE_MON_D_Y_RE = re.compile(
    rf"\b({_MONTH_PATTERN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+((?:19|20|24|25)\d{{2}})\b",
    re.IGNORECASE,
)
_BIRTH_YEAR_ONLY_RE = re.compile(r"(?:พ\.?\s*ศ\.?\s*|ค\.?\s*ศ\.?\s*)?((?:19|20|24|25)\d{2})\b")


def _normalize_birth_year(year: int) -> int:
    # Convert Thai Buddhist Era (พ.ศ., e.g. 2545 -> 2002)
    return year - 543 if year >= 2400 else year


def _age_from_dob(year: int, month: int | None, day: int | None, today: date) -> int | None:
    ce_year = _normalize_birth_year(year)
    if not (1900 <= ce_year <= today.year):
        return None
    if month is not None and day is not None:
        try:
            dob = date(ce_year, month, day)
        except ValueError:
            return None
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    else:
        age = today.year - ce_year
    return age if _MIN_RESUME_AGE <= age <= _MAX_RESUME_AGE else None


def _parse_date_parts(fragment: str) -> tuple[int, int | None, int | None] | None:
    """Parse the first date in a fragment into (raw_year, month, day); year may be พ.ศ."""
    # Trim anything after another delimiter / unrelated field
    chunk = re.split(r"[|•●;]", fragment, maxsplit=1)[0].strip()
    if not chunk:
        return None

    m = _DATE_D_MON_Y_RE.search(chunk)
    if m:
        day, mon_str, year = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        month = _MONTH_MAP.get(mon_str) or _MONTH_MAP.get(mon_str.rstrip("."))
        if month:
            return year, month, day

    m = _DATE_MON_D_Y_RE.search(chunk)
    if m:
        mon_str, day, year = m.group(1).lower(), int(m.group(2)), int(m.group(3))
        month = _MONTH_MAP.get(mon_str) or _MONTH_MAP.get(mon_str.rstrip("."))
        if month:
            return year, month, day

    m = _DATE_ISO_RE.search(chunk)
    if m:
        return int(m.group(1)), int(m.group(2)), int(m.group(3))

    m = _DATE_DMY_RE.search(chunk)
    if m:
        first, second, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Prefer DD/MM/YYYY (standard in Thailand), fall back to MM/DD/YYYY if second > 12
        if 1 <= second <= 12:
            return year, second, first
        if 1 <= first <= 12:
            return year, first, second

    m = _BIRTH_YEAR_ONLY_RE.search(chunk)
    if m:
        return int(m.group(1)), None, None

    return None


def _parse_dob_fragment(fragment: str, today: date) -> int | None:
    parts = _parse_date_parts(fragment)
    return _age_from_dob(*parts, today) if parts else None


def extract_date_of_birth(text: str, today: date | None = None) -> str | None:
    """Return the labeled date of birth as ISO 'YYYY-MM-DD' (ค.ศ.), or 'YYYY' when only a year is given."""
    ref_today = today or date.today()
    for raw_line in text.split("\n")[:80]:
        m = _DOB_LABEL_RE.search(raw_line.strip())
        if not m:
            continue
        parts = _parse_date_parts(m.group(1))
        if not parts or _age_from_dob(*parts, ref_today) is None:
            continue
        year, month, day = parts
        ce_year = _normalize_birth_year(year)
        if month is not None and day is not None:
            return f"{ce_year:04d}-{month:02d}-{day:02d}"
        return f"{ce_year:04d}"
    return None


def extract_age(text: str, today: date | None = None) -> int | None:
    """Extract candidate age directly ('Age: 23', 'อายุ 23 ปี') or calculate from Date of Birth (CE/BE)."""
    ref_today = today or date.today()
    lines = text.split("\n")

    # 1. Explicit Age declarations ('Age: 23', 'อายุ 23 ปี', '23 years old')
    for raw_line in lines[:80]:
        line = raw_line.strip()
        if not line:
            continue
        for pattern in (_EXPLICIT_AGE_TH_RE, _EXPLICIT_AGE_EN_RE, _INLINE_YEARS_OLD_RE):
            m = pattern.search(line)
            if m:
                val = int(m.group(1))
                if _MIN_RESUME_AGE <= val <= _MAX_RESUME_AGE:
                    return val

    # 2. Calculate from explicit Date of Birth / วันเกิด / วันเดือนปีเกิด (supports ค.ศ. & พ.ศ.)
    for raw_line in lines[:80]:
        line = raw_line.strip()
        if not line:
            continue
        m = _DOB_LABEL_RE.search(line)
        if m:
            age = _parse_dob_fragment(m.group(1), ref_today)
            if age is not None:
                return age

    return None


def _email_name_tokens(email: str | None) -> set[str]:
    """Extract meaningful alphabetic tokens (>=3 chars) from an email's local part."""
    if not email or "@" not in email:
        return set()
    local = email.split("@", 1)[0].lower()
    return {tok for tok in re.split(r"[._+\-\d]+", local) if len(tok) >= 3}


def _name_matches_email(candidate: str, email_tokens: set[str]) -> bool:
    if not email_tokens:
        return False
    cand_tokens = {
        tok for tok in re.split(r"[\s._+\-()\"'“”‘’\[\]]+", candidate.lower()) if len(tok) >= 3
    }
    return any(
        ct in et or et in ct
        for ct in cand_tokens
        for et in email_tokens
    )


def _looks_like_username(candidate: str) -> bool:
    """Reject single-token social/GitHub handles like 'Cell1991', 'celleb', 'panupong_dev'."""
    cleaned = candidate.strip()
    if not cleaned or " " in cleaned:
        return False
    if any(ch.isdigit() for ch in cleaned) or "_" in cleaned:
        return True
    # A single all-lowercase ASCII handle (e.g. 'celleb') is almost never a full candidate name
    if _USERNAME_TOKEN_RE.match(cleaned) and cleaned.islower():
        return True
    return False


def _clean_nickname_candidate(raw: str) -> str:
    cleaned = raw.strip(" \t\r\n()[]{}（）\"'“”‘’:;,.|/-–—")
    cleaned = _NICKNAME_INLINE_LABEL_RE.sub("", cleaned)
    cleaned = _NICKNAME_STOP_TRAIL_RE.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t()[]{}（）\"'“”‘’:;,.|/-–—")
    return cleaned


def is_plausible_nickname(nickname: str, full_name: str = "") -> bool:
    """Return True when `nickname` looks like a real Thai/English nickname rather than metadata."""
    cleaned = _clean_nickname_candidate(nickname)
    if not cleaned or len(cleaned) > 20:
        return False
    if any(ch.isdigit() for ch in cleaned):
        return False
    if not re.fullmatch(r"[A-Za-z\u0e00-\u0e7f][A-Za-z\u0e00-\u0e7f' -]{0,19}", cleaned):
        return False
    words = cleaned.split()
    if not (1 <= len(words) <= 2):
        return False
    low = cleaned.lower()
    if low in _NON_NICKNAME_WORDS or any(w.lower() in _NON_NICKNAME_WORDS for w in words):
        return False
    if DEGREE_OR_ORG_RE.search(cleaned) or JOB_TITLE_RE.search(cleaned):
        return False
    if _match_heading(cleaned) is not None:
        return False
    if full_name:
        name_words = {w.lower() for w in re.split(r"[\s()\"'“”‘’\[\],]+", full_name) if w}
        if low in name_words:
            return False
    return True


def _strip_honorifics(name: str) -> str:
    cleaned = _EN_HONORIFIC_RE.sub("", name.strip())
    cleaned = _TH_HONORIFIC_STRICT_RE.sub("", cleaned)
    cleaned = _TH_HONORIFIC_SPACED_RE.sub("", cleaned)
    # Strip attached นาย/นาง only when it isn't a real word like นายก...
    if _TH_HONORIFIC_ATTACHED_RE.match(cleaned) and not cleaned.startswith(("นายก", "นางฟ้า")):
        cleaned = _TH_HONORIFIC_ATTACHED_RE.sub("", cleaned)
    return cleaned.strip()


def extract_nickname_from_text(text: str, full_name: str = "") -> str | None:
    """Find an explicit nickname field (e.g. 'Nickname: Cell', 'ชื่อเล่น: น้ำฝน') in resume text."""
    for raw_line in text.split("\n")[:60]:
        line = raw_line.strip()
        if not line:
            continue
        for pattern in (_NICKNAME_FIELD_TH_RE, _NICKNAME_FIELD_EN_RE):
            m = pattern.search(line)
            if not m:
                continue
            # Cut off at trailing delimiters or next inline label
            raw_val = re.split(r"[|•●,;\)\]\"'”’]", m.group(1), maxsplit=1)[0]
            cand = _clean_nickname_candidate(raw_val)
            # If Thai label captured extra words ("เซลล์ อายุ 22"), keep first word if needed
            if not is_plausible_nickname(cand, full_name) and " " in cand:
                cand = cand.split()[0]
            if is_plausible_nickname(cand, full_name):
                return cand
    return None


def _extract_labeled_name_from_text(text: str) -> str | None:
    """Extract candidate name from explicit labels such as 'Name: ...' or 'ชื่อ-นามสกุล: ...'."""
    for raw_line in text.split("\n")[:40]:
        line = raw_line.strip()
        if not line:
            continue
        m = _NAME_LABEL_RE.match(line)
        if not m:
            continue
        candidate = re.split(r"\s*[|•●]\s*", m.group(1).strip())[0].strip()
        if is_plausible_name(candidate):
            return candidate
    return None


def format_candidate_name(raw_name: str, resume_text: str = "") -> str:
    """Normalize a candidate name into `FirstName LastName` or `FirstName LastName (Nickname)`.

    Handles:
    - Middle/front/end parenthesized or bracketed nicknames:
      'THANAPHAT (Cell) CHICHU' -> 'THANAPHAT CHICHU (Cell)'
      '(Cell) THANAPHAT CHICHU' -> 'THANAPHAT CHICHU (Cell)'
    - Quoted nicknames:
      'Somchai "Pop" Jaidee' -> 'Somchai Jaidee (Pop)'
    - Slash-separated trailing nickname:
      'Somchai Jaidee / Pop' -> 'Somchai Jaidee (Pop)'
    - Honorific prefixes ('Mr.', 'Ms.', 'นาย', 'นางสาว', 'น.ส.') and field labels ('Name:', 'ชื่อ-นามสกุล:')
    - Comma-reversed names ('CHICHU, THANAPHAT' -> 'THANAPHAT CHICHU')
    - Explicit 'Nickname:' / 'ชื่อเล่น:' fields elsewhere in the resume body
    """
    text = raw_name.replace("（", "(").replace("）", ")")
    text = re.sub(r"\s+", " ", text).strip(" :|•●-")

    label_match = _NAME_LABEL_RE.match(text)
    if label_match:
        text = label_match.group(1).strip()

    nickname: str | None = None

    # 1. Extract parenthesized or bracketed segment(s) from anywhere in the name
    paren_matches = list(_INLINE_PAREN_NICK_RE.finditer(text))
    if paren_matches:
        base_without_parens = _INLINE_PAREN_NICK_RE.sub(" ", text)
        base_without_parens = re.sub(r"\s+", " ", base_without_parens).strip(" :|•●,-")
        for m in paren_matches:
            cand = _clean_nickname_candidate(m.group(1))
            if nickname is None and is_plausible_nickname(cand, base_without_parens):
                nickname = cand
        if base_without_parens:
            text = base_without_parens

    # 2. Extract quoted nickname ('Somchai "Pop" Jaidee')
    if nickname is None:
        qm = _INLINE_QUOTE_NICK_RE.search(text)
        if qm:
            base_without_q = (text[: qm.start()] + " " + text[qm.end() :]).strip()
            base_without_q = re.sub(r"\s+", " ", base_without_q).strip(" :|•●,-")
            cand = _clean_nickname_candidate(qm.group(1))
            if base_without_q and is_plausible_nickname(cand, base_without_q):
                nickname = cand
                text = base_without_q

    # 3. Trailing slash nickname ('Somchai Jaidee / Pop')
    if nickname is None and "/" in text:
        left, right = (part.strip() for part in text.rsplit("/", 1))
        if len(left.split()) >= 2 and len(right.split()) == 1:
            cand = _clean_nickname_candidate(right)
            if is_plausible_nickname(cand, left):
                nickname = cand
                text = left

    # 4. Strip honorific prefixes (Mr., Ms., นาย, นางสาว, น.ส.)
    text = _strip_honorifics(text)

    # 5. Flip comma-reversed 'LastName, FirstName' -> 'FirstName LastName'
    if "," in text:
        parts = [p.strip() for p in text.split(",") if p.strip()]
        if len(parts) == 2 and 1 <= len(parts[0].split()) <= 2 and 1 <= len(parts[1].split()) <= 2:
            text = f"{parts[1]} {parts[0]}"

    base_name = re.sub(r"\s+", " ", text).strip(" :|•●,-")

    # 6. If still no nickname, scan resume text for explicit 'Nickname:' / 'ชื่อเล่น:' fields
    if nickname is None and resume_text:
        nickname = extract_nickname_from_text(resume_text, full_name=base_name)

    if nickname and base_name and is_plausible_nickname(nickname, base_name):
        return f"{base_name} ({nickname})"
    return base_name


_NON_NAME_FIELD_LABEL_RE = re.compile(
    r"^\s*(?:nick\s*name|aka|call\s+me|age|dob|date\s+of\s+birth|birth(?:day|date)?|gender|sex|"
    r"nationality|religion|marital|status|address|location|city|country|phone|tel|mobile|email|"
    r"website|portfolio|linkedin|github|line(?:\s*id)?|languages?|salary|expected\s+salary|"
    r"ชื่อเล่น|อายุ|วันเกิด|เพศ|สัญชาติ|ศาสนา|สถานภาพ|ที่อยู่|เบอร์(?:โทร)?|โทร(?:ศัพท์)?|อีเมล|ภาษา|เงินเดือน)\s*[:=\-–—]",
    re.IGNORECASE,
)


def is_plausible_name(candidate: str) -> bool:
    """Check whether a string looks like a person's name rather than a heading, job title, degree, or URL."""
    cleaned = re.sub(r"\s+", " ", candidate).strip(" :|•●-")
    if _NON_NAME_FIELD_LABEL_RE.match(cleaned):
        return False
    label_match = _NAME_LABEL_RE.match(cleaned)
    if label_match:
        cleaned = label_match.group(1).strip()
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 65:
        return False
    if cleaned.rstrip(":").lower() in NON_NAME_LINES:
        return False
    if _match_heading(cleaned) is not None:
        return False
    if (
        "@" in cleaned
        or "http" in cleaned.lower()
        or "linkedin.com" in cleaned.lower()
        or "github.com" in cleaned.lower()
    ):
        return False
    if sum(1 for ch in cleaned if ch.isdigit()) >= 3:
        return False
    if DEGREE_OR_ORG_RE.search(cleaned):
        return False
    if JOB_TITLE_RE.search(cleaned):
        return False
    words = cleaned.split()
    return 1 <= len(words) <= 6


def _is_multi_word_name(candidate: str) -> bool:
    base = format_candidate_name(candidate)
    # Remove trailing (Nickname) before counting FirstName + LastName words
    base_no_nick = _INLINE_PAREN_NICK_RE.sub("", base).strip()
    return len(base_no_nick.split()) >= 2


def extract_candidate_name(
    text: str,
    name_hint: str | None = None,
    email: str | None = None,
) -> str | None:
    """Extract and normalize candidate name as `FirstName LastName` or `FirstName LastName (Nickname)`."""
    email_tokens = _email_name_tokens(email)
    valid_hint = (
        name_hint
        if name_hint and is_plausible_name(name_hint) and not _looks_like_username(name_hint)
        else None
    )

    # Layer 1+2: If largest-font header hint is a full name AND matches email (or no better email match exists)
    if valid_hint and _is_multi_word_name(valid_hint) and _name_matches_email(valid_hint, email_tokens):
        return format_candidate_name(valid_hint, resume_text=text)

    # Layer 2: Check top lines for an explicit multi-word name matching the email local-part
    if email_tokens:
        for raw_line in text.split("\n")[:25]:
            candidate = re.split(r"\s*[|•●]\s*", raw_line.strip())[0].strip()
            if (
                is_plausible_name(candidate)
                and not _looks_like_username(candidate)
                and _is_multi_word_name(candidate)
                and _name_matches_email(candidate, email_tokens)
            ):
                return format_candidate_name(candidate, resume_text=text)

    # Layer 1: Prefer largest-font plausible header hint from PDF/OCR page 1
    if valid_hint:
        return format_candidate_name(valid_hint, resume_text=text)

    # Layer 2b: Explicit labeled full name ('Name: ...', 'ชื่อ-นามสกุล: ...')
    labeled = _extract_labeled_name_from_text(text)
    if labeled:
        return format_candidate_name(labeled, resume_text=text)

    # Fallback: top header lines before any standard section heading (prefer multi-word full names)
    single_word_fallback: str | None = None
    for raw_line in text.split("\n")[:12]:
        line = raw_line.strip()
        if not line:
            continue
        if line.rstrip(":").strip().lower() in NON_NAME_LINES:
            continue
        if _match_heading(line) is not None:
            break
        candidate = re.split(r"\s*[|•●]\s*", line)[0].strip()
        if is_plausible_name(candidate) and not _looks_like_username(candidate):
            if _is_multi_word_name(candidate):
                return format_candidate_name(candidate, resume_text=text)
            if single_word_fallback is None:
                single_word_fallback = candidate

    if single_word_fallback:
        return format_candidate_name(single_word_fallback, resume_text=text)
    return None


def extract_contact_info(
    text: str,
    name_hint: str | None = None,
    link_uris: list[str] | None = None,
) -> ContactInfo:
    """Extract candidate name, age, email, phone, LinkedIn, GitHub, and portfolio URLs."""
    email_match = EMAIL_RE.search(text)
    # Strip separator glyphs a design puts right before the address ("5678|_name@uni.ac.th")
    email = email_match.group(0).lstrip("_.-+%") if email_match else None
    candidate_name = extract_candidate_name(text, name_hint=name_hint, email=email)
    age = extract_age(text)

    phone: str | None = None
    for match in PHONE_CANDIDATE_RE.finditer(_fix_phone_confusables(text)):
        candidate = match.group(0).strip()
        if DATE_RANGE_RE.match(candidate):
            continue
        digits = re.sub(r"\D", "", candidate)
        if 9 <= len(digits) <= 15:
            phone = candidate
            break

    linkedin_match = LINKEDIN_RE.search(text)
    linkedin_url = linkedin_match.group(0).rstrip("/") if linkedin_match else None

    github_match = GITHUB_RE.search(text)
    github_url = github_match.group(0).rstrip("/") if github_match else None

    portfolio_urls: list[str] = []
    for url_match in URL_RE.finditer(text):
        url = url_match.group(0).rstrip(".,;:")
        lower = url.lower()
        if "linkedin.com/in/" in lower or "github.com/" in lower:
            continue
        if url not in portfolio_urls:
            portfolio_urls.append(url)

    # Also inspect embedded PDF/DOCX hyperlink annotations (handles clickable usernames/icons)
    for raw_uri in link_uris or []:
        uri = raw_uri.strip().rstrip(".,;:/")
        if not uri or uri.lower().startswith("mailto:") or uri.lower().startswith("tel:"):
            continue
        lower = uri.lower()
        if "linkedin.com/in/" in lower:
            if not linkedin_url:
                linkedin_url = uri
            continue
        if "github.com/" in lower:
            if not github_url:
                github_url = uri
            continue
        if any(
            skip in lower
            for skip in (
                "schemas.openxmlformats.org",
                "w3.org",
                "fonts.googleapis.com",
                "canva.com/help",
            )
        ):
            continue
        if lower.startswith(("http://", "https://")) and uri not in portfolio_urls:
            portfolio_urls.append(uri)

    return ContactInfo(
        candidate_name=candidate_name,
        age=age,
        email=email,
        phone=phone,
        linkedin_url=linkedin_url,
        github_url=github_url,
        portfolio_urls=portfolio_urls,
    )


def _match_heading(line: str) -> str | None:
    """Return canonical section name if a line represents a standalone heading."""
    cleaned = line.strip()
    if not cleaned or len(cleaned) > 60:
        return None
    # Strip trailing colon and decorative symbols/pipes
    candidate = re.sub(r"^[\s•●▪\-_*#|:]+|[\s:|_\-*]+$", "", cleaned).lower()
    if candidate in _HEADING_LOOKUP:
        return _HEADING_LOOKUP[candidate]
    return None


def segment_sections(text: str) -> tuple[dict[str, str], list[str], list[str]]:
    """Segment normalized resume text into canonical sections.

    Returns:
        (sections_map, detected_headings, missing_standard_sections)
    """
    buckets: dict[str, list[str]] = {}
    detected_headings: list[str] = []
    current_section = "header"

    for line in text.split("\n"):
        if not line.strip():
            continue
        canonical = _match_heading(line)
        if canonical is not None:
            current_section = canonical
            detected_headings.append(line.strip())
            buckets.setdefault(current_section, [])
            continue
        buckets.setdefault(current_section, []).append(line.strip())

    sections = {
        key: "\n".join(lines).strip()
        for key, lines in buckets.items()
        if lines
    }
    missing = [sec for sec in CORE_SECTIONS if sec not in sections]
    return sections, detected_headings, missing


def extract_bullets(sections: dict[str, str], raw_text: str) -> list[str]:
    """Extract experience/project bullet points, rejoining PDF-wrapped continuation lines."""
    target_chunks = [
        sections[k] for k in ("experience", "projects") if k in sections
    ]
    source = "\n".join(target_chunks) if target_chunks else raw_text

    bullets: list[str] = []
    current_bullet: str | None = None

    def _flush() -> None:
        nonlocal current_bullet
        if current_bullet and len(current_bullet) >= 10:
            bullets.append(current_bullet)
        current_bullet = None

    for raw_line in source.split("\n"):
        line = raw_line.strip()
        if not line:
            _flush()
            continue

        match = BULLET_PREFIX_RE.match(line)
        if match:
            _flush()
            current_bullet = match.group(1).strip()
            continue

        # Rejoin wrapped continuation lines when the active bullet is mid-sentence
        if current_bullet is not None:
            ends_sentence = current_bullet.endswith((".", "!", "?"))
            looks_like_new_entry = bool(
                "|" in line
                or DATE_RANGE_RE.match(line)
                or (ends_sentence and line[0].isupper())
            )
            if not looks_like_new_entry:
                # Avoid inserting extra space between Thai characters when PDF wraps Thai runs
                joiner = (
                    ""
                    if ("\u0e00" <= current_bullet[-1] <= "\u0e7f" and "\u0e00" <= line[0] <= "\u0e7f")
                    else " "
                )
                current_bullet = f"{current_bullet}{joiner}{line}"
            else:
                _flush()

    _flush()
    return bullets


def detect_language(text: str) -> Literal["en", "th", "mixed", "unknown"]:
    """Detect whether resume text is primarily English, Thai, or bilingual mixed."""
    thai_chars = sum(1 for ch in text if "\u0e00" <= ch <= "\u0e7f")
    latin_chars = sum(1 for ch in text if ("a" <= ch.lower() <= "z"))
    total = thai_chars + latin_chars
    if total == 0:
        return "unknown"
    thai_ratio = thai_chars / total
    if thai_ratio >= 0.65:
        return "th"
    if thai_ratio <= 0.15:
        return "en"
    return "mixed"


def estimate_word_count(text: str) -> int:
    """Estimate bilingual word count (handles unspaced Thai runs alongside Latin words)."""
    latin_words = re.findall(r"[A-Za-z0-9]+(?:['._+-][A-Za-z0-9]+)*", text)
    thai_chars = sum(1 for ch in text if "\u0e00" <= ch <= "\u0e7f")
    # Average Thai word length is ~5.5 characters (NECTEC BEST corpus benchmark)
    thai_word_estimate = round(thai_chars / 5.5) if thai_chars > 0 else 0
    return len(latin_words) + thai_word_estimate
