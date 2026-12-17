"""Extract the fields HR copies into a job application form (Thai + English resumes).

Everything here is read from what the resume actually states: labeled personal fields
("เพศ: ชาย  สัญชาติ: ไทย"), the address, availability, and work history split into
entries. Nothing is guessed from names, photos or honorifics, and none of these values
feed the candidate score.
"""

from __future__ import annotations

import re

from app.schemas.scan import (
    ApplicationFormData,
    FormAddress,
    WorkHistoryEntry,
)
from app.services.scoring.hr_analyzer import (
    _DATE_RANGE_FULL_RE,
    _MONTH_NUM,
    _NUMERIC_YM_RANGE_RE,
    _to_ce,
)
from app.services.extraction.section_parser import (
    BULLET_PREFIX_RE,
    JOB_TITLE_RE,
    _match_heading,
    extract_date_of_birth,
)

_MAX_WORK_ENTRIES = 8
_MAX_RESPONSIBILITIES = 4

# Sections that never hold personal/availability fields (avoids picking labels out of job bullets)
_NON_PERSONAL_SECTIONS = frozenset({"experience", "projects", "education", "skills", "certifications", "awards"})

# --- Labeled personal fields --------------------------------------------------------------
# (field, pattern, needs_colon). Order matters: longer/more specific labels first, because the
# alternation is tried left to right at each position ("สถานภาพทางทหาร" before "สถานภาพ").
# Fields starting with "_" are stoppers: they only end the previous field's value.
_LABEL_SPECS: list[tuple[str, str, bool]] = [
    ("military_status", r"สถาน(?:ภาพ|ะ)\s*(?:ทาง|ด้าน)\s*(?:การ)?ทหาร|ภาระ\s*(?:ทาง|ด้าน)?\s*(?:การ)?ทหาร|(?:การ)?เกณฑ์\s*ทหาร", False),
    ("military_status", r"military\s*(?:status|service|obligation)", True),
    ("marital_status", r"สถาน(?:ภาพ|ะ)\s*(?:การ)?สมรส|สถานภาพ", False),
    ("marital_status", r"marital\s*status|civil\s*status", True),
    ("gender", r"เพศ", False),
    ("gender", r"gender|sex", True),
    ("_stop", r"เชื้อชาติ", False),
    ("nationality", r"สัญชาติ", False),
    ("nationality", r"nationality|citizenship", True),
    ("religion", r"ศาสนา", False),
    ("religion", r"religion", True),
    ("address", r"ที่อยู่\s*(?:ปัจจุบัน|ตามทะเบียนบ้าน|ตามบัตรประชาชน|ที่ติดต่อได้|สำหรับติดต่อ|ติดต่อ)?", False),
    ("address", r"(?:current\s+|home\s+|permanent\s+|mailing\s+|contact\s+)?address", True),
    ("line_id", r"line\s*id|ไลน์\s*(?:ไอดี)?|line", True),
    ("expected_salary", r"(?:อัตรา\s*)?เงินเดือน\s*ที่\s*(?:ต้องการ|คาดหวัง|คาดหวังไว้)|เงินเดือน", False),
    ("expected_salary", r"expected\s+salary|salary\s+expectations?|desired\s+salary|expected\s+compensation", True),
    ("available_start", r"(?:วันที่\s*)?(?:สามารถ\s*)?เริ่ม\s*(?:ทำ)?งาน\s*ได้(?:\s*(?:วันที่|ภายใน|ทันที))?|พร้อม\s*เริ่ม\s*(?:ทำ)?งาน", False),
    ("available_start", r"availability|available\s+(?:from|to\s+start|start(?:\s+date)?)|start(?:ing)?\s+date|notice\s+period", True),
    ("desired_position", r"ตำแหน่ง\s*(?:งาน)?\s*ที่\s*(?:สนใจ|ต้องการ|สมัคร)", False),
    ("desired_position", r"(?:desired|applied)\s+position|position\s+(?:applied(?:\s+for)?|desired|of\s+interest)|applying\s+for", True),
    # Stoppers that commonly share a line with the fields above
    ("_stop", r"ชื่อ\s*[-–]?\s*(?:นาม)?สกุล|ชื่อเล่น|ชื่อจริง|อายุ|วัน\s*/?\s*เดือน\s*/?\s*ปี\s*เกิด|วันเกิด|เกิดวันที่|ส่วนสูง|น้ำหนัก|เบอร์\s*(?:โทร(?:ศัพท์)?)?|โทรศัพท์|มือถือ|อีเมล์?", False),
    ("_stop", r"full\s*name|nick\s*name|name|age|date\s+of\s+birth|d\.?o\.?b\.?|birth\s*date|height|weight|race|e-?mail|tel|phone|mobile|website|linkedin|github|portfolio", True),
]

