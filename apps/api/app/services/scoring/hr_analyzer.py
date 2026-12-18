"""HR Decision Intelligence Engine: candidate profile extraction, Must-Have/Nice-to-Have
evaluation, skill evidence lookup, red-flag detection, and tailored interview questions.

100% deterministic and bilingual (Thai + English) so HR gets instant, reproducible
screening decisions without requiring external API keys.
"""

from __future__ import annotations

from datetime import date
import re

from app.schemas.scan import (
    CandidateProfileSummary,
    ContactInfo,
    EducationEntry,
    HrDecision,
    HrVerdict,
    InterviewQuestion,
    SkillEvidenceItem,
    SkillGapResult,
)
from app.services.scoring.ats_scorer import (
    HARD_SKILL_ALIASES,
    METRIC_RE,
    SOFT_SKILL_ALIASES,
    extract_all_resume_skills,
)

_MONTH_NUM: dict[str, int] = {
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
    "ม.ค.": 1, "ม.ค": 1, "มกราคม": 1,
    "ก.พ.": 2, "ก.พ": 2, "กุมภาพันธ์": 2,
    "มี.ค.": 3, "มี.ค": 3, "มีนาคม": 3,
    "เม.ย.": 4, "เม.ย": 4, "เมษายน": 4,
    "พ.ค.": 5, "พ.ค": 5, "พฤษภาคม": 5,
    "มิ.ย.": 6, "มิ.ย": 6, "มิถุนายน": 6,
    "ก.ค.": 7, "ก.ค": 7, "กรกฎาคม": 7,
    "ส.ค.": 8, "ส.ค": 8, "สิงหาคม": 8,
    "ก.ย.": 9, "ก.ย": 9, "กันยายน": 9,
    "ต.ค.": 10, "ต.ค": 10, "ตุลาคม": 10,
    "พ.ย.": 11, "พ.ย": 11, "พฤศจิกายน": 11,
    "ธ.ค.": 12, "ธ.ค": 12, "ธันวาคม": 12,
}
_MON_PAT = "|".join(sorted((re.escape(k) for k in _MONTH_NUM), key=len, reverse=True))
_DATE_RANGE_FULL_RE = re.compile(
    rf"(?:(?:\d{{1,2}}\s+)?({_MON_PAT})\.?\s+)?((?:19|20|25)\d{{2}})\s*(?:[-–—]|to|ถึง)\s*"
    rf"(?:(present|current|now|ปัจจุบัน)|(?:(?:\d{{1,2}}\s+)?({_MON_PAT})\.?\s+)?((?:19|20|25)\d{{2}}))",
    re.IGNORECASE,
)
_NUMERIC_YM_RANGE_RE = re.compile(
    r"(?:(\d{1,2})[/.-])?((?:19|20|25)\d{2})\s*(?:[-–—]|to|ถึง)\s*"
    r"(?:(present|current|now|ปัจจุบัน)|(?:(\d{1,2})[/.-])?((?:19|20|25)\d{2}))",
    re.IGNORECASE,
)
_EXPLICIT_EXP_YEARS_RE = re.compile(
    r"(?:(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience|ประสบการณ์(?:ทำงาน|การทำงาน)?\s*(?:กว่า|มากกว่า)?\s*(\d+(?:\.\d+)?)\+?\s*ปี)",
    re.IGNORECASE,
)
_INTERN_LINE_RE = re.compile(r"\b(?:intern|internship|trainee|co-op|สหกิจ|ฝึกงาน)\b", re.IGNORECASE)
_STUDENT_HINT_RE = re.compile(
    r"\b(?:undergraduate|student|expected\s+20\d{2}|expected\s+graduation|กำลังศึกษา|นักศึกษา)\b",
    re.IGNORECASE,
)

_GPAX_RE = re.compile(r"\b(?:gpax?|grade\s+point|เกรดเฉลี่?ย)\s*[:=\-]?\s*([0-4][.,]\d{1,2})(?!\d)(?:\s*/\s*4(?:[.,]00?)?)?", re.IGNORECASE)


def _valid_gpax(raw: str) -> str | None:
    """Normalize an OCR'd GPA ("3,10" -> "3.10") and reject values a 4-point scale can't have."""
    value = raw.replace(",", ".")
    return value if float(value) <= 4.0 else None
_DEGREE_LINE_RE = re.compile(
    r"\b(?:ph\.?d|doctorate|m\.?sc|m\.?eng|m\.?b\.?a|m\.?a|master(?:'s)?|"
    r"b\.?sc|b\.?eng|b\.?b\.?a|b\.?a|b\.?tech|bachelor(?:'s)?|diploma|associate)\b|"
    r"(?:ปริญญาเอก|ปริญญาโท|ปริญญาตรี|วท\.บ\.|วศ\.บ\.|บธ\.บ\.|ศศ\.บ\.|ปวส\.|วิทยาศาสตรบัณฑิต|วิศวกรรมศาสตรบัณฑิต|บริหารธุรกิจบัณฑิต)",
    re.IGNORECASE,
)
_UNI_LINE_RE = re.compile(
    r"(?:university|institute|college|school\s+of|polytechnic|มหาวิทยาลัย|สถาบันเทคโนโลยี|วิทยาลัย)",
    re.IGNORECASE,
)
_LANG_LINE_RE = re.compile(
    r"\b(thai|english|japanese|chinese|mandarin|korean|german|french|ภาษาไทย|ภาษาอังกฤษ|ภาษาญี่ปุ่น|ภาษาจีน)\b"
    r"(?:\s*[\(\[:\-–—]?\s*((?:cefr\s*)?[abc][12]|native|fluent|proficient|advanced|upper[- ]intermediate|intermediate|conversational|basic|beginner|good|fair|ดีมาก|ดี|พอใช้|เจ้าของภาษา|สื่อสารได้)\)?\]?)?",
    re.IGNORECASE,
)
_LANG_TEST_RE = re.compile(
    r"\b(TOEIC\s*[:\-]?\s*\d{3}|IELTS\s*[:\-]?\s*\d(?:\.\d)?|TOEFL\s*[:\-]?\s*\d{2,3}|JLPT\s*N[1-5]|HSK\s*[1-6]|TOPIK\s*(?:I{1,2}|[1-6])|CU-TEP\s*[:\-]?\s*\d{2,3}|TU-GET\s*[:\-]?\s*\d{2,3}|CEFR\s*[:\-]?\s*[ABC][12])\b",
    re.IGNORECASE,
)

