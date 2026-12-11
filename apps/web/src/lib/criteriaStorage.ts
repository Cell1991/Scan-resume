import { MOCK_CRITERIA, type ScanCriteria } from "@/lib/mockCriteria";

const PROFILES_KEY = "scan_resume_criteria_profiles_v2";
const ACTIVE_ID_KEY = "scan_resume_active_profile_id_v2";

export interface CriteriaProfile extends ScanCriteria {
  id: string;
}

export const DEFAULT_PROFILES: CriteriaProfile[] = [
  {
    id: "frontend-developer",
    ...MOCK_CRITERIA,
  },
  {
    id: "backend-developer",
    jobTitle: "Backend Developer",
    hardSkills: ["Python", "FastAPI", "PostgreSQL", "SQL", "Docker", "REST API", "Git"],
    mustHaveSkills: ["Python", "SQL", "REST API", "Git"],
    softSkills: ["Problem Solving", "Communication", "Teamwork", "Ownership"],
    minExperienceYears: 0,
  },
  {
    id: "fullstack-developer",
    jobTitle: "Full-Stack Developer",
    hardSkills: ["TypeScript", "React", "Next.js", "Node.js", "PostgreSQL", "Docker", "Git"],
    mustHaveSkills: ["TypeScript", "React", "PostgreSQL", "Git"],
    softSkills: ["Teamwork", "Communication", "Problem Solving", "Agile / Scrum"],
    minExperienceYears: 0,
  },
  {
    id: "data-analyst",
    jobTitle: "Data Analyst",
    hardSkills: ["SQL", "Python", "Excel", "Power BI", "Tableau", "Data Analysis"],
    mustHaveSkills: ["SQL", "Python", "Data Analysis"],
    softSkills: ["Analytical Thinking", "Communication", "Presentation", "Problem Solving"],
    minExperienceYears: 0,
  },
];

function defaultMustHaveFor(hardSkills: string[]): string[] {
  return hardSkills.slice(0, Math.min(4, hardSkills.length));
}

export function loadProfiles(): CriteriaProfile[] {
  if (typeof window === "undefined") return DEFAULT_PROFILES;
  try {
    const raw = window.localStorage.getItem(PROFILES_KEY);
    if (!raw) return DEFAULT_PROFILES;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed) || parsed.length === 0) return DEFAULT_PROFILES;
    return parsed.map((item, idx) => {
      const hardSkills: string[] = Array.isArray(item?.hardSkills) ? item.hardSkills : [];
      const softSkills: string[] = Array.isArray(item?.softSkills) ? item.softSkills : [];
      const rawMust = Array.isArray(item?.mustHaveSkills)
        ? item.mustHaveSkills.filter((s: unknown) => typeof s === "string")
        : defaultMustHaveFor(hardSkills);
      // Keep only mustHaveSkills that still exist in hardSkills
      const hardSet = new Set(hardSkills.map((s) => s.toLowerCase()));
      const mustHaveSkills = rawMust.filter((s: string) => hardSet.has(s.toLowerCase()));
      return {
        id: typeof item?.id === "string" && item.id ? item.id : `custom-${idx}`,
        jobTitle:
          typeof item?.jobTitle === "string" && item.jobTitle.trim()
            ? item.jobTitle
            : "ตำแหน่งใหม่",
        hardSkills,
        softSkills,
        mustHaveSkills,
        minExperienceYears:
          typeof item?.minExperienceYears === "number" && item.minExperienceYears >= 0
            ? item.minExperienceYears
            : 0,
      };
    });
  } catch {
    return DEFAULT_PROFILES;
  }
}

export function saveProfiles(profiles: CriteriaProfile[]): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(PROFILES_KEY, JSON.stringify(profiles));
}

export function loadActiveProfileId(profiles: CriteriaProfile[]): string {
  if (typeof window === "undefined") return profiles[0]?.id ?? DEFAULT_PROFILES[0].id;
  const savedId = window.localStorage.getItem(ACTIVE_ID_KEY);
  if (savedId && profiles.some((p) => p.id === savedId)) return savedId;
  return profiles[0]?.id ?? DEFAULT_PROFILES[0].id;
}

export function saveActiveProfileId(id: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACTIVE_ID_KEY, id);
}

export function loadActiveCriteria(): {
  profiles: CriteriaProfile[];
  activeProfile: CriteriaProfile;
} {
  const profiles = loadProfiles();
  const activeId = loadActiveProfileId(profiles);
  const activeProfile = profiles.find((p) => p.id === activeId) ?? profiles[0];
  return { profiles, activeProfile };
}

export function resetAllProfiles(): {
  profiles: CriteriaProfile[];
  activeProfile: CriteriaProfile;
} {
  const fresh = DEFAULT_PROFILES.map((p) => ({
    ...p,
    hardSkills: [...p.hardSkills],
    softSkills: [...p.softSkills],
    mustHaveSkills: [...p.mustHaveSkills],
    minExperienceYears: p.minExperienceYears,
  }));
  saveProfiles(fresh);
  saveActiveProfileId(fresh[0].id);
  return { profiles: fresh, activeProfile: fresh[0] };
}