# Thai labels may be followed directly by their value ("เพศชาย", "เพศ ชาย"); English labels need a colon
_TH_LABEL_LEAD = r"(?<![^\s|•●,;:(（])"
_EN_LABEL_LEAD = r"(?<![A-Za-z])"
_LABEL_RE = re.compile(
    "|".join(
        f"({_EN_LABEL_LEAD}(?:{pat})\\s*[:：]\\s*)" if needs_colon
        else f"({_TH_LABEL_LEAD}(?:{pat})\\s*[:：=\\-–—]?\\s*)"
        for _field, pat, needs_colon in _LABEL_SPECS
    ),
    re.IGNORECASE,
)
_VALUE_CUT_RE = re.compile(r"\s*[|•●;]\s*")

_POSTAL_RE = re.compile(r"(?<!\d)([1-9]\d{4})(?!\d)")
_ADDRESS_HINT_RE = re.compile(
    r"\d|ถนน|ถ\.|ซอย|ซ\.|หมู่|ม\.|ตำบล|ต\.|แขวง|อำเภอ|อ\.|เขต|จังหวัด|จ\.|กรุงเทพ|หมู่บ้าน|คอนโด|อาคาร|"
    r"\b(?:road|rd|street|st|soi|moo|village|district|sub-?district|province|bangkok|thailand|condo|building|tower)\b",
    re.IGNORECASE,
)
_TH_SUBDISTRICT_RE = re.compile(r"(?:ตำบล|แขวง|(?<![฀-๿])ต\.)\s*([฀-๿]+)")
_TH_DISTRICT_RE = re.compile(r"(?:อำเภอ|เขต|(?<![฀-๿])อ\.)\s*([฀-๿]+)")
_TH_PROVINCE_RE = re.compile(r"(?:จังหวัด|(?<![฀-๿])จ\.)\s*([฀-๿]+)")
_BANGKOK_RE = re.compile(r"กรุงเทพ(?:มหานคร|ฯ)?|\bbangkok\b", re.IGNORECASE)
_EN_ADMIN_WORD_RE = re.compile(r"\b(?:sub-?district|district|province|khet|khwaeng|amphoe|tambon|changwat)\b\.?", re.IGNORECASE)


def _clean_value(raw: str, limit: int = 80) -> str | None:
    value = _VALUE_CUT_RE.split(raw, maxsplit=1)[0]
    value = re.sub(r"\s+", " ", value).strip(" \t:：,.-–—()[]")
    if not value:
        return None
    return value[:limit]


def _personal_lines(raw_text: str, sections: dict[str, str]) -> list[str]:
    chunks = [text for key, text in sections.items() if key not in _NON_PERSONAL_SECTIONS]
    source = "\n".join(chunks) if chunks else raw_text
    return [ln.strip() for ln in source.split("\n") if ln.strip()]


