const GRADE_TEXT_RE =
  /,?\s*(?:gpax?|grade\s+point(?:\s+average)?|เกรดเฉลี่ย)\s*[:=-]?\s*[0-4]\.\d{1,2}(?:\s*\/\s*4(?:\.0{1,2})?)?/gi;
const EDU_YEAR_RANGE_RE =
  /\s*(?:\||·|,|-)?\s*\(?\s*((?:19|20|25)\d{2}(?:\s*[-–—]\s*(?:(?:19|20|25)\d{2}|ปัจจุบัน|present|current))?)\s*\)?\s*/gi;
const UNI_PAREN_RE = /\s*\([^)]*\)\s*/g;
const TH_ADMIN_START = /(?:ตำบล|แขวง|อำเภอ|เขต|จังหวัด|(?<![\u0e00-\u0e7f])[ตอจ]\.)/;

export const PLACEHOLDERS = new Set(["ไม่พบ", "ไม่ระบุ", "ไม่พบในส่วนหัว", "—", ""]);

export function streetOf(addr) {
  if (!addr) return null;
  if (addr.street !== undefined) return addr.street;
  const m = TH_ADMIN_START.exec(addr.full || "");
  if (!m) return addr.full;
  return addr.full.slice(0, m.index).replace(/[\s,]+$/, "") || null;
}

