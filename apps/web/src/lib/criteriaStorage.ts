import { fetchCompanyCriteria } from "@/lib/api";

const LEGACY_PROFILES_KEY = "scan_resume_criteria_profiles_v2";
const LEGACY_ACTIVE_ID_KEY = "scan_resume_active_profile_id_v2";
const LEGACY_PROFILES_V3_KEY = "scan_resume_company_profiles_v3";
const PROFILES_KEY = "scan_resume_company_profiles_v4";
const META_KEY = "scan_resume_company_profiles_meta_v4";
const ACTIVE_ID_KEY = "scan_resume_active_profile_id_v3";

export const JOB_CATEGORY_ORDER: readonly string[] = [
  "ไอทีและพัฒนาซอฟต์แวร์",
  "งานขายและพัฒนาธุรกิจ",
  "การตลาดและคอนเทนต์",
  "บัญชีและการเงิน",
  "บริหาร ธุรการ และ HR",
  "วิศวกรรม ช่าง และผลิต",
  "บริการลูกค้าและ Call Center",
  "ออกแบบและสร้างสรรค์",
  "การแพทย์และสุขภาพ",
  "อื่นๆ",
];

export const JOB_CATEGORY_SHORT_LABEL: Record<string, string> = {
  ไอทีและพัฒนาซอฟต์แวร์: "ไอที",
  งานขายและพัฒนาธุรกิจ: "งานขาย",
  การตลาดและคอนเทนต์: "การตลาด",
  บัญชีและการเงิน: "บัญชี/การเงิน",
  "บริหาร ธุรการ และ HR": "HR/ธุรการ",
  "วิศวกรรม ช่าง และผลิต": "วิศวกรรม",
  "บริการลูกค้าและ Call Center": "บริการลูกค้า",
  ออกแบบและสร้างสรรค์: "ออกแบบ",
  การแพทย์และสุขภาพ: "การแพทย์",
  อื่นๆ: "อื่นๆ",
};

export interface ScanCriteria {
  jobTitle: string;
  hardSkills: string[];
  softSkills: string[];
  /** Subset of hardSkills marked as Must-Have (dealbreaker) for HR decisioning. */
  mustHaveSkills: string[];
  /** Optional minimum years of work experience (0 = no minimum). */
  minExperienceYears: number;
}

export interface CriteriaProfile extends ScanCriteria {
  id: string;
  uatJobId?: string;
  category: string;
  source?: "uat" | "custom";
  isCustom?: boolean;
  categories?: string[];
}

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

// Shared in-memory stale-while-revalidate cache across /, /criteria, and /history
const memoryCatalog: {
  profiles: CriteriaProfile[] | null;
  lastSyncedAt: string | null;
  loadedFromServer: boolean;
  inflight: Promise<{
    profiles: CriteriaProfile[];
    lastSyncedAt: string | null;
    fromServer: boolean;
  }> | null;
} = {
  profiles: null,
  lastSyncedAt: null,
  loadedFromServer: false,
  inflight: null,
};

function defaultMustHaveFor(hardSkills: string[]): string[] {
  return hardSkills.slice(0, Math.min(4, hardSkills.length));
}

function normalizeProfileList(rawList: unknown[]): CriteriaProfile[] {
  return rawList.map((raw, idx) => {
    const item = (raw ?? {}) as Record<string, unknown>;
    const hardSkills: string[] = Array.isArray(item.hardSkills)
      ? item.hardSkills.filter((s): s is string => typeof s === "string")
      : [];
    const softSkills: string[] = Array.isArray(item.softSkills)
      ? item.softSkills.filter((s): s is string => typeof s === "string")
      : [];
    const rawMust = Array.isArray(item.mustHaveSkills)
      ? item.mustHaveSkills.filter((s): s is string => typeof s === "string")
      : defaultMustHaveFor(hardSkills);
    const hardSet = new Set(hardSkills.map((s) => s.toLowerCase()));
    const mustHaveSkills = rawMust.filter((s) => hardSet.has(s.toLowerCase()));
    return {
      id: typeof item.id === "string" && item.id ? item.id : `custom-${idx}`,
      uatJobId: typeof item.uatJobId === "string" ? item.uatJobId : undefined,
      category:
        typeof item.category === "string" && item.category.trim()
          ? item.category.trim()
          : "อื่นๆ",
      jobTitle:
        typeof item.jobTitle === "string" && item.jobTitle.trim()
          ? item.jobTitle
          : "ตำแหน่งใหม่",
      hardSkills,
      softSkills,
      mustHaveSkills,
      minExperienceYears:
        typeof item.minExperienceYears === "number" && item.minExperienceYears >= 0
          ? item.minExperienceYears
          : 0,
      source: item.source === "custom" ? "custom" : "uat",
      isCustom: Boolean(item.isCustom),
      categories: Array.isArray(item.categories)
        ? item.categories.filter((c): c is string => typeof c === "string")
        : undefined,
    };
  });
}

