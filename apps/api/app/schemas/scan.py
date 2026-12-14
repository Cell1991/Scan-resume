from typing import Literal
from pydantic import BaseModel, Field


Severity = Literal["critical", "warning", "info"]
HrVerdict = Literal["strong_match", "consider", "not_recommended"]
CandidateStatus = Literal["new", "shortlisted", "interview", "rejected"]


class AtsIssue(BaseModel):
    code: str
    severity: Severity
    message: str
    recommendation: str


class ContactInfo(BaseModel):
    candidate_name: str | None = None
    age: int | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_urls: list[str] = Field(default_factory=list)


class DocumentMetadata(BaseModel):
    filename: str
    file_type: Literal["pdf", "docx", "image"]
    file_size_bytes: int
    page_count: int
    word_count: int
    char_count: int
    bullet_count: int
    detected_language: Literal["en", "th", "mixed", "unknown"]
    fonts: list[str] = Field(default_factory=list)
    # "text": native text layer only · "ocr": every page OCR'd · "mixed": some pages OCR'd
    # "none": no readable text and OCR unavailable or found nothing
    text_source: Literal["text", "ocr", "mixed", "none"] = "text"
    ocr_page_count: int = 0
    ocr_engine: str | None = None
    ocr_confidence: float | None = None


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
    ocr_applied: bool = False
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


class KeywordComparisonItem(BaseModel):
    keyword: str
    category: Literal["hard_skill", "soft_skill", "keyword"]
    jd_count: int = Field(ge=0)
    resume_count: int = Field(ge=0)
    status: Literal["matched", "partial", "missing"]


class SkillGroupBreakdown(BaseModel):
    matched: list[str]
    missing: list[str]


class SkillGapResult(BaseModel):
    match_score: float
    grade: Literal["A", "B", "C", "D", "F"]
    ats_passed: bool
    matched_hard_skills: list[str]
    missing_hard_skills: list[str]
    matched_soft_skills: list[str]
    missing_soft_skills: list[str]
    keyword_comparison: list[KeywordComparisonItem] = Field(default_factory=list)
    total_jd_keywords: int = 0
    matched_jd_keywords: int = 0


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


class EducationEntry(BaseModel):
    level: str | None = None
    university: str | None = None
    faculty: str | None = None
    period: str | None = None
    gpax: str | None = None


class CandidateProfileSummary(BaseModel):
    experience_months: int = 0
    experience_label: str = "ไม่ระบุช่วงเวลา"
    seniority_level: str = "นักศึกษา / จบใหม่"
    education: str | None = None
    education_level: str | None = None
    university: str | None = None
    faculty: str | None = None  # stated faculty, else degree + major
    gpax: str | None = None
    education_entries: list[EducationEntry] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    github_url: str | None = None
    linkedin_url: str | None = None
    portfolio_urls: list[str] = Field(default_factory=list)


class SkillEvidenceItem(BaseModel):
    skill: str
    category: Literal["hard_skill", "soft_skill"]
    snippets: list[str] = Field(default_factory=list)


class InterviewQuestion(BaseModel):
    tag: str
    topic: str
    question: str
    hint: str


class HrDecision(BaseModel):
    verdict: HrVerdict
    verdict_label: str
    summary: str
    must_have_matched: list[str] = Field(default_factory=list)
    must_have_missing: list[str] = Field(default_factory=list)
    nice_to_have_matched: list[str] = Field(default_factory=list)
    nice_to_have_missing: list[str] = Field(default_factory=list)
    bonus_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    skill_evidence: list[SkillEvidenceItem] = Field(default_factory=list)
    interview_questions: list[InterviewQuestion] = Field(default_factory=list)


class FormAddress(BaseModel):
    full: str
    street: str | None = None  # house no. / soi / road: full minus the fields below
    subdistrict: str | None = None
    district: str | None = None
    province: str | None = None
    postal_code: str | None = None


