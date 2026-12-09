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