function pickSmartDefaultId(profiles: CriteriaProfile[]): string {
  if (profiles.length === 0) return "";
  const preferred = [
    /^front[\s-]?end developer$/i,
    /front[\s-]?end/i,
    /^software developer$/i,
    /^software engineer$/i,
    /full[\s-]?stack/i,
  ];
  for (const pat of preferred) {
    const found = profiles.find((p) => pat.test(p.jobTitle));
    if (found) return found.id;
  }
  return profiles[0].id;
}

function cleanupLegacyDemoStorage(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(LEGACY_PROFILES_KEY);
    window.localStorage.removeItem(LEGACY_ACTIVE_ID_KEY);
    window.localStorage.removeItem(LEGACY_PROFILES_V3_KEY);
  } catch {
    // ignore storage errors
  }
}

export function loadProfiles(): CriteriaProfile[] {
  cleanupLegacyDemoStorage();
  if (memoryCatalog.profiles && memoryCatalog.profiles.length > 0) {
    return memoryCatalog.profiles;
  }
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(PROFILES_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed) || parsed.length === 0) return [];
    const normalized = normalizeProfileList(parsed);
    memoryCatalog.profiles = normalized;
    const rawMeta = window.localStorage.getItem(META_KEY);
    if (rawMeta) {
      const meta = JSON.parse(rawMeta) as { lastSyncedAt?: string | null };
      memoryCatalog.lastSyncedAt = meta.lastSyncedAt ?? null;
    }
    return normalized;
  } catch {
    return [];
  }
}

export function getCachedLastSyncedAt(): string | null {
  return memoryCatalog.lastSyncedAt;
}

export function saveProfiles(
  profiles: CriteriaProfile[],
  lastSyncedAt?: string | null
): void {
  memoryCatalog.profiles = profiles;
  if (lastSyncedAt !== undefined) {
    memoryCatalog.lastSyncedAt = lastSyncedAt;
  }
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(PROFILES_KEY, JSON.stringify(profiles));
    if (lastSyncedAt !== undefined) {
      window.localStorage.setItem(META_KEY, JSON.stringify({ lastSyncedAt }));
    }
  } catch {
    // localStorage quota exceeded — in-memory cache still holds all profiles cleanly
  }
}

export async function fetchAndCacheCompanyProfiles(force = false): Promise<{
  profiles: CriteriaProfile[];
  lastSyncedAt: string | null;
  fromServer: boolean;
}> {
  if (
    !force &&
    memoryCatalog.loadedFromServer &&
    memoryCatalog.profiles &&
    memoryCatalog.profiles.length > 0
  ) {
    return {
      profiles: memoryCatalog.profiles,
      lastSyncedAt: memoryCatalog.lastSyncedAt,
      fromServer: true,
    };
  }
  if (!force && memoryCatalog.inflight) {
    return memoryCatalog.inflight;
  }

  const promise = (async () => {
    try {
      const res = await fetchCompanyCriteria("", 1000);
      if (res.profiles && res.profiles.length > 0) {
        const normalized = normalizeProfileList(res.profiles);
        memoryCatalog.loadedFromServer = true;
        saveProfiles(normalized, res.last_synced_at);
        return {
          profiles: normalized,
          lastSyncedAt: res.last_synced_at,
          fromServer: true,
        };
      }
    } catch {
      // Backend temporarily unavailable — fall back to cached real profiles only
    }
    const fallback = loadProfiles();
    return {
      profiles: fallback,
      lastSyncedAt: memoryCatalog.lastSyncedAt,
      fromServer: false,
    };
  })();

  memoryCatalog.inflight = promise;
  try {
    return await promise;
  } finally {
    if (memoryCatalog.inflight === promise) {
      memoryCatalog.inflight = null;
    }
  }
}

export function loadActiveProfileId(profiles: CriteriaProfile[]): string {
  if (profiles.length === 0) return "";
  if (typeof window === "undefined") return pickSmartDefaultId(profiles);
  const savedId = window.localStorage.getItem(ACTIVE_ID_KEY);
  if (savedId && profiles.some((p) => p.id === savedId)) return savedId;
  return pickSmartDefaultId(profiles);
}

export function saveActiveProfileId(id: string): void {
  if (typeof window === "undefined" || !id) return;
  window.localStorage.setItem(ACTIVE_ID_KEY, id);
}

export function loadActiveCriteria(): {
  profiles: CriteriaProfile[];
  activeProfile: CriteriaProfile | null;
} {
  const profiles = loadProfiles();
  const activeId = loadActiveProfileId(profiles);
  const activeProfile = profiles.find((p) => p.id === activeId) ?? profiles[0] ?? null;
  return { profiles, activeProfile };
}