def _test_score_language(score_txt: str) -> str | None:
    up = score_txt.upper()
    if up.startswith(("TOEIC", "IELTS", "TOEFL", "CU-TEP", "TU-GET", "CEFR")):
        return "อังกฤษ"
    if up.startswith("JLPT"):
        return "ญี่ปุ่น"
    if up.startswith("HSK"):
        return "จีน"
    if up.startswith("TOPIK"):
        return "เกาหลี"
    return None

_LANG_DISPLAY: dict[str, str] = {
    "thai": "ไทย",
    "ภาษาไทย": "ไทย",
    "english": "อังกฤษ",
    "ภาษาอังกฤษ": "อังกฤษ",
    "japanese": "ญี่ปุ่น",
    "ภาษาญี่ปุ่น": "ญี่ปุ่น",
    "chinese": "จีน",
    "mandarin": "จีน",
    "ภาษาจีน": "จีน",
    "korean": "เกาหลี",
    "german": "เยอรมัน",
    "french": "ฝรั่งเศส",
}


def _to_ce(year: int) -> int:
    return year - 543 if year >= 2400 else year


def _normalize_url(url: str | None) -> str | None:
    if not url:
        return None
    cleaned = url.strip()
    if not cleaned:
        return None
    if not cleaned.lower().startswith(("http://", "https://")):
        return "https://" + cleaned
    return cleaned


