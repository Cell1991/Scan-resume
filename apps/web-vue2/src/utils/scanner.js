/** Shared scanner domain helpers, score badges, and verdict/skill formatting. */

export const MAX_BATCH_FILES = 30;
export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];
export const ACCEPTED_FILE_ATTR = ACCEPTED_EXTENSIONS.join(",");

export const JOB_CATEGORY_ORDER = [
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

const VERDICT_META = {
  strong_match: {
    bg: "#e6f4ea",
    color: "#1e6b34",
    accent: "#1e6b34",
    borderHex: "#b7dfc2",
    ringColor: "#16a34a",
    ringBg: "#f5fbf7",
    label: "แนะนำสัมภาษณ์",
  },
  consider: {
    bg: "#eef1fb",
    color: "#2347c8",
    accent: "#2347c8",
    borderHex: "#c7d2f5",
    ringColor: "#2563eb",
    ringBg: "#f5f8ff",
    label: "น่าสนใจ",
  },
  not_recommended: {
    bg: "#fff1e5",
    color: "#9a4a06",
    accent: "#9a4a06",
    borderHex: "#f3cfa9",
    ringColor: "#d97706",
    ringBg: "#fffaf4",
    label: "ยังไม่ตรงเกณฑ์",
  },
};

export function getVerdictMeta(report) {
  const verdict = report?.hrDecision?.verdict;
  if (verdict && VERDICT_META[verdict]) return VERDICT_META[verdict];
  const score = report?.score || 0;
  if (score >= 75) return VERDICT_META.strong_match;
  if (score >= 55) return VERDICT_META.consider;
  return VERDICT_META.not_recommended;
}

export function buildHeroBars(report, { includeHardFallback = false } = {}) {
  const d = report?.hrDecision;
  const s = report?.softSkills;
  const h = report?.hardSkills;
  const bars = [];

  const mustTotal = d ? (d.must_have_matched?.length || 0) + (d.must_have_missing?.length || 0) : 0;
  if (mustTotal > 0) {
    bars.push({ label: "ทักษะหลัก", value: Math.round((100 * d.must_have_matched.length) / mustTotal) });
  } else if (includeHardFallback && h) {
    const ht = (h.matched?.length || 0) + (h.missing?.length || 0);
    if (ht > 0) bars.push({ label: "ทักษะหลัก", value: Math.round((100 * h.matched.length) / ht) });
  }

  const niceTotal = d ? (d.nice_to_have_matched?.length || 0) + (d.nice_to_have_missing?.length || 0) : 0;
  if (niceTotal > 0) {
    bars.push({ label: "ทักษะเสริม", value: Math.round((100 * d.nice_to_have_matched.length) / niceTotal) });
  }

  if (s) {
    const st = (s.matched?.length || 0) + (s.missing?.length || 0);
    if (st > 0) {
      bars.push({ label: "ทักษะการเข้าสังคม", value: Math.round((100 * s.matched.length) / st) });
    }
  }
  return bars;
}

export function buildSkillTiers(report, { mustHaveLabel = "ทักษะหลัก" } = {}) {
  const d = report?.hrDecision;
  const s = report?.softSkills;
  const tiers = [];

  if (d && (d.must_have_matched?.length || d.must_have_missing?.length)) {
    tiers.push({
      title: mustHaveLabel,
      matched: d.must_have_matched || [],
      missing: d.must_have_missing || [],
      critical: true,
    });
  }
  if (d && (d.nice_to_have_matched?.length || d.nice_to_have_missing?.length)) {
    tiers.push({
      title: "ทักษะเสริม",
      matched: d.nice_to_have_matched || [],
      missing: d.nice_to_have_missing || [],
      critical: false,
    });
  }
  if (s && (s.matched?.length || s.missing?.length)) {
    tiers.push({
      title: "ทักษะการเข้าสังคม",
      matched: s.matched || [],
      missing: s.missing || [],
      critical: false,
    });
  }
  return tiers;
}

export function candidateDisplayName(entry) {
  const row = entry?.report?.info?.find((r) => r.label === "ชื่อผู้สมัคร");
  if (row?.value && row.value !== "ไม่พบในส่วนหัว") return row.value;
  return entry?.name || "";
}

const DUPLICATE_REASON_LABEL = { email: "อีเมล", phone: "เบอร์โทร", name: "ชื่อ-นามสกุล" };

/** "ตรงกัน: อีเมล, เบอร์โทร" */
export function duplicateReasonText(reasons) {
  return `ตรงกัน: ${(reasons || []).map((r) => DUPLICATE_REASON_LABEL[r] || r).join(", ")}`;
}

export function formatBytes(bytes) {
  return bytes >= 1024 * 1024
    ? `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    : `${Math.round(bytes / 1024)} KB`;
}

export function scorePillStyle(score, active) {
  if (score >= 75) {
    return active
      ? { background: "#1e6b34", color: "#ffffff" }
      : { background: "#e6f4ea", color: "#1e6b34" };
  }
  if (score >= 55) {
    return active
      ? { background: "#2347c8", color: "#ffffff" }
      : { background: "#eef1fb", color: "#2347c8" };
  }
  return active
    ? { background: "#9a4a06", color: "#ffffff" }
    : { background: "#fff1e5", color: "#9a4a06" };
}

export function profileOptions(profiles) {
  return profiles.map((p) => ({
    value: p.id,
    label: p.jobTitle,
    category: p.category || "อื่นๆ",
  }));
}
