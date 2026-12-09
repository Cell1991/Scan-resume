"""Text normalization, contact extraction, bilingual (EN/TH) section segmentation,
and bullet point extraction for resume analysis.
"""

import re
import unicodedata
from typing import Literal

from app.schemas.scan import ContactInfo

ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\ufeff]")
EMAIL_RE = re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")
PHONE_CANDIDATE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)\d{3,4}[\s.-]?\d{3,4}(?!\d)"
)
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
        "employment history",
        "work history",
        "relevant experience",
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


def extract_candidate_name(text: str) -> str | None:
    """Heuristically extract the candidate's name from the top header lines."""
    for raw_line in text.split("\n")[:8]:
        line = raw_line.strip()
        if not line:
            continue
        if _match_heading(line) is not None or line.rstrip(":").strip().lower() in NON_NAME_LINES:
            continue
        if (
            "@" in line
            or "http" in line.lower()
            or "linkedin.com" in line.lower()
            or "github.com" in line.lower()
        ):
            continue
        digits = sum(1 for ch in line if ch.isdigit())
        if digits >= 4:
            continue
        # Strip trailing pipe/bullet metadata if name + title share first line
        candidate = re.split(r"\s*[|•●]\s*", line)[0].strip()
        words = candidate.split()
        if 2 <= len(candidate) <= 60 and 1 <= len(words) <= 5:
            return candidate
    return None


def extract_contact_info(text: str) -> ContactInfo:
    """Extract candidate name, email, phone, LinkedIn, GitHub, and portfolio URLs."""
    candidate_name = extract_candidate_name(text)
    email_match = EMAIL_RE.search(text)
    email = email_match.group(0) if email_match else None

    phone: str | None = None
    for match in PHONE_CANDIDATE_RE.finditer(text):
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

    return ContactInfo(
        candidate_name=candidate_name,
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
