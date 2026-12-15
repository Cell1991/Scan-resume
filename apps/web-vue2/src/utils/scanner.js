/** Shared helpers ported from the Next.js version (lib/api.ts, lib/criteriaStorage.ts). */

export const MAX_BATCH_FILES = 30;
export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];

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

/** "PDF · 1.2 MB" */
export function formatFileMeta(file) {
  const name = (file.name || "").toLowerCase();
  const ext = name.endsWith(".pdf") ? "PDF" : name.endsWith(".docx") ? "DOCX" : "รูปภาพ";
  const mb = file.size / (1024 * 1024);
  const sizeLabel =
    mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.max(1, Math.round(file.size / 1024))} KB`;
  return `${ext} · ${sizeLabel}`;
}

export function candidateDisplayName(entry) {
  const row = entry.report?.info?.find((r) => r.label === "ชื่อผู้สมัคร");
  if (row?.value && row.value !== "ไม่พบในส่วนหัว") return row.value;
  return entry.name;
}

export function scoreChipClass(score, selected) {
  if (score >= 75) return selected ? "bg-ok text-white" : "bg-ok-bg text-ok";
  if (score >= 55) return selected ? "bg-accent text-white" : "bg-accent-soft text-accent";
  return selected ? "bg-warn text-white" : "bg-warn-bg text-warn";
}

export function profileOptions(profiles) {
  return profiles.map((p) => ({ value: p.id, label: p.jobTitle, category: p.category || "อื่นๆ" }));
}
