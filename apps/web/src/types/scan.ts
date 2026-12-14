export interface AtsLayoutCheck {
  is_ats_friendly: boolean;
  page_count: number;
  warnings: string[];
}

export interface ParsedResume {
  raw_text: string;
  ats_check: AtsLayoutCheck;
}

export interface SkillGapResult {
  match_score: number;
  grade: "A" | "B" | "C" | "D" | "F";
  ats_passed: boolean;
  matched_hard_skills: string[];
  missing_hard_skills: string[];
  matched_soft_skills: string[];
  missing_soft_skills: string[];
}

export interface CritiqueResult {
  weak_action_verbs: { original: string; suggestion: string }[];
  quantification_tips: string[];
  hr_strengths: string[];
  hr_weaknesses: string[];
}

export type TipLevel = "important" | "fix" | "suggest";
export type HrVerdict = "strong_match" | "consider" | "not_recommended";
export type CandidateStatus = "new" | "shortlisted" | "interview" | "rejected";

export interface ScanMetric {
  label: string;
  value: number;
}

export interface ScanInfoRow {
  label: string;
  value: string;
}

export interface ScanTip {
  level: TipLevel;
  title: string;
  body: string;
}

export interface SkillGroupBreakdown {
  matched: string[];
  missing: string[];
}

export interface KeywordComparisonItem {
  keyword: string;
  category: "hard_skill" | "soft_skill" | "keyword";
  jd_count: number;
  resume_count: number;
  status: "matched" | "partial" | "missing";
}

export interface EducationEntry {
  level: string | null;
  university: string | null;
  faculty: string | null;
  period: string | null;
  gpax: string | null;
}

export interface CandidateProfileSummary {
  experience_months: number;
  experience_label: string;
  seniority_level: string;
  education: string | null;
  education_level?: string | null;
  /** Absent on scans saved before the university/faculty split. */
  university?: string | null;
  /** Stated faculty, else degree + major. */
  faculty?: string | null;
  gpax: string | null;
  education_entries?: EducationEntry[];
  languages: string[];
  github_url: string | null;
  linkedin_url: string | null;
  portfolio_urls: string[];
}

export interface SkillEvidenceItem {
  skill: string;
  category: "hard_skill" | "soft_skill";
  snippets: string[];
}

export interface InterviewQuestion {
  tag: string;
  topic: string;
  question: string;
  hint: string;
}

export interface HrDecision {
  verdict: HrVerdict;
  verdict_label: string;
  summary: string;
  must_have_matched: string[];
  must_have_missing: string[];
  nice_to_have_matched: string[];
  nice_to_have_missing: string[];
  bonus_skills: string[];
  strengths: string[];
  red_flags: string[];
  skill_evidence: SkillEvidenceItem[];
  interview_questions: InterviewQuestion[];
}

export interface FormAddress {
  full: string;
  /** House no. / soi / road; absent on scans saved before it existed. */
  street?: string | null;
  subdistrict: string | null;
  district: string | null;
  province: string | null;
  postal_code: string | null;
}

export interface WorkHistoryEntry {
  company: string | null;
  position: string | null;
  start: string | null;
  end: string | null;
  responsibilities: string[];
}

/** Values stated in the resume, for copying into a job application form. Never used for scoring. */
export interface ApplicationFormData {
  /** Candidate photo as a data URL, once OCR can extract it from the resume. */
  photo?: string | null;
  date_of_birth: string | null;
  gender: string | null;
  nationality: string | null;
  religion: string | null;
  marital_status: string | null;
  military_status: string | null;
  line_id: string | null;
  address: FormAddress | null;
  desired_position: string | null;
  expected_salary: string | null;
  available_start: string | null;
  work_history: WorkHistoryEntry[];
}

export interface ScanReport {
  score: number;
  atsPassed: boolean;
  metrics: ScanMetric[];
  info: ScanInfoRow[];
  matched: string[] | null;
  missing: string[] | null;
  tips: ScanTip[];
  grade?: "A" | "B" | "C" | "D" | "F" | null;
  hardSkills?: SkillGroupBreakdown | null;
  softSkills?: SkillGroupBreakdown | null;
  keywordComparison?: KeywordComparisonItem[] | null;
  critique?: CritiqueResult | null;
  candidateProfile?: CandidateProfileSummary | null;
  hrDecision?: HrDecision | null;
  applicationForm?: ApplicationFormData | null;
  extractedText?: string | null;
  ocrEngine?: string | null;
  ocrConfidence?: number | null;
  scoreSource?: "uat_ai" | "local";
  uatScorePending?: boolean;
  uatScoreDetails?: Record<string, number>;
  uatTotalScore?: number | null;
  uatFullScore?: number | null;
}

export interface BatchScanItem {
  rank: number | null;
  filename: string;
  job_title?: string;
  candidate_name: string;
  age: number | null;
  email: string;
  score: number;
  verdict: HrVerdict | null;
  verdict_label: string;
  must_have_matched: number;
  must_have_total: number;
  experience_label: string;
  error: string | null;
  report: ScanReport | null;
}

export interface BatchScanResponse {
  job_title: string;
  total_files: number;
  succeeded: number;
  failed: number;
  strong_match_count: number;
  consider_count: number;
  items: BatchScanItem[];
}

export interface ScanHistorySummary {
  id: string;
  candidate_name: string;
  email: string;
  job_title: string;
  filename: string;
  score: number;
  atsPassed: boolean;
  status: CandidateStatus;
  notes: string;
  created_at: string;
}

export interface ScanHistoryDetail extends ScanHistorySummary {
  report: ScanReport;
}

export interface JdTextExtractResponse {
  source: "uat_ai" | "local";
  position: string;
  extracted_hard_skills: string[];
  must_have_skills: string[];
  extracted_soft_skills: string[];
  min_experience_years: number;
}

export interface RecommendedJobItem {
  job_id: string;
  position: string;
  final_score: number;
  total_score: number;
  full_score: number;
  score_details: Record<string, number>;
  matched_preview?: string;
  must_summary?: string;
}

export interface RecommendJobsResponse {
  available: boolean;
  source?: "local_fast" | "uat_ai_cached" | "uat_ai_live";
  uat_pending?: boolean;
  total_catalog_jobs: number;
  items: RecommendedJobItem[];
}

export interface CompanyCriteriaProfileApi {
  id: string;
  uatJobId: string;
  jobTitle: string;
  category: string;
  hardSkills: string[];
  mustHaveSkills: string[];
  softSkills: string[];
  minExperienceYears: number;
  categories: string[];
  source: "uat" | "custom";
  isCustom: boolean;
}

export interface CompanyCriteriaListResponse {
  count: number;
  uat_raw_total: number;
  last_synced_at: string | null;
  profiles: CompanyCriteriaProfileApi[];
}

export interface CompanyCatalogSyncResponse {
  synced_unique_jobs: number;
  total_catalog_jobs: number;
  uat_raw_total: number;
  last_synced_at: string;
}

export interface CompanyCriteriaUpsertPayload {
  id?: string;
  jobTitle: string;
  category?: string;
  hardSkills: string[];
  mustHaveSkills: string[];
  softSkills: string[];
  minExperienceYears: number;
}
