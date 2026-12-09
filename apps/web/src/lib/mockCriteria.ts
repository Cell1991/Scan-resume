// MOCK: placeholder criteria until the "ตั้งค่าเกณฑ์" page exists.
// Skill names must match the API's canonical names (apps/api ats_scorer.py)
// or they won't be detected.

export interface ScanCriteria {
  jobTitle: string;
  hardSkills: string[];
  softSkills: string[];
}

export const MOCK_CRITERIA: ScanCriteria = {
  jobTitle: "Frontend Developer",
  hardSkills: [
    "React",
    "TypeScript",
    "JavaScript",
    "Next.js",
    "HTML/CSS",
    "Tailwind CSS",
    "REST API",
    "Git",
  ],
  softSkills: ["Teamwork", "Communication", "Problem Solving", "Agile / Scrum"],
};

/** Turn criteria into the job_description text the API matches against. */
export function criteriaToJobDescription(c: ScanCriteria): string {
  return [...c.hardSkills, ...c.softSkills].join(", ");
}
