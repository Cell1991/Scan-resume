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

export interface ScanReport {
  score: number;
  atsPassed: boolean;
  metrics: ScanMetric[];
  info: ScanInfoRow[];
  matched: string[] | null;
  missing: string[] | null;
  tips: ScanTip[];
  hardSkills?: SkillGroupBreakdown | null;
  softSkills?: SkillGroupBreakdown | null;
  keywordComparison?: KeywordComparisonItem[] | null;
  extractedText?: string | null;
  ocrEngine?: string | null;
  ocrConfidence?: number | null;
}

export interface ScanHistorySummary {
  id: string;
  candidate_name: string;
  email: string;
  job_title: string;
  filename: string;
  score: number;
  atsPassed: boolean;
  created_at: string;
}

export interface ScanHistoryDetail extends ScanHistorySummary {
  report: ScanReport;
}