def _collect_labeled_fields(lines: list[str]) -> dict[str, str]:
    """Return the first value found for each labeled field. Address may continue on later lines."""
    found: dict[str, str] = {}
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        matches = list(_LABEL_RE.finditer(line))
        for pos, m in enumerate(matches):
            field = _LABEL_SPECS[m.lastindex - 1][0]
            end = matches[pos + 1].start() if pos + 1 < len(matches) else len(line)
            raw_value = line[m.end():end]
            used_next_line = False
            # Table layouts put the label alone on one line and the value on the next
            if not raw_value.strip() and len(matches) == 1 and idx + 1 < len(lines):
                nxt = lines[idx + 1]
                if not _LABEL_RE.search(nxt) and _match_heading(nxt) is None:
                    raw_value = nxt
                    used_next_line = True
            if field.startswith("_") or field in found:
                continue

            if field == "address":
                value = _clean_value(raw_value, limit=250)
                if value is None:
                    continue
                # Thai labels have no colon requirement: insist the value really looks like an address
                if not _ADDRESS_HINT_RE.search(value):
                    continue
                # Continue a wrapped address until the postal code shows up (at most 2 more lines)
                look = idx + (2 if used_next_line else 1)
                extra = 0
                while not _POSTAL_RE.search(value) and look < len(lines) and extra < 2:
                    nxt = lines[look]
                    if _LABEL_RE.search(nxt) or _match_heading(nxt) is not None or not _ADDRESS_HINT_RE.search(nxt):
                        break
                    value = f"{value} {nxt.strip()}"[:250]
                    look += 1
                    extra += 1
                found[field] = value
            else:
                value = _clean_value(raw_value)
                if value:
                    found[field] = value
        idx += 1
    return found


def _unlabeled_address(raw_text: str) -> str | None:
    """Header lines often hold an unlabeled address next to phone/email: '99/1 ... Bangkok 10110 | 081-...'."""
    for raw_line in raw_text.split("\n")[:25]:
        for segment in _VALUE_CUT_RE.split(raw_line):
            seg = segment.strip()
            if not seg or "@" in seg or len(seg) > 200:
                continue
            postal = _POSTAL_RE.search(seg)
            if not postal:
                continue
            # Must carry address words besides the number (rules out years, IDs, phone fragments)
            without_digits = _POSTAL_RE.sub("", seg)
            if _ADDRESS_HINT_RE.search(re.sub(r"\d", "", without_digits)):
                return seg.strip(" ,.")
    return None


def parse_address(full: str) -> FormAddress:
    address = FormAddress(full=full)
    postal = _POSTAL_RE.findall(full)
    if postal:
        address.postal_code = postal[-1]

    if re.search(r"[฀-๿]", full):
        m = _TH_SUBDISTRICT_RE.search(full)
        if m:
            address.subdistrict = m.group(1)
        m = _TH_DISTRICT_RE.search(full)
        if m:
            address.district = m.group(1)
        m = _TH_PROVINCE_RE.search(full)
        if m:
            address.province = m.group(1)
        elif _BANGKOK_RE.search(full):
            address.province = "กรุงเทพมหานคร"
        if address.province and address.province.startswith("กรุงเทพ"):
            address.province = "กรุงเทพมหานคร"
        # House no./soi/road: the address minus the parts that have their own fields
        street = full
        for rx in (_TH_SUBDISTRICT_RE, _TH_DISTRICT_RE, _TH_PROVINCE_RE, _BANGKOK_RE, _POSTAL_RE):
            street = rx.sub(" ", street)
        address.street = _tidy_street(street.replace("ประเทศไทย", " "))
        return address

    # English: '..., Khlong Toei, Bangkok 10110' -> district = part before province
    parts = [p.strip() for p in re.split(r",", _POSTAL_RE.sub("", full)) if p.strip()]
    parts = [p for p in parts if p.lower() != "thailand"]
    used = 0
    if parts:
        province = _EN_ADMIN_WORD_RE.sub("", parts[-1]).strip(" .")
        if province and not re.search(r"\d", province):
            address.province = province
            used = 1
            if len(parts) >= 3:
                district = _EN_ADMIN_WORD_RE.sub("", parts[-2]).strip(" .")
                if district and not re.search(r"\d", district):
                    address.district = district
                    used = 2
    address.street = _tidy_street(", ".join(parts[: len(parts) - used]))
    return address