class WorkHistoryEntry(BaseModel):
    company: str | None = None
    position: str | None = None
    start: str | None = None  # "MM/YYYY" or "YYYY" (ค.ศ.)
    end: str | None = None  # "MM/YYYY", "YYYY" or "ปัจจุบัน"
    responsibilities: list[str] = Field(default_factory=list)


class ApplicationFormData(BaseModel):
    photo: str | None = None  # JPEG data URL of the candidate's portrait
    """Fields an HR officer copies into a job application form.

    Only values written in the resume are returned; nothing is inferred. Sensitive personal
    fields (gender, religion, marital/military status) are never used for scoring.
    """

    date_of_birth: str | None = None  # "YYYY-MM-DD" or "YYYY" (ค.ศ.)
    gender: str | None = None
    nationality: str | None = None
    religion: str | None = None
    marital_status: str | None = None
    military_status: str | None = None

    line_id: str | None = None
    address: FormAddress | None = None

    desired_position: str | None = None
    expected_salary: str | None = None
    available_start: str | None = None

    work_history: list[WorkHistoryEntry] = Field(default_factory=list)


class ScanReport(BaseModel):
    """Unified response contract matching apps/web ScanResults.tsx."""

    score: int = Field(ge=0, le=100)
    atsPassed: bool
    metrics: list[ScanMetric]
    info: list[ScanInfoRow]
    matched: list[str] | None = None
    missing: list[str] | None = None
    tips: list[ScanTip]

    # Extended Phase 2+3 fields: Hard/Soft separation + Word-by-Word + Grade + Critique
    grade: Literal["A", "B", "C", "D", "F"] | None = None
    hardSkills: SkillGroupBreakdown | None = None
    softSkills: SkillGroupBreakdown | None = None
    keywordComparison: list[KeywordComparisonItem] | None = None
    critique: CritiqueResult | None = None

    # HR Decision Cockpit fields (optional for backward compatibility with older records)
    candidateProfile: CandidateProfileSummary | None = None
    hrDecision: HrDecision | None = None

    # Structured data for filling job application forms (optional for older records)
    applicationForm: ApplicationFormData | None = None

    # Full extracted document text & OCR diagnostics (optional for backward compatibility)
    extractedText: str | None = None
    ocrEngine: str | None = None
    ocrConfidence: float | None = None

    # Score source transparency (real UAT AI score vs local custom criteria score)
    scoreSource: Literal["uat_ai", "local"] = "local"
    uatScorePending: bool = False
    uatScoreDetails: dict[str, float] = Field(default_factory=dict)
    uatTotalScore: float | None = None
    uatFullScore: float | None = None


class BatchScanItem(BaseModel):
    rank: int | None = None
    filename: str
    job_title: str = ""
    candidate_name: str = ""
    age: int | None = None
    email: str = ""
    score: int = 0
    verdict: HrVerdict | None = None
    verdict_label: str = ""
    must_have_matched: int = 0
    must_have_total: int = 0
    experience_label: str = ""
    error: str | None = None
    report: ScanReport | None = None


class BatchScanResponse(BaseModel):
    job_title: str
    total_files: int
    succeeded: int
    failed: int
    strong_match_count: int
    consider_count: int
    items: list[BatchScanItem]


class SkillsCatalogResponse(BaseModel):
    hard_skills: list[str]
    soft_skills: list[str]


class RescoreRequest(BaseModel):
    resume_text: str
    job_title: str = ""
    job_description: str = ""
    required_hard_skills: list[str] = Field(default_factory=list)
    required_soft_skills: list[str] = Field(default_factory=list)


class ReevaluateRequest(BaseModel):
    report: ScanReport
    job_title: str = ""
    job_description: str = ""
    required_hard_skills: list[str] = Field(default_factory=list)
    required_soft_skills: list[str] = Field(default_factory=list)
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    min_experience_years: float = 0.0


