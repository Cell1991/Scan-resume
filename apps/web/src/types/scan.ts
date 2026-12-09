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

export interface ScanReport {
  score: number;
  atsPassed: boolean;
  metrics: ScanMetric[];
  info: ScanInfoRow[];
  matched: string[] | null;
  missing: string[] | null;
  tips: ScanTip[];
}