def _tidy_street(text: str) -> str | None:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*,\s*(?:,\s*)+", ", ", text)
    return text.strip(" ,.-–—") or None


# --- Normalizers for labeled values -----------------------------------------------------------
_MILITARY_HINT_RE = re.compile(r"ทหาร|ร\.?\s*ด\.?|รด\b|military|rotc|reserve", re.IGNORECASE)


def _normalize_gender(value: str) -> str:
    token = value.split()[0].lower().strip(".")
    if token in ("ชาย", "male", "m", "man"):
        return "ชาย"
    if token in ("หญิง", "female", "f", "woman"):
        return "หญิง"
    return value


def _normalize_nationality(value: str) -> str:
    return "ไทย" if value.split()[0].lower() in ("ไทย", "thai") else value


def _normalize_religion(value: str) -> str:
    low = value.lower()
    for keys, label in (
        (("พุทธ", "buddh"), "พุทธ"),
        (("คริสต์", "christ", "catholic", "protestant"), "คริสต์"),
        (("อิสลาม", "islam", "muslim"), "อิสลาม"),
        (("ฮินดู", "hindu"), "ฮินดู"),
    ):
        if any(k in low for k in keys):
            return label
    return value


def _normalize_marital(value: str) -> str:
    low = value.lower()
    for keys, label in (
        (("โสด", "single"), "โสด"),
        (("หย่า", "divorc", "separated"), "หย่าร้าง"),
        (("หม้าย", "widow"), "หม้าย"),
        (("สมรส", "แต่งงาน", "married"), "สมรส"),
    ):
        if any(k in low for k in keys):
            return label
    return value


def _normalize_military(value: str) -> str:
    low = value.lower()
    if re.search(r"ร\.?\s*ด\.?|รด\b|นักศึกษาวิชาทหาร|rotc|reserve\s+officer", low):
        return "ได้รับการยกเว้น (เรียน ร.ด.)"
    if re.search(r"ผ่าน(?:การ)?(?:เกณฑ์|รับราชการ)|ปลดประจำการ|completed|served|discharged", low):
        return "ผ่านการเกณฑ์ทหารแล้ว"
    if re.search(r"ยกเว้น|exempt", low):
        return "ได้รับการยกเว้น"
    return value


# --- Work history -------------------------------------------------------------------------
_COMPANY_STRONG_RE = re.compile(
    r"\b(?:co\.|ltd\.?|inc\.?|corp\.?|corporation|limited|llc|plc|pte)(?![A-Za-z])|บริษัท|จำกัด|มหาชน|ธนาคาร|หจก\.?|ห้างหุ้นส่วน",
    re.IGNORECASE,
)
_COMPANY_WEAK_RE = re.compile(
    r"\b(?:company|group|bank|holdings?|technolog(?:y|ies)|solutions|systems|studio|agency|labs?|consulting|"
    r"international|enterprises?|partners|university|hospital|foundation|hotel|restaurant)\b|"
    r"โรงพยาบาล|มหาวิทยาลัย|สำนักงาน|กระทรวง|กรม|การไฟฟ้า|การประปา|ร้าน|โรงแรม|สตูดิโอ|มูลนิธิ|สหกรณ์",
    re.IGNORECASE,
)
_POSITION_EXTRA_RE = re.compile(
    r"\b(?:trainee|assistant|accountant|sales|marketing|representative|associate|supervisor|teacher|nurse|"
    r"cashier|clerk|technician|staff|head|president|founder|owner|freelancer?|writer|editor|admin|"
    r"recruiter|auditor|operator|agent|planner|researcher|lecturer)\b|"
    r"ตำแหน่ง|นัก[฀-๿]+|เจ้าหน้าที่|ผู้จัดการ|ผู้ช่วย|พนักงาน|วิศวกร|โปรแกรมเมอร์|หัวหน้า|ผู้อำนวยการ|"
    r"เลขานุการ|ที่ปรึกษา|ฝึกงาน|ครู|อาจารย์|พยาบาล|แคชเชียร์|ช่าง|ผู้ประสานงาน|ผู้ดูแล",
    re.IGNORECASE,
)
_LOCATION_ONLY_RE = re.compile(
    r"^(?:bangkok|thailand|remote|hybrid|on-?site|กรุงเทพ(?:มหานคร|ฯ)?|ประเทศไทย|[A-Za-z ]+,\s*thailand)$",
    re.IGNORECASE,
)
_POSITION_LABEL_RE = re.compile(r"^(?:ตำแหน่ง(?:งาน)?|position|role|job\s*title|title)\s*[:：]\s*", re.IGNORECASE)
_COMPANY_LABEL_RE = re.compile(r"^(?:บริษัท|company|employer|organi[sz]ation|องค์กร|หน่วยงาน|สถานที่ทำงาน)\s*[:：]\s*", re.IGNORECASE)
_FRAGMENT_SPLIT_RE = re.compile(
    r"\s*[|•●]\s*|\s+[-–—]\s+|\s+@\s+|\s+at\s+|,\s+(?!(?:ltd|inc|limited|llc|plc|co\b|corp|จำกัด))",
    re.IGNORECASE,
)


