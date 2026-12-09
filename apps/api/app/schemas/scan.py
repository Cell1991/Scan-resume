from typing import Literal
from pydantic import BaseModel, Field


Severity = Literal["critical", "warning", "info"]


class AtsIssue(BaseModel):
    code: str
    severity: Severity
    message: str
    recommendation: str


class ContactInfo(BaseModel):
    candidate_name: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_urls: list[str] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    filename: str
    file_type: Literal["pdf", "docx"]
    file_size_bytes: int
    page_count: int
    word_count: int
    char_count: int
    bullet_count: int
    detected_language: Literal["en", "th", "mixed", "unknown"]
    fonts: list[str] = Field(default_factory=list)


class AtsLayoutCheck(BaseModel):
    # Backward-compatible baseline fields
    is_ats_friendly: bool
    page_count: int
    warnings: list[str] = Field(default_factory=list)

    # Phase 1 detailed audit fields
    ats_readability_score: int = Field(ge=0, le=100)
    is_scanned_pdf: bool = False
    has_multi_column: bool = False
    has_tables: bool = False
    has_images: bool = False
    has_header_footer_contact: bool = False
    has_broken_encoding: bool = False
    issues: list[AtsIssue] = Field(default_factory=list)


class ParsedResume(BaseModel):
    # Backward-compatible baseline fields
    raw_text: str
    ats_check: AtsLayoutCheck

    # Phase 1 structured outputs
    metadata: DocumentMetadata
    contact: ContactInfo
    sections: dict[str, str] = Field(default_factory=dict)
    detected_headings: list[str] = Field(default_factory=list)
    missing_standard_sections: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class MatchRequest(BaseModel):
    resume_text: str
    job_description: str


class SkillGapResult(BaseModel):
    match_score: float
    grade: Literal["A", "B", "C", "D", "F"]
    ats_passed: bool
    matched_hard_skills: list[str]
    missing_hard_skills: list[str]
    matched_soft_skills: list[str]
    missing_soft_skills: list[str]


class ActionVerbSuggestion(BaseModel):
    original: str
    suggestion: str


class CritiqueResult(BaseModel):
    weak_action_verbs: list[ActionVerbSuggestion]
    quantification_tips: list[str]
    hr_strengths: list[str]
    hr_weaknesses: list[str]


TipLevel = Literal["important", "fix", "suggest"]


class ScanMetric(BaseModel):
    label: str
    value: int = Field(ge=0, le=100)


class ScanInfoRow(BaseModel):
    label: str
    value: str


class ScanTip(BaseModel):
    level: TipLevel
    title: str
    body: str


class ScanReport(BaseModel):
    """Unified response contract matching apps/web ScanResults.tsx."""

    score: int = Field(ge=0, le=100)
    atsPassed: bool
    metrics: list[ScanMetric]
    info: list[ScanInfoRow]
    matched: list[str] | None = None
    missing: list[str] | None = None
    tips: list[ScanTip]