export function cleanUniversityName(raw) {
  if (!raw) return null;
  const cleaned = raw
    .replace(GRADE_TEXT_RE, " ")
    .replace(EDU_YEAR_RANGE_RE, " ")
    .replace(UNI_PAREN_RE, " ")
    .replace(/\s*[|·,–—-]+\s*$/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
  return cleaned || null;
}

export function splitFacultyAndMajor(raw) {
  if (!raw) return { faculty: "ไม่ระบุ", major: "ไม่ระบุ" };
  const cleaned = raw
    .replace(GRADE_TEXT_RE, " ")
    .replace(EDU_YEAR_RANGE_RE, " ")
    .replace(/\s*[|·]+\s*$/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
  if (!cleaned) return { faculty: "ไม่ระบุ", major: "ไม่ระบุ" };

  const thBranch = /^(.*?)\s*(?:สาขาวิชา|สาขา)\s*[:\-–—]?\s*(.+)$/i.exec(cleaned);
  if (thBranch) {
    return {
      faculty: thBranch[1].replace(/[,\s|·\-–—]+$/, "").trim() || "ไม่ระบุ",
      major: thBranch[2].trim() || "ไม่ระบุ",
    };
  }

  const enIn = /^(.*?)\s+(?:major\s+in|in)\s+([A-Za-z].+)$/i.exec(cleaned);
  if (enIn && enIn[1].trim().length >= 2) {
    return {
      faculty: enIn[1].replace(/[,\s|·]+$/, "").trim() || "ไม่ระบุ",
      major: enIn[2].trim() || "ไม่ระบุ",
    };
  }

  const sepParts = cleaned.split(/\s*(?:,|·|\|)\s*/).map((p) => p.trim()).filter(Boolean);
  if (sepParts.length >= 2) {
    return { faculty: sepParts[0] || "ไม่ระบุ", major: sepParts.slice(1).join(" · ") || "ไม่ระบุ" };
  }

  const degPrefix =
    /^((?:B\.?\s*Sc\.?|B\.?\s*Eng\.?|B\.?\s*B\.?\s*A\.?|B\.?\s*A\.?|M\.?\s*Sc\.?|M\.?\s*Eng\.?|M\.?\s*B\.?\s*A\.?|Ph\.?\s*D\.?|วศ\.?\s*บ\.?|วท\.?\s*บ\.?|บธ\.?\s*บ\.?|ศศ\.?\s*บ\.?))\s+(.+)$/i.exec(
      cleaned
    );
  if (degPrefix) {
    return { faculty: degPrefix[1].trim(), major: degPrefix[2].trim() };
  }

  if (/^(?:คณะ|faculty|school|college)/i.test(cleaned) || /บัณฑิต|มหาบัณฑิต|ดุษฎีบัณฑิต/i.test(cleaned)) {
    return { faculty: cleaned, major: "ไม่ระบุ" };
  }
  return { faculty: "ไม่ระบุ", major: cleaned };
}

/**
 * Scans saved before the university/faculty split only carry the summary
 * "degree · university" (the API's fixed separator): split it the same way.
 */
function splitLegacyEducation(summary) {
  if (!summary) return [null, null];
  const parts = summary
    .split(" · ")
    .map((p) => p.replace(GRADE_TEXT_RE, "").replace(/\s{2,}/g, " ").trim().replace(/,$/, ""))
    .filter(Boolean);
  if (parts.length >= 2) return [parts[parts.length - 1], parts[0]];
  const only = parts[0] ?? null;
  return only && /university|institute|มหาวิทยาลัย|สถาบัน/i.test(only) ? [only, null] : [null, only];
}

function detectEduLevel(text) {
  if (!text) return null;
  if (/\b(?:ph\.?\s*d\.?|d\.?\s*eng\.?|doctorate|doctor\s+of)\b|ปรัชญาดุษฎีบัณฑิต|ดุษฎีบัณฑิต|ปริญญาเอก|ป\.?\s*เอก/i.test(text)) {
    return "ปริญญาเอก";
  }
  if (/\b(?:m\.?\s*sc\.?|m\.?\s*eng\.?|m\.?\s*b\.?\s*a\.?|m\.?\s*a\.?|master(?:'?s)?(?:\s+(?:of|in|degree))?)\b|มหาบัณฑิต|ปริญญาโท|ป\.?\s*โท/i.test(text)) {
    return "ปริญญาโท";
  }
  if (/\b(?:b\.?\s*sc\.?|b\.?\s*eng\.?|b\.?\s*b\.?\s*a\.?|b\.?\s*a\.?|b\.?\s*com\.?|bachelor(?:'?s)?(?:\s+(?:of|in|degree))?)\b|วศ\.?\s*บ\.?|วท\.?\s*บ\.?|บธ\.?\s*บ\.?|ศศ\.?\s*บ\.?|ปริญญาตรี|ป\.?\s*ตรี|บัณฑิต/i.test(text)) {
    return "ปริญญาตรี";
  }
  if (/ปวส\.?|อนุปริญญา|\b(?:associate\s+degree|higher\s+vocational|diploma)\b/i.test(text)) {
    return "ปวส. / อนุปริญญา";
  }
  if (/ปวช\.?|มัธยมศึกษา|ม\.?\s*6|\bhigh\s+school\b/i.test(text)) {
    return "มัธยมศึกษา / ปวช.";
  }
  return null;
}

export function educationRows(profile) {
  if (!profile) return [];
  const entries = profile.education_entries || [];
  if (entries.length > 0) {
    return entries.map((e) => {
      const uni = cleanUniversityName(e.university) || "ไม่ระบุ";
      const { faculty, major } = splitFacultyAndMajor(e.faculty);
      return {
        level: e.level || detectEduLevel(e.faculty) || "ไม่ระบุ",
        university: uni,
        faculty,
        major,
        gpax: e.gpax || "ไม่ระบุ",
      };
    });
  }
  const legacy = profile.university === undefined && profile.faculty === undefined;
  const [rawUniversity, rawFaculty] = legacy
    ? splitLegacyEducation(profile.education)
    : [profile.university ?? null, profile.faculty ?? null];
  const uni = cleanUniversityName(rawUniversity) || "ไม่ระบุ";
  const { faculty, major } = splitFacultyAndMajor(rawFaculty);
  return [
    {
      level:
        profile.education_level ||
        detectEduLevel(rawFaculty) ||
        detectEduLevel(profile.education) ||
        "ไม่ระบุ",
      university: uni,
      faculty,
      major,
      gpax: profile.gpax || "ไม่ระบุ",
    },
  ];
}

export function periodText(start, end) {
  if (!start && !end) return "ไม่ระบุช่วงเวลา";
  return `${start || "?"} – ${end || "?"}`;
}

function formatDob(iso) {
  if (!iso) return null;
  const [y, m, d] = iso.split("-");
  const be = Number(y) + 543;
  return m && d ? `${d}/${m}/${y} (พ.ศ. ${be})` : `${y} (พ.ศ. ${be})`;
}

export function normalizeInfoRows(rows = []) {
  const skip = new Set([
    "ระบบ OCR",
    "วิธีอ่านข้อความ",
    "วิธีอ่านเอกสาร",
    "ความแม่นยำการอ่าน",
    "ความยาวเอกสาร",
    "จำนวนหน้า / คำ",
  ]);
  const map = { ชื่อผู้สมัคร: "ชื่อ-นามสกุล", เบอร์โทร: "เบอร์โทรศัพท์", ภาษาเอกสาร: "ภาษาที่ใช้" };
  return rows
    .filter((r) => !skip.has(r.label))
    .map((r) => {
      const label = map[r.label] || r.label;
      // Older saved scans: any Thai in the resume counts as a Thai document
      const value = label === "ภาษาที่ใช้" && r.value === "ไทยและอังกฤษ" ? "ไทย" : r.value;
      return { label, value };
    });
}

export function mergeCandidateRows(info, form) {
  const old = new Map((info || []).map((r) => [r.label, r.value]));
  const used = new Set();
  const out = [];

  const pushOld = (label) => {
    if (old.has(label) && !used.has(label)) {
      out.push({ label, value: old.get(label) });
      used.add(label);
    }
  };
  const pushNew = (label, value) => {
    if (form && !used.has(label)) {
      out.push({ label, value: value || "ไม่พบ" });
      used.add(label);
    }
  };

  const addr = form?.address;
  pushOld("ชื่อ-นามสกุล");
  pushOld("อายุ");
  pushNew("วันเกิด", formatDob(form?.date_of_birth));
  pushNew("เพศ", form?.gender);
  pushNew("สัญชาติ", form?.nationality);
  pushNew("ศาสนา", form?.religion);
  pushNew("สถานภาพ", form?.marital_status);
  pushNew("การเกณฑ์ทหาร", form?.military_status);
  pushOld("อีเมล");
  pushOld("เบอร์โทรศัพท์");
  pushNew("Line ID", form?.line_id);
  pushNew("ที่อยู่", addr ? streetOf(addr) : null);
  pushNew("ตำแหน่งที่สนใจ", form?.desired_position);
  if (addr) pushNew("แขวง/ตำบล", addr.subdistrict);
  pushNew("เงินเดือนที่คาดหวัง", form?.expected_salary);
  if (addr) pushNew("เขต/อำเภอ", addr.district);
  pushNew("เริ่มงานได้", form?.available_start);
  if (addr) pushNew("จังหวัด", addr.province);
  pushOld("ภาษาที่ใช้");
  if (addr) pushNew("รหัสไปรษณีย์", addr.postal_code);
  for (const r of info || []) pushOld(r.label);
  return out;
}