def _format_ym(month: int | None, year: int) -> str:
    return f"{month:02d}/{year}" if month else str(year)


def _find_range(line: str) -> tuple[str, str, tuple[int, int]] | None:
    """Return (start, end, span) for the first date range in a line, years in ค.ศ."""
    m = _DATE_RANGE_FULL_RE.search(line)
    if m:
        m1_str, y1_str, is_pres, m2_str, y2_str = m.groups()
        start = _format_ym(_MONTH_NUM.get((m1_str or "").lower()), _to_ce(int(y1_str)))
        if is_pres:
            end = "ปัจจุบัน"
        elif y2_str:
            end = _format_ym(_MONTH_NUM.get((m2_str or "").lower()), _to_ce(int(y2_str)))
        else:
            return None
        return start, end, m.span()

    m = _NUMERIC_YM_RANGE_RE.search(line)
    if m:
        m1, y1, is_pres, m2, y2 = m.groups()
        month1 = int(m1) if m1 and 1 <= int(m1) <= 12 else None
        start = _format_ym(month1, _to_ce(int(y1)))
        if is_pres:
            end = "ปัจจุบัน"
        elif y2:
            month2 = int(m2) if m2 and 1 <= int(m2) <= 12 else None
            end = _format_ym(month2, _to_ce(int(y2)))
        else:
            return None
        return start, end, m.span()
    return None


def _looks_like_header(line: str) -> bool:
    return len(line) <= 90 and not line.rstrip().endswith((".", "。"))


def _assign_header(entry: WorkHistoryEntry, text: str) -> None:
    text = re.sub(r"[(\[（]\s*[)\]）]", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" |•●,:-–—()")
    if not text:
        return
    if _POSITION_LABEL_RE.match(text):
        if entry.position is None:
            entry.position = _POSITION_LABEL_RE.sub("", text)[:90]
        return
    if _COMPANY_LABEL_RE.match(text):
        if entry.company is None:
            entry.company = _COMPANY_LABEL_RE.sub("", text)[:90]
        return

    unknown: list[str] = []
    for frag in _FRAGMENT_SPLIT_RE.split(text):
        frag = frag.strip(" |•●,:-–—()")
        if len(frag) < 2 or _LOCATION_ONLY_RE.match(frag):
            continue
        if _COMPANY_STRONG_RE.search(frag):
            if entry.company is None:
                entry.company = frag[:90]
        elif JOB_TITLE_RE.search(frag) or _POSITION_EXTRA_RE.search(frag):
            if entry.position is None:
                entry.position = frag[:90]
        elif _COMPANY_WEAK_RE.search(frag):
            if entry.company is None:
                entry.company = frag[:90]
        else:
            unknown.append(frag[:90])

    # Unclassified fragments: "Title | Company" is the most common order
    for frag in unknown:
        if entry.position is None:
            entry.position = frag
        elif entry.company is None:
            entry.company = frag


