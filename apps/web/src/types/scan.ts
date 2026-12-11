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

export interface CandidateProfileSummary {
  experience_months: number;
  experience_label: string;
  seniority_level: string;
  education: string | null;
  gpax: string | null;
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
  extractedText?: string | null;
  ocrEngine?: string | null;
  ocrConfidence?: number | null;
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