class RescoreResponse(BaseModel):
    score: int = Field(ge=0, le=100)
    grade: Literal["A", "B", "C", "D", "F"]
    ats_passed: bool
    bullet_impact_score: int = Field(ge=0, le=100)
    hardSkills: SkillGroupBreakdown
    softSkills: SkillGroupBreakdown
    keywordComparison: list[KeywordComparisonItem]


class JdExtractRequest(BaseModel):
    url: str


class JdExtractResponse(BaseModel):
    url: str
    title: str
    raw_text: str
    extracted_hard_skills: list[str]
    extracted_soft_skills: list[str]


class SaveScanRequest(BaseModel):
    candidate_name: str = ""
    email: str = ""
    job_title: str = ""
    filename: str = ""
    status: CandidateStatus = "new"
    notes: str = ""
    report: ScanReport


class UpdateScanStatusRequest(BaseModel):
    status: CandidateStatus | None = None
    notes: str | None = None


class ScanHistorySummary(BaseModel):
    id: str
    candidate_name: str
    email: str
    job_title: str
    filename: str
    score: int = Field(ge=0, le=100)
    atsPassed: bool
    status: CandidateStatus = "new"
    notes: str = ""
    created_at: str


class ScanHistoryDetail(ScanHistorySummary):
    report: ScanReport


class JdTextExtractRequest(BaseModel):
    text: str


class JdEntityDetail(BaseModel):
    entity: str
    entity_description: list[str] = Field(default_factory=list)
    weight: int = 3


class JdTextExtractResponse(BaseModel):
    source: Literal["uat_ai", "local"] = "local"
    position: str = ""
    extracted_hard_skills: list[str] = Field(default_factory=list)
    must_have_skills: list[str] = Field(default_factory=list)
    extracted_soft_skills: list[str] = Field(default_factory=list)
    min_experience_years: float = 0.0
    details: list[JdEntityDetail] = Field(default_factory=list)


class RecommendJobsRequest(BaseModel):
    resume_text: str
    limit: int = Field(default=4, ge=1, le=10)
    exclude_title: str = ""
    ats_score: int | None = Field(default=None, ge=0, le=100)


class RecommendedJobItem(BaseModel):
    job_id: str = ""
    position: str
    final_score: float = 0.0
    total_score: float = 0.0
    full_score: float = 0.0
    score_details: dict[str, float] = Field(default_factory=dict)
    matched_preview: str = ""
    must_summary: str = ""


class RecommendJobsResponse(BaseModel):
    available: bool = True
    source: Literal["local_fast", "uat_ai_cached", "uat_ai_live"] = "local_fast"
    uat_pending: bool = False
    total_catalog_jobs: int = 0
    items: list[RecommendedJobItem] = Field(default_factory=list)


class CompanyCriteriaProfile(BaseModel):
    id: str
    uatJobId: str = ""
    jobTitle: str
    category: str = "อื่นๆ"
    hardSkills: list[str] = Field(default_factory=list)
    mustHaveSkills: list[str] = Field(default_factory=list)
    softSkills: list[str] = Field(default_factory=list)
    minExperienceYears: float = 0.0
    categories: list[str] = Field(default_factory=list)
    source: str = "uat"
    isCustom: bool = False


class CompanyCriteriaUpsertRequest(BaseModel):
    id: str | None = None
    jobTitle: str
    category: str = ""
    hardSkills: list[str] = Field(default_factory=list)
    mustHaveSkills: list[str] = Field(default_factory=list)
    softSkills: list[str] = Field(default_factory=list)
    minExperienceYears: float = 0.0


class CompanyCriteriaListResponse(BaseModel):
    count: int
    uat_raw_total: int = 0
    last_synced_at: str | None = None
    profiles: list[CompanyCriteriaProfile] = Field(default_factory=list)


class CompanyCatalogSyncResponse(BaseModel):
    synced_unique_jobs: int
    total_catalog_jobs: int
    uat_raw_total: int
    last_synced_at: str