def _merge_month_intervals(intervals: list[tuple[int, int]]) -> int:
    """Merge overlapping [start_month, end_month] intervals and return total unique months."""
    if not intervals:
        return 0
    sorted_iv = sorted(intervals)
    merged: list[tuple[int, int]] = [sorted_iv[0]]
    for start, end in sorted_iv[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return sum(max(1, e - s) for s, e in merged)


def _extract_experience_summary(
    raw_text: str,
    sections: dict[str, str],
    today: date | None = None,
) -> tuple[int, str, str, bool]:
    """Return (total_months, thai_label, seniority_level, has_job_hopping)."""
    ref = today or date.today()
    now_ym = ref.year * 12 + ref.month

    exp_text = sections.get("experience", "")
    # Do not count education date ranges as work experience
    fulltime_intervals: list[tuple[int, int]] = []
    intern_intervals: list[tuple[int, int]] = []
    short_stints = 0

    lines = exp_text.splitlines() if exp_text else []
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue
        context_window = " ".join(lines[max(0, idx - 1) : min(len(lines), idx + 2)])
        is_intern = bool(_INTERN_LINE_RE.search(context_window))

        matched_any = False
        for m in _DATE_RANGE_FULL_RE.finditer(line):
            m1_str, y1_str, is_pres, m2_str, y2_str = m.groups()
            y1 = _to_ce(int(y1_str))
            if not (1980 <= y1 <= ref.year + 1):
                continue
            m1 = _MONTH_NUM.get((m1_str or "").lower(), 1)
            start_ym = y1 * 12 + m1
            if is_pres:
                end_ym = now_ym
            elif y2_str:
                y2 = _to_ce(int(y2_str))
                if not (y1 <= y2 <= ref.year + 2):
                    continue
                m2 = _MONTH_NUM.get((m2_str or "").lower(), 12 if m1_str is None else m1)
                end_ym = min(now_ym, y2 * 12 + m2)
            else:
                continue
            dur = max(1, end_ym - start_ym)
            if dur > 480:
                continue
            matched_any = True
            if is_intern:
                intern_intervals.append((start_ym, end_ym))
            else:
                fulltime_intervals.append((start_ym, end_ym))
                if not is_pres and 1 <= dur <= 9:
                    short_stints += 1

        if not matched_any:
            for m in _NUMERIC_YM_RANGE_RE.finditer(line):
                m1_str, y1_str, is_pres, m2_str, y2_str = m.groups()
                y1 = _to_ce(int(y1_str))
                if not (1980 <= y1 <= ref.year + 1):
                    continue
                m1 = int(m1_str) if m1_str and 1 <= int(m1_str) <= 12 else 1
                start_ym = y1 * 12 + m1
                if is_pres:
                    end_ym = now_ym
                elif y2_str:
                    y2 = _to_ce(int(y2_str))
                    if not (y1 <= y2 <= ref.year + 2):
                        continue
                    m2 = int(m2_str) if m2_str and 1 <= int(m2_str) <= 12 else 12
                    end_ym = min(now_ym, y2 * 12 + m2)
                else:
                    continue
                dur = max(1, end_ym - start_ym)
                if dur > 480:
                    continue
                if is_intern:
                    intern_intervals.append((start_ym, end_ym))
                else:
                    fulltime_intervals.append((start_ym, end_ym))
                    if not is_pres and 1 <= dur <= 9:
                        short_stints += 1

    ft_months = _merge_month_intervals(fulltime_intervals)
    intern_months = _merge_month_intervals(intern_intervals)

    # Also check explicit summary claim ("5 years of experience" / "ประสบการณ์ 4 ปี")
    explicit_months = 0
    for m in _EXPLICIT_EXP_YEARS_RE.finditer(raw_text):
        val = float(m.group(1) or m.group(2))
        if 0.5 <= val <= 40:
            explicit_months = max(explicit_months, round(val * 12))

    # Avoid miscounting a student/intern project date range as full-time work
    if ft_months == 0 and explicit_months > 0:
        ft_months = explicit_months
    elif explicit_months > ft_months and ft_months > 0 and explicit_months <= ft_months + 24:
        ft_months = explicit_months

    total_months = ft_months if ft_months > 0 else intern_months
    is_student = bool(_STUDENT_HINT_RE.search(raw_text))

    if ft_months >= 12:
        yrs, rem = divmod(ft_months, 12)
        label = f"{yrs} ปี {rem} เดือน" if rem >= 2 else f"{yrs} ปี"
    elif ft_months > 0:
        label = f"{ft_months} เดือน"
    elif intern_months > 0:
        label = f"ฝึกงาน {intern_months} เดือน"
    elif is_student or sections.get("projects"):
        label = "นักศึกษาหรือจบใหม่"
    else:
        label = "ไม่ระบุช่วงเวลา"

    if ft_months >= 60:
        seniority = "ระดับอาวุโส"
    elif ft_months >= 24:
        seniority = "ระดับกลาง"
    elif ft_months >= 6:
        seniority = "ระดับเริ่มต้น"
    else:
        seniority = "นักศึกษาหรือจบใหม่"

    has_job_hopping = short_stints >= 3
    return total_months, label, seniority, has_job_hopping


def _extract_education_summary(raw_text: str, sections: dict[str, str]) -> tuple[str | None, str | None]:
    edu_text = sections.get("education", "")
    search_pool = edu_text if edu_text else raw_text

    gpax_match = _GPAX_RE.search(search_pool) or _GPAX_RE.search(raw_text)
    gpax = _valid_gpax(gpax_match.group(1)) if gpax_match else None

    degree_line: str | None = None
    uni_line: str | None = None
    for raw_line in search_pool.splitlines():
        line = raw_line.strip(" •●-*|")
        if not line or len(line) < 4:
            continue
        if degree_line is None and _DEGREE_LINE_RE.search(line):
            degree_line = line
        elif uni_line is None and _UNI_LINE_RE.search(line):
            uni_line = line
        if degree_line and uni_line:
            break

    parts: list[str] = []
    if degree_line:
        parts.append(degree_line[:90])
    if uni_line and (not degree_line or uni_line.lower() not in degree_line.lower()):
        parts.append(uni_line[:70])

    edu_summary = " · ".join(parts) if parts else None
    return edu_summary, gpax


_FACULTY_RE = re.compile(
    r"คณะ\s*[฀-๿]+|"
    r"(?:faculty|school)\s+of\s+[A-Za-z&' ]+?(?=\s*(?:[,|·(]|$)|\s+(?:at|-|–)\s|\s+[A-Z][\w'.]*(?:\s+[A-Z][\w'.]*)*\s+(?:University|Institute))",
    re.IGNORECASE,
)
_MAJOR_EXTRACT_RE = re.compile(
    r"(?:สาขาวิชา|สาขา|วิชาเอก|major\s+in)\s*[:\-–—]?\s*"
    r"([A-Za-z\u0e00-\u0e7f][A-Za-z0-9\u0e00-\u0e7f\s&/'.+\-]{1,70}?)"
    r"(?=\s*(?:[,|·()\[\]]|\s+(?:มหาวิทยาลัย|สถาบันเทคโนโลยี|สถาบันบัณฑิต|University|Institute|GPAX?|เกรด)|$))",
    re.IGNORECASE,
)


def _extract_major(text: str) -> str | None:
    """Extract major/branch name (e.g. 'สาขาวิชา Computer Engineering' -> 'Computer Engineering')."""
    if not text:
        return None
    cleaned = _YEAR_TOKEN_RE.sub(" ", _GPAX_RE.sub(" ", text))
    for raw_line in cleaned.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        m = _MAJOR_EXTRACT_RE.search(line)
        if m:
            val = m.group(1).strip(" .:-–—,")
            if len(val) >= 2:
                return val[:80]
    return None
_EDU_FRAGMENT_SPLIT_RE = re.compile(r"\s*[|·•●,;()\[\]]\s*|\s+[-–—]\s+")
_YEAR_TOKEN_RE = re.compile(r"(?<!\d)(?:19|20|25)\d{2}(?!\d)")

# University *name* (not just the keyword), so it can be cut out of a line that also holds
# the faculty/major: "Bachelor of Engineering Chulalongkorn University", "วิศวกรรมคอมพิวเตอร์ มหาวิทยาลัยมหิดล"
_CAP_WORD = r"[A-Z][\w'’.&-]*"
_UNI_TAIL_STOP = r"(?:Faculty|School|College|Department|Bachelor|Master|Major|Program|Degree)\b"
_UNIVERSITY_NAME_RE = re.compile(
    r"(?:มหาวิทยาลัย|สถาบันเทคโนโลยี|สถาบันบัณฑิต)[฀-๿]+(?:\s*วิทยาเขต\s*[฀-๿]+)?|"
    rf"(?:(?:{_CAP_WORD})\s+){{0,4}}(?:University|Institute)"
    rf"(?:\s+of(?:\s+(?!{_UNI_TAIL_STOP})(?:of|the|and|&|{_CAP_WORD}))+)?"
    r"(?:\s+International\s+College)?"
)
# Field/degree words that precede a university name but are not part of it
_NOT_UNI_NAME_WORDS = frozenset({
    "bachelor", "master", "doctor", "degree", "major", "faculty", "school", "department",
    "engineering", "science", "sciences", "arts", "business", "administration", "computer",
    "management", "economics", "accounting", "marketing", "law", "medicine", "education",
    "information", "communication", "communications", "finance", "architecture", "nursing",
    "pharmacy", "political", "psychology", "statistics", "mathematics", "physics",
    "chemistry", "biology", "design", "studies", "technology",
})


# Pieces next to a university name that are not a faculty: places, abbreviations ("MUIC"), dates
_NOT_FACULTY_PIECE_RE = re.compile(
    r"^(?:[A-Z]{2,8}|bangkok|thailand|nonthaburi|pathum\s*thani|chiang\s*mai|khon\s*kaen|"
    r"songkhla|hat\s*yai|phitsanulok|salaya|rangsit|ladkrabang|thonburi|"
    r"กรุงเทพ(?:มหานคร|ฯ)?|ประเทศไทย|present|current|ปัจจุบัน)$",
    re.IGNORECASE,
)


def _split_university_name(frag: str) -> tuple[str | None, str]:
    """Cut the university name out of a fragment; return (name, remaining text)."""
    m = _UNIVERSITY_NAME_RE.search(frag)
    if not m:
        return None, frag
    words = m.group(0).split()
    # Drop leading field words ("Engineering Chulalongkorn University" -> "Chulalongkorn University")
    while len(words) > 1 and words[0].lower().strip(".,") in _NOT_UNI_NAME_WORDS and words[1] not in ("University", "Institute"):
        words.pop(0)
    name = " ".join(words)
    start = m.start() + m.group(0).index(name)
    rest = (frag[:start] + " " + frag[start + len(name):]).strip(" ,.-–—")
    return name, re.sub(r"\s+", " ", rest)


# A Thai university name cut by a narrow column: "สถาบันเทคโนโลยีพระจอมเกล้าเจ้าคุณทหาร\nลาดกระบัง"
_TH_UNI_WRAP_RE = re.compile(r"((?:มหาวิทยาลัย|สถาบัน)[\u0e00-\u0e7f]+)[ \t]*\r?\n[ \t]*([\u0e00-\u0e7f]{2,15})[ \t]*(?=\r?\n|$)")
_NOT_UNI_TAIL_RE = re.compile(r"^(?:คณะ|สาขา|ภาค|เกรด|วิทยาเขต|ปริญญา|ประกาศนียบัตร|มัธยม|ระดับ)")


def _rejoin_wrapped_thai_university(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        tail = m.group(2)
        if (
            _NOT_UNI_TAIL_RE.match(tail)
            or _DEGREE_LINE_RE.search(tail)
            or _UNI_LINE_RE.search(tail)
            or tail.rstrip(":") in _THAI_SECTION_WORDS
        ):
            return m.group(0)
        return m.group(1) + tail

    return _TH_UNI_WRAP_RE.sub(repl, text)


# Short Thai headings that can follow an education entry
_THAI_SECTION_WORDS = frozenset({
    "ทักษะ", "ภาษา", "ประสบการณ์", "ประสบการณ์ทำงาน", "ผลงาน", "โครงการ", "กิจกรรม", "รางวัล",
    "ติดต่อ", "ข้อมูลส่วนตัว", "การศึกษา", "ประวัติการศึกษา", "ความสามารถ", "งานอดิเรก", "บุคคลอ้างอิง",
    "ใบรับรอง", "การอบรม", "สรุปประวัติ", "เกี่ยวกับฉัน",
})


def _extract_university_and_faculty(
    raw_text: str, sections: dict[str, str]
) -> tuple[str | None, str | None]:
    """Return (university, faculty) of the first education entry.

    Faculty is the stated "คณะ..." / "Faculty of ..."; without one, the degree line
    (degree + major) is used since it is what the candidate studied.
    """
    edu_text = sections.get("education", "") or raw_text
    # Rejoin wrapped university names across line breaks (e.g. "Naresuan\nUniversity")
    edu_text = re.sub(r"[ \t]*\r?\n[ \t]*(?=(?:University|Institute)\b)", " ", edu_text)
    edu_text = re.sub(r"\b(University|Institute)\s+of[ \t]*\r?\n[ \t]*", r"\1 of ", edu_text)
    edu_text = _rejoin_wrapped_thai_university(edu_text)
    university: str | None = None
    faculty: str | None = None
    degree: str | None = None

    for raw_line in edu_text.splitlines():
        line = raw_line.strip(" •●-*|")
        if len(line) < 3:
            continue
        line = _YEAR_TOKEN_RE.sub(" ", _GPAX_RE.sub(" ", line))
        line_has_university = False
        unplaced: list[str] = []  # pieces of this line that are neither faculty nor university
        for frag in _EDU_FRAGMENT_SPLIT_RE.split(line):
            frag = re.sub(r"\s+", " ", frag).strip(" .:-–—")
            if len(frag) < 3:
                continue
            fac = _FACULTY_RE.search(frag)
            if fac:
                if faculty is None:
                    faculty = fac.group(0).strip()[:80]
                frag = (frag[: fac.start()] + " " + frag[fac.end():]).strip(" ,.-–—")
                if len(frag) < 3:
                    continue
            name, rest = _split_university_name(frag)
            if name:
                line_has_university = True
                if university is None:
                    university = name[:80]
                if len(rest) >= 3 and not _NOT_FACULTY_PIECE_RE.match(rest):
                    unplaced.insert(0, rest)
            elif degree is None and _DEGREE_LINE_RE.search(frag):
                degree = frag[:90]
            elif re.search(r"[A-Za-z฀-๿]{3}", frag) and not _NOT_FACULTY_PIECE_RE.match(frag):
                unplaced.append(frag)
        # Whatever shares the line with the university name is the faculty/major
        if line_has_university and degree is None and unplaced:
            degree = unplaced[0][:90]
        if university and (faculty or degree):
            break

    return university, faculty or degree


_EDU_LEVEL_RANK: dict[str, int] = {
    "ปริญญาเอก": 5,
    "ปริญญาโท": 4,
    "ปริญญาตรี": 3,
    "ปวส. / อนุปริญญา": 2,
    "มัธยมศึกษา / ปวช.": 1,
}

_EDU_LEVEL_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "ปริญญาเอก",
        re.compile(
            r"\b(?:ph\.?\s*d\.?|d\.?\s*eng\.?|doctorate|doctor\s+of)\b|"
            r"ปรัชญาดุษฎีบัณฑิต|ดุษฎีบัณฑิต|ปริญญาเอก|ป\.?\s*เอก",
            re.IGNORECASE,
        ),
    ),
    (
        "ปริญญาโท",
        re.compile(
            r"\b(?:m\.?\s*sc\.?|m\.?\s*eng\.?|m\.?\s*b\.?\s*a\.?|m\.?\s*a\.?|master(?:'?s)?(?:\s+(?:of|in|degree))?)\b|"
            r"มหาบัณฑิต|ปริญญาโท|ป\.?\s*โท",
            re.IGNORECASE,
        ),
    ),
    (
        "ปริญญาตรี",
        re.compile(
            r"\b(?:b\.?\s*sc\.?|b\.?\s*eng\.?|b\.?\s*b\.?\s*a\.?|b\.?\s*a\.?|b\.?\s*com\.?|bachelor(?:'?s)?(?:\s+(?:of|in|degree))?)\b|"
            r"วศ\.?\s*บ\.?|วท\.?\s*บ\.?|บธ\.?\s*บ\.?|ศศ\.?\s*บ\.?|ปริญญาตรี|ป\.?\s*ตรี|"
            r"(?<!มหา)(?<!ดุษฎี)บัณฑิต(?!วิทยาลัย)",
            re.IGNORECASE,
        ),
    ),
    (
        "ปวส. / อนุปริญญา",
        re.compile(
            r"ปวส\.?|อนุปริญญา|\b(?:associate\s+degree|higher\s+vocational|diploma)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "มัธยมศึกษา / ปวช.",
        re.compile(
            r"ปวช\.?|มัธยมศึกษา|ม\.?\s*6|\bhigh\s+school\b",
            re.IGNORECASE,
        ),
    ),
)

_EDU_PERIOD_RE = re.compile(
    r"(?<!\d)((?:19|20|25)\d{2}(?:\s*[-–—]\s*(?:(?:19|20|25)\d{2}|ปัจจุบัน|present|current))?)(?!\d)",
    re.IGNORECASE,
)


def detect_education_level(text: str | None) -> str | None:
    """Detect degree level (ปริญญาเอก / ปริญญาโท / ปริญญาตรี / ปวส. / มัธยมศึกษา)."""
    if not text:
        return None
    for label, pat in _EDU_LEVEL_RULES:
        if pat.search(text):
            return label
    return None


def _extract_education_entries(
    raw_text: str, sections: dict[str, str]
) -> tuple[list[EducationEntry], str | None]:
    """Extract structured education entries (supporting Bachelor + Master + PhD)."""
    edu_text = sections.get("education", "")
    if not edu_text.strip():
        # Fall back to single entry from overall text
        uni, fac = _extract_university_and_faculty(raw_text, sections)
        _, gpax = _extract_education_summary(raw_text, sections)
        lvl = detect_education_level(fac or raw_text)
        maj = _extract_major(edu_text)
        if not (lvl or uni or fac):
            return [], lvl
        return [EducationEntry(level=lvl, university=uni, faculty=fac, major=maj, gpax=gpax)], lvl

    normalized = re.sub(r"[ \t]*\r?\n[ \t]*(?=(?:University|Institute)\b)", " ", edu_text)
    normalized = re.sub(r"\b(University|Institute)\s+of[ \t]*\r?\n[ \t]*", r"\1 of ", normalized)
    raw_lines = [ln.strip(" •●-*|") for ln in normalized.splitlines() if ln.strip(" •●-*|")]

    groups: list[list[str]] = []
    current: list[str] = []
    cur_has_level = False
    cur_has_uni = False

    for ln in raw_lines:
        ln_level = detect_education_level(ln)
        ln_uni = bool(_UNI_LINE_RE.search(ln))
        starts_new = False
        if current:
            if ln_level and cur_has_level:
                starts_new = True
            elif ln_uni and cur_has_uni and not ln_level:
                starts_new = True
        if starts_new:
            groups.append(current)
            current = []
            cur_has_level = False
            cur_has_uni = False
        current.append(ln)
        if ln_level:
            cur_has_level = True
        if ln_uni:
            cur_has_uni = True

    if current:
        groups.append(current)

    entries: list[EducationEntry] = []
    for grp in groups:
        chunk = "\n".join(grp)
        lvl = detect_education_level(chunk)
        uni, fac = _extract_university_and_faculty(chunk, {"education": chunk})
        maj = _extract_major(chunk)
        gpax_m = _GPAX_RE.search(chunk)
        gpax = gpax_m.group(1) if gpax_m else None
        per_m = _EDU_PERIOD_RE.search(chunk)
        period = re.sub(r"\s+", " ", per_m.group(1)).strip() if per_m else None
        if not (lvl or uni or fac):
            continue
        entries.append(
            EducationEntry(
                level=lvl,
                university=uni,
                faculty=fac,
                major=maj,
                period=period,
                gpax=gpax,
            )
        )

    best_level: str | None = None
    best_rank = 0
    for e in entries:
        rank = _EDU_LEVEL_RANK.get(e.level or "", 0)
        if rank > best_rank:
            best_rank = rank
            best_level = e.level
    if best_level is None:
        best_level = detect_education_level(edu_text or raw_text)
    return entries, best_level


def _extract_languages(raw_text: str, sections: dict[str, str]) -> list[str]:
    lang_text = sections.get("languages", "")
    sources = [lang_text] if lang_text else []
    # Also scan lines mentioning Languages / ภาษา / CEFR or test scores
    for line in raw_text.splitlines():
        if re.search(
            r"\b(?:language|languages|toeic|ielts|toefl|jlpt|hsk|cefr|tu-get|cu-tep|native|fluent|intermediate)\b|ภาษา",
            line,
            re.IGNORECASE,
        ) or re.search(
            r"\b(?:thai|english|japanese|chinese|mandarin|korean|german|french)\s*[:\-–—\(]\s*(?:cefr|[abc][12]|native|fluent|proficient|advanced|intermediate|basic|good|fair)",
            line,
            re.IGNORECASE,
        ):
            sources.append(line)
    combined = "\n".join(sources)
    found: list[str] = []
    seen_keys: set[str] = set()

    for m in _LANG_LINE_RE.finditer(combined):
        lang_raw = m.group(1).lower()
        level_raw = (m.group(2) or "").strip()
        if re.fullmatch(r"(?:cefr\s*)?[abc][12]", level_raw, re.IGNORECASE):
            lvl_clean = level_raw.upper()
            if not lvl_clean.startswith("CEFR"):
                lvl_clean = f"CEFR {lvl_clean}"
            level_raw = re.sub(r"\s+", " ", lvl_clean)
        display_lang = _LANG_DISPLAY.get(lang_raw, m.group(1).title())
        key = display_lang.lower()
        if key in seen_keys:
            continue
        seen_keys.add(key)
        found.append(f"{display_lang} ({level_raw})" if level_raw else display_lang)

    for m in _LANG_TEST_RE.finditer(raw_text):
        score_txt = re.sub(r"\s+", " ", m.group(1).upper()).strip()
        if any(score_txt in existing.upper() for existing in found):
            continue
        owner_lang = _test_score_language(score_txt)
        if owner_lang:
            attached = False
            for idx, existing in enumerate(found):
                if existing == owner_lang:
                    found[idx] = f"{owner_lang} ({score_txt})"
                    attached = True
                    break
                if existing.startswith(f"{owner_lang} (") and existing.endswith(")"):
                    found[idx] = f"{existing[:-1]}, {score_txt})"
                    attached = True
                    break
            if attached:
                continue
            found.append(f"{owner_lang} ({score_txt})")
            seen_keys.add(owner_lang.lower())
        elif score_txt not in found:
            found.append(score_txt)

    return found[:5]


def extract_candidate_profile(
    raw_text: str,
    sections: dict[str, str],
    contact: ContactInfo,
    today: date | None = None,
) -> CandidateProfileSummary:
    """Build an HR-ready candidate snapshot (experience, seniority, education, GPAX, languages, links)."""
    exp_months, exp_label, seniority, _ = _extract_experience_summary(raw_text, sections, today=today)
    education, gpax = _extract_education_summary(raw_text, sections)
    university, faculty = _extract_university_and_faculty(raw_text, sections)
    education_entries, education_level = _extract_education_entries(raw_text, sections)
    languages = _extract_languages(raw_text, sections)

    return CandidateProfileSummary(
        experience_months=exp_months,
        experience_label=exp_label,
        seniority_level=seniority,
        education=education,
        education_level=education_level,
        university=university,
        faculty=faculty,
        gpax=gpax,
        education_entries=education_entries,
        languages=languages,
        github_url=_normalize_url(contact.github_url),
        linkedin_url=_normalize_url(contact.linkedin_url),
        portfolio_urls=[u for u in (_normalize_url(p) for p in contact.portfolio_urls) if u][:3],
    )


def _aliases_for_skill(skill: str, category: str) -> tuple[str, ...]:
    taxonomy = HARD_SKILL_ALIASES if category == "hard_skill" else SOFT_SKILL_ALIASES
    if skill in taxonomy:
        return taxonomy[skill]
    low = skill.lower()
    for canonical, aliases in taxonomy.items():
        if canonical.lower() == low or low in aliases:
            return aliases
    return (low,)


def _line_contains_alias(line_lower: str, alias: str) -> bool:
    if alias in ("c#", "c++", ".net") or any("\u0e00" <= ch <= "\u0e7f" for ch in alias):
        return alias in line_lower
    return bool(re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", line_lower))


def extract_skill_evidence(
    raw_text: str,
    sections: dict[str, str],
    matched_hard: list[str],
    matched_soft: list[str],
) -> list[SkillEvidenceItem]:
    """Find actual resume lines proving how the candidate used each matched skill.

    Prioritizes experience/projects sentences over bare skills-section listings.
    """
    exp_lines = [
        ln.strip(" •●-*")
        for key in ("experience", "projects", "summary")
        for ln in sections.get(key, "").splitlines()
        if len(ln.strip()) >= 12
    ]
    all_lines = [ln.strip(" •●-*") for ln in raw_text.splitlines() if len(ln.strip()) >= 6]

    evidence: list[SkillEvidenceItem] = []
    for category, skill_list in (("hard_skill", matched_hard), ("soft_skill", matched_soft)):
        for skill in skill_list:
            aliases = _aliases_for_skill(skill, category)
            snippets: list[str] = []
            for pool in (exp_lines, all_lines):
                for ln in pool:
                    low = ln.lower()
                    if any(_line_contains_alias(low, a) for a in aliases):
                        clipped = ln if len(ln) <= 180 else ln[:177].rstrip() + "..."
                        if clipped not in snippets:
                            snippets.append(clipped)
                        if len(snippets) >= 2:
                            break
                if snippets:
                    break
            if snippets:
                evidence.append(
                    SkillEvidenceItem(
                        skill=skill,
                        category=category,  # type: ignore[arg-type]
                        snippets=snippets,
                    )
                )
    return evidence


def _generate_interview_questions(
    job_title: str,
    must_missing: list[str],
    nice_missing: list[str],
    must_matched: list[str],
    matched_hard: list[str],
    bullets: list[str],
    profile: CandidateProfileSummary,
) -> list[InterviewQuestion]:
    """Generate 4-5 specific, immediately usable Thai interview questions for HR / Hiring Manager."""
    questions: list[InterviewQuestion] = []
    role_name = job_title.strip() or "ตำแหน่งนี้"

    # 1. Probe critical Must-Have skill gaps first
    for skill in must_missing[:2]:
        questions.append(
            InterviewQuestion(
                tag="ตรวจทักษะที่ขาด",
                topic=skill,
                question=f"ในตำแหน่ง {role_name} ต้องใช้งาน {skill} เป็นหลัก แต่ยังไม่พบในเรซูเม่ คุณเคยมีประสบการณ์หรือทดลองใช้งาน {skill} หรือเครื่องมือใกล้เคียงมาก่อนไหมครับ?",
                hint=f"ฟังว่ามีพื้นฐานใกล้เคียงและสามารถเรียนรู้ {skill} ได้เร็วแค่ไหนใน 2–4 สัปดาห์แรก",
            )
        )

    # 2. Verify quantified impact or concrete project bullets
    quantified_bullet = next((b for b in bullets if METRIC_RE.search(b)), None)
    if quantified_bullet:
        snippet = quantified_bullet[:110].rstrip(".")
        questions.append(
            InterviewQuestion(
                tag="พิสูจน์ผลงานจริง",
                topic="ผลงานที่วัดผลได้",
                question=f"จากผลงานที่ระบุว่า \"{snippet}\" อยากให้เล่าปัญหาเริ่มต้น วิธีที่คุณลงมือแก้เอง และวิธีวัดผลลัพธ์ตัวเลขดังกล่าวครับ?",
                hint="แยกให้ชัดว่าส่วนไหนผู้สมัครลงมือทำเอง vs ส่วนที่ทำร่วมกับทีม",
            )
        )
    elif bullets:
        snippet = bullets[0][:110].rstrip(".")
        questions.append(
            InterviewQuestion(
                tag="พิสูจน์ผลงานจริง",
                topic="ประสบการณ์โปรเจกต์",
                question=f"จากโปรเจกต์หรืองาน \"{snippet}\" อุปสรรคทางเทคนิคที่ยากที่สุดที่เจอคืออะไร และคุณตัดสินใจแก้อย่างไร?",
                hint="ดูวิธีคิดวิเคราะห์การแก้ปัญหาและความเข้าใจเชิงลึกในงานที่เขียนไว้",
            )
        )

    # 3. Deep-dive into core matched technical skills
    core_matched = must_matched or matched_hard
    if core_matched:
        top_skills = ", ".join(core_matched[:3])
        questions.append(
            InterviewQuestion(
                tag="เจาะลึกทักษะหลัก",
                topic=top_skills,
                question=f"เห็นว่าคุณมีประสบการณ์ด้าน {top_skills} — ถ้าต้องออกแบบระบบหรือฟีเจอร์ใหม่ตั้งแต่ศูนย์สำหรับ {role_name} จะวางโครงสร้างและดูแลคุณภาพงานอย่างไร?",
                hint="ตรวจสอบว่าเคยใช้งานจริงในระบบจริงหรือเพียงระดับพื้นฐานจากบทเรียน",
            )
        )

    # 4. Probe nice-to-have gap or GitHub/seniority fit
    if len(questions) < 4 and nice_missing:
        gap_list = ", ".join(nice_missing[:2])
        questions.append(
            InterviewQuestion(
                tag="ทักษะเสริม",
                topic=gap_list,
                question=f"ทีมมีการใช้งาน {gap_list} ด้วย คุณคุ้นเคยกับเครื่องมือกลุ่มนี้มากน้อยแค่ไหน หรือเคยใช้ตัวอื่นที่ทดแทนกันได้ไหม?",
                hint="ประเมินความยืดหยุ่นและความเร็วในการปรับตัวเข้ากับเครื่องมือของทีม",
            )
        )

    # 5. Readiness / collaboration question tailored to seniority
    if len(questions) < 5:
        if profile.experience_months < 12:
            questions.append(
                InterviewQuestion(
                    tag="ความพร้อมและการทำงานร่วมกัน",
                    topic="การเริ่มต้นงานจริง",
                    question="เวลาเจอโจทย์ใหม่ที่ไม่เคยทำมาก่อน ปกติคุณมีวิธีศึกษา แก้ปัญหา และสื่อสารขอคำแนะนำจากรุ่นพี่ในทีมอย่างไร?",
                    hint="ดูความพร้อมในการเรียนรู้ การสื่อสาร และการเปิดรับคำแนะนำ",
                )
            )
        else:
            questions.append(
                InterviewQuestion(
                    tag="ความพร้อมและการทำงานร่วมกัน",
                    topic="การทำงานร่วมกับทีม",
                    question="เล่าเหตุการณ์ที่คุณต้องประสานงานข้ามทีมหรือเห็นต่างเรื่องแนวทางแก้ไขงาน คุณจัดการอย่างไรให้ทีมเดินต่อได้?",
                    hint="ประเมินวุฒิภาวะ การสื่อสาร และความรับผิดชอบต่อเป้าหมายร่วม",
                )
            )

    return questions[:5]


def build_hr_decision(
    *,
    raw_text: str,
    sections: dict[str, str],
    bullets: list[str],
    contact: ContactInfo,
    profile: CandidateProfileSummary,
    job_title: str,
    gap: SkillGapResult | None,
    must_have_skills: list[str],
    nice_to_have_skills: list[str],
    min_experience_years: float,
    overall_score: int,
    ats_score: int,
) -> HrDecision:
    """Synthesize a crisp, 10-second HR screening decision with evidence, flags, and questions."""
    matched_hard = gap.matched_hard_skills if gap else []
    missing_hard = gap.missing_hard_skills if gap else []
    matched_soft = gap.matched_soft_skills if gap else []
    missing_soft = gap.missing_soft_skills if gap else []

    matched_all_lower = {s.lower() for s in matched_hard + matched_soft}
    missing_all_lower = {s.lower() for s in missing_hard + missing_soft}

    must_set_lower = {s.lower() for s in must_have_skills}
    nice_set_lower = {s.lower() for s in nice_to_have_skills}

    # Partition hard skills into Must-Have vs Nice-to-Have
    must_matched: list[str] = []
    must_missing: list[str] = []
    nice_matched: list[str] = []
    nice_missing: list[str] = []

    if must_have_skills:
        for s in dict.fromkeys(must_have_skills):
            if s.lower() in matched_all_lower:
                must_matched.append(s)
            else:
                must_missing.append(s)
        # Everything else in required hard skills (or explicit nice_to_have) goes to Nice-to-Have
        explicit_nice = list(dict.fromkeys(nice_to_have_skills))
        other_hard = [
            s for s in matched_hard + missing_hard
            if s.lower() not in must_set_lower and s.lower() not in nice_set_lower
        ]
        for s in dict.fromkeys([*explicit_nice, *other_hard]):
            if s.lower() in matched_all_lower:
                nice_matched.append(s)
            elif s.lower() in missing_all_lower or s in explicit_nice:
                nice_missing.append(s)
    else:
        # Backward compatibility when user hasn't marked Must-Have separately: treat all hard skills as primary
        must_matched = list(matched_hard)
        must_missing = list(missing_hard)

    # Bonus skills: extra canonical skills found in resume outside criteria
    criteria_lower = {
        s.lower()
        for s in [*matched_hard, *missing_hard, *matched_soft, *missing_soft, *must_have_skills, *nice_to_have_skills]
    }
    all_resume_skills = extract_all_resume_skills(raw_text)
    bonus_skills = [
        s for s in all_resume_skills
        if s.lower() not in criteria_lower and s in HARD_SKILL_ALIASES
    ][:8]

    # Skill evidence snippets
    evidence = extract_skill_evidence(raw_text, sections, matched_hard, matched_soft)

    # Evaluate HR Verdict
    must_total = len(must_matched) + len(must_missing)
    must_ratio = (len(must_matched) / must_total) if must_total > 0 else 1.0
    exp_years = profile.experience_months / 12.0
    exp_shortfall = min_experience_years > 0 and (exp_years + 0.25) < min_experience_years

    if must_total > 0:
        if must_ratio >= 0.75 and overall_score >= 70 and not exp_shortfall:
            verdict: HrVerdict = "strong_match"
            verdict_label = "แนะนำสัมภาษณ์"
        elif must_ratio >= 0.50 and overall_score >= 50:
            verdict = "consider"
            verdict_label = "น่าสนใจ"
        else:
            verdict = "not_recommended"
            verdict_label = "ยังไม่ตรงเกณฑ์"
    else:
        if overall_score >= 75:
            verdict = "strong_match"
            verdict_label = "แนะนำสัมภาษณ์"
        elif overall_score >= 55:
            verdict = "consider"
            verdict_label = "น่าสนใจ"
        else:
            verdict = "not_recommended"
            verdict_label = "ยังไม่ตรงเกณฑ์"

    # Build 1-sentence plain Thai HR summary
    summary_parts: list[str] = []
    if must_total > 0:
        summary_parts.append(f"ตรงทักษะหลัก {len(must_matched)}/{must_total} รายการ")
    if must_missing:
        summary_parts.append(f"ยังขาด {', '.join(must_missing[:3])}")
    if exp_shortfall:
        summary_parts.append(f"ประสบการณ์ {profile.experience_label} ต่ำกว่าเกณฑ์ {min_experience_years:g} ปี")
    if profile.experience_label and profile.experience_label != "ไม่ระบุช่วงเวลา" and not exp_shortfall:
        summary_parts.append(f"ประสบการณ์ {profile.experience_label}")
    if bonus_skills:
        summary_parts.append(f"มีทักษะเพิ่มเติม {', '.join(bonus_skills[:3])}")
    summary = " · ".join(summary_parts) if summary_parts else "ประเมินข้อมูลเบื้องต้นครบถ้วนแล้ว"

    # Build HR Strengths & Red Flags
    strengths: list[str] = []
    red_flags: list[str] = []

    if must_total > 0 and len(must_matched) == must_total:
        strengths.append(f"ตรงทักษะหลักที่ต้องมีครบทั้งหมด {must_total}/{must_total} รายการ")
    elif must_matched:
        strengths.append(f"มีทักษะหลักที่ต้องการ {len(must_matched)} รายการ ได้แก่ {', '.join(must_matched[:5])}")

    if nice_matched:
        strengths.append(f"มีทักษะเสริมตรงเพิ่มอีก {len(nice_matched)} รายการ ได้แก่ {', '.join(nice_matched[:4])}")
    if bonus_skills:
        strengths.append(f"มีทักษะเฉพาะทางเพิ่มเติม ได้แก่ {', '.join(bonus_skills[:5])}")
    if profile.github_url or profile.portfolio_urls:
        strengths.append("แนบลิงก์ผลงานออนไลน์ สามารถเปิดตรวจสอบผลงานจริงได้ทันที")
    if profile.gpax:
        try:
            if float(profile.gpax) >= 3.25:
                strengths.append(f"ผลการเรียนโดดเด่น เกรดเฉลี่ย {profile.gpax}")
        except ValueError:
            pass
    quant_count = sum(1 for b in bullets if METRIC_RE.search(b))
    if quant_count > 0:
        strengths.append(f"อธิบายผลงานพร้อมตัวเลขวัดผลชัดเจน {quant_count} หัวข้อ")

    if must_missing:
        red_flags.append(f"ยังขาดทักษะหลัก {len(must_missing)} รายการ ได้แก่ {', '.join(must_missing[:5])}")
    if exp_shortfall:
        red_flags.append(
            f"ประสบการณ์ทำงานที่ระบุ {profile.experience_label} น้อยกว่าเกณฑ์ขั้นต่ำ {min_experience_years:g} ปี"
        )
    _, _, _, has_hopping = _extract_experience_summary(raw_text, sections)
    if has_hopping:
        red_flags.append("พบประวัติการเปลี่ยนงานระยะสั้นไม่ถึง 9 เดือนหลายครั้ง ควรถามเหตุผลประกอบ")
    if not contact.email or not contact.phone:
        red_flags.append("ข้อมูลติดต่ออีเมลหรือเบอร์โทรศัพท์ไม่ครบถ้วน")
    if ats_score < 50:
        red_flags.append("โครงสร้างเอกสารอาจอ่านได้ไม่สมบูรณ์ แนะนำเปิดดูไฟล์ต้นฉบับควบคู่")

    if not strengths:
        strengths.append("มีข้อมูลประวัติพื้นฐานครบถ้วน พร้อมใช้พิจารณาเบื้องต้น")

    interview_questions = _generate_interview_questions(
        job_title=job_title,
        must_missing=must_missing,
        nice_missing=nice_missing,
        must_matched=must_matched,
        matched_hard=matched_hard,
        bullets=bullets,
        profile=profile,
    )

    return HrDecision(
        verdict=verdict,
        verdict_label=verdict_label,
        summary=summary,
        must_have_matched=must_matched,
        must_have_missing=must_missing,
        nice_to_have_matched=nice_matched,
        nice_to_have_missing=nice_missing,
        bonus_skills=bonus_skills,
        strengths=strengths[:5],
        red_flags=red_flags[:5],
        skill_evidence=evidence,
        interview_questions=interview_questions,
    )
