/** Rules that decide whether two resumes in the same batch belong to the same person. */

const THAI_ZERO = 0x0e50;
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
// Thai titles are often glued to the name; English ones need a dot or a space.
const TITLE_RE =
  /^(?:(?:ว่าที่\s*(?:ร้อยตรี|ร\.ต\.)|นางสาว|น\.\s*ส\.|นาย|นาง|คุณ|ดร\.)\s*|(?:mr|mrs|ms|miss|dr)(?:\.\s*|\s+))/i;

export function normalizeEmail(raw) {
  const email = String(raw || "").trim().toLowerCase();
  return EMAIL_RE.test(email) ? email : "";
}

/** "+66 81-234-5678", "081 234 5678" and Thai digits all become "0812345678". */
export function normalizePhone(raw) {
  let digits = String(raw || "")
    .replace(/[๐-๙]/g, (d) => String(d.charCodeAt(0) - THAI_ZERO))
    .replace(/\D/g, "");
  if (digits.length >= 10) digits = digits.replace(/^(?:00)?660?(?=\d{8,9}$)/, "0");
  if (digits.length < 9 || digits.length > 15 || /^(\d)\1+$/.test(digits)) return "";
  return digits;
}

/** Full names only: a first name alone is shared by too many people. */
export function normalizeName(raw) {
  let name = String(raw || "")
    .normalize("NFC")
    .replace(/ํา/g, "ำ")
    .replace(/\([^)]*\)/g, " ")
    .trim()
    .toLowerCase();
  while (TITLE_RE.test(name)) name = name.replace(TITLE_RE, "");
  const parts = name.split(/\s+/).filter(Boolean);
  return parts.length >= 2 ? parts.join("") : "";
}

export function toIdentity({ name, email, phone } = {}) {
  return {
    name: normalizeName(name),
    email: normalizeEmail(email),
    phone: normalizePhone(phone),
  };
}

/**
 * Same email or phone: the same person ("certain").
 * Same full name only: worth a look, could be a namesake ("possible").
 */
export function compareIdentities(a, b) {
  const reasons = ["email", "phone", "name"].filter((k) => a[k] && a[k] === b[k]);
  if (!reasons.length) return null;
  const certain = reasons.includes("email") || reasons.includes("phone");
  return { level: certain ? "certain" : "possible", reasons };
}