def extract_work_history(sections: dict[str, str]) -> list[WorkHistoryEntry]:
    lines = [ln.strip() for ln in sections.get("experience", "").split("\n") if ln.strip()]
    entries: list[WorkHistoryEntry] = []
    current: WorkHistoryEntry | None = None
    pending: list[str] = []  # plain lines since the last entry: the next entry's company/title
    lines_since_range = 0

    for line in lines:
        bullet = BULLET_PREFIX_RE.match(line)
        rng = None if bullet else _find_range(line)

        if rng:
            start, end, (s, e) = rng
            current = WorkHistoryEntry(start=start, end=end)
            for header in [*pending[-2:], line[:s] + " " + line[e:]]:
                _assign_header(current, header)
            entries.append(current)
            pending = []
            lines_since_range = 0
            continue

        lines_since_range += 1
        if bullet:
            if current is not None and len(current.responsibilities) < _MAX_RESPONSIBILITIES:
                current.responsibilities.append(bullet.group(1).strip()[:200])
            pending = []
            continue

        if (
            current is not None
            and lines_since_range <= 2
            and not current.responsibilities
            and (current.company is None or current.position is None)
            and _looks_like_header(line)
        ):
            _assign_header(current, line)
        elif _looks_like_header(line):
            pending.append(line)
        elif current is not None and len(current.responsibilities) < _MAX_RESPONSIBILITIES:
            current.responsibilities.append(line[:200])

    return [e for e in entries if e.company or e.position][:_MAX_WORK_ENTRIES]


# --- Public entry point -------------------------------------------------------------------
def extract_application_form(
    raw_text: str,
    sections: dict[str, str],
) -> ApplicationFormData:
    # Normalize decomposed Thai Sara Am (nikhahit + sara aa) from PDF text layers
    raw_text = raw_text.replace("\u0e4d\u0e32", "\u0e33")
    fields = _collect_labeled_fields(_personal_lines(raw_text, sections))

    # Some resumes put military status under "สถานภาพ"
    marital = fields.get("marital_status")
    if marital and "military_status" not in fields and _MILITARY_HINT_RE.search(marital):
        fields["military_status"] = fields.pop("marital_status")

    address_text = fields.get("address") or _unlabeled_address(raw_text)
    line_id = fields.get("line_id")
    if line_id:
        token = re.match(r"@?[A-Za-z0-9._-]{2,40}", line_id)
        line_id = token.group(0) if token else None

    def norm(key: str, fn) -> str | None:
        value = fields.get(key)
        return fn(value) if value else None

    if address_text:
        address_text = re.sub(r"^(?:ที่|ที\S)\s*อยู่\s*[:：]\s*", "", address_text).strip()
    salary_val = fields.get("expected_salary")
    if salary_val:
        salary_val = re.sub(
            r"^(?:ที่|ที\S)\s*(?:คาดหวัง|ต้องการ)\s*[:：]\s*", "", salary_val
        ).strip()

    return ApplicationFormData(
        date_of_birth=extract_date_of_birth(raw_text),
        gender=norm("gender", _normalize_gender),
        nationality=norm("nationality", _normalize_nationality),
        religion=norm("religion", _normalize_religion),
        marital_status=norm("marital_status", _normalize_marital),
        military_status=norm("military_status", _normalize_military),
        line_id=line_id,
        address=parse_address(address_text) if address_text else None,
        desired_position=fields.get("desired_position"),
        expected_salary=salary_val,
        available_start=fields.get("available_start"),
        work_history=extract_work_history(sections),
    )


def fill_address_street(form: ApplicationFormData | None) -> None:
    """Reports saved before FormAddress.street existed: derive it from the full address."""
    addr = form.address if form else None
    if addr is not None and "street" not in addr.model_fields_set:
        addr.street = parse_address(addr.full).street
