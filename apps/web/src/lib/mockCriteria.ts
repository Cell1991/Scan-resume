export interface ScanCriteria {
  jobTitle: string;
  hardSkills: string[];
  softSkills: string[];
  /** Subset of hardSkills marked as Must-Have (dealbreaker) for HR decisioning. */
  mustHaveSkills: string[];
  /** Optional minimum years of work experience (0 = no minimum). */
  minExperienceYears: number;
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
  mustHaveSkills: ["React", "TypeScript", "HTML/CSS", "Git"],
  softSkills: ["Teamwork", "Communication", "Problem Solving", "Agile / Scrum"],
  minExperienceYears: 0,
};

/** Turn criteria into the job_description text the API matches against. */
export function criteriaToJobDescription(c: ScanCriteria): string {
  return [...c.hardSkills, ...c.softSkills].join(", ");
}

/** Split hardSkills cleanly into Must-Have and Nice-to-Have arrays. */
export function splitMustAndNice(c: ScanCriteria): {
  mustHave: string[];
  niceToHave: string[];
} {
  const mustSet = new Set(c.mustHaveSkills.map((s) => s.toLowerCase()));
  const mustHave = c.hardSkills.filter((s) => mustSet.has(s.toLowerCase()));
  const niceToHave = c.hardSkills.filter((s) => !mustSet.has(s.toLowerCase()));
  return { mustHave, niceToHave };
}
