"use client";

import { useState } from "react";
import { Check, Copy, UserRound } from "lucide-react";
import type {
  ApplicationFormData,
  CandidateProfileSummary,
  FormAddress,
  ScanInfoRow,
} from "@/types/scan";

// Where the subdistrict/district/province part of a Thai address begins
const TH_ADMIN_START =
  /(?:^|\s)(?:แขวง|ตำบล|ต\.|เขต|อำเภอ|อ\.|จังหวัด|จ\.|กรุงเทพ|กทม)/;

/** House no. / soi / road. Reports saved before `street` existed only carry
 * `full`, so cut it at the first subdistrict/district/province keyword. */
function streetOf(addr: FormAddress): string | null {
  if (addr.street !== undefined) return addr.street;
  const m = TH_ADMIN_START.exec(addr.full);
  if (!m) return addr.full;
  return addr.full.slice(0, m.index).replace(/[\s,]+$/, "") || null;
}

const card =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";

// Balanced 50/50 split down the middle; left labels fit "เงินเดือนที่คาดหวัง" (118px)
const gridCls =
  "grid grid-cols-[118px_minmax(0,1fr)] gap-x-3 gap-y-2 text-sm md:grid-cols-[118px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-3";

// The info grid sits right of the photo: photo (w-28 = 112px) + gap (sm:gap-10 = 40px).
const PHOTO_ROW_GAP = "sm:gap-10";
// Education row: a 140px level column (+12px gap = 152px, the photo offset), then the
// info grid's own [118 | 1fr | 96 | 1fr] columns. University starts under the
// "ชื่อ-นามสกุล" label and major under the right-hand labels ("อายุ").
const eduRowGridCls =
  "grid grid-cols-1 gap-x-3 gap-y-2 text-sm md:grid-cols-[140px_118px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-3";
// Work rows use the education grid: period | title (spans 2, under "ชื่อ-นามสกุล") |
// second job's period (under "อายุ") | its title (under the right-hand values).
const workGridCls =
  "grid grid-cols-[118px_minmax(0,1fr)] gap-x-3 gap-y-2 text-sm sm:grid-cols-[140px_minmax(0,1fr)] md:grid-cols-[140px_118px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-3";

type EduColumn = { label: string; value: string };

/** University | faculty | grade; scans saved before the split show the old combined text. */
// Grade text inside the old combined summary ("GPA: 3.10", "เกรดเฉลี่ย 3.25")
const GRADE_TEXT_RE =
  /,?\s*(?:gpax?|grade\s+point(?:\s+average)?|เกรดเฉลี่ย)\s*[:=-]?\s*[0-4]\.\d{1,2}(?:\s*\/\s*4(?:\.0{1,2})?)?/gi;

/**
 * Scans saved before the university/faculty split only have the summary
 * "degree · university" (the API's fixed separator): split it the same way.
 */
function splitLegacyEducation(summary: string | null): [string | null, string | null] {
  if (!summary) return [null, null];
  const parts = summary
    .split(" · ")
    .map((p) => p.replace(GRADE_TEXT_RE, "").replace(/\s{2,}/g, " ").trim().replace(/,$/, ""))
    .filter(Boolean);
  if (parts.length >= 2) return [parts[parts.length - 1], parts[0]];
  const only = parts[0] ?? null;
  return only && /university|institute|มหาวิทยาลัย|สถาบัน/i.test(only) ? [only, null] : [null, only];
}

// Education year or year-range ("2560 - 2564", "2016-2020", "2019 - ปัจจุบัน")
const EDU_YEAR_RANGE_RE =
  /\s*(?:\||·|,|-)?\s*\(?\s*((?:19|20|25)\d{2}(?:\s*[-–—]\s*(?:(?:19|20|25)\d{2}|ปัจจุบัน|present|current))?)\s*\)?\s*/gi;

// Parenthetical acronyms/notes or year ranges trailing a university name
const UNI_PAREN_RE = /\s*\([^)]*\)\s*/g;

function cleanUniversityName(raw: string | null | undefined): string | null {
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

function cleanFacultyText(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const cleaned = raw
    .replace(GRADE_TEXT_RE, " ")
    .replace(EDU_YEAR_RANGE_RE, " ")
    .replace(/\s*[|·]+\s*$/g, "")
    .replace(/\s{2,}/g, " ")
    .trim();
  return cleaned || null;
}

function splitFacultyAndMajor(raw: string | null | undefined): {
  faculty: string;
  major: string;
} {
  const cleaned = cleanFacultyText(raw);
  if (!cleaned) return { faculty: "ไม่ระบุ", major: "ไม่ระบุ" };

  // 1. Thai explicit "สาขาวิชา..." / "สาขา..."
  const thBranch = /^(.*?)\s*(?:สาขาวิชา|สาขา)\s*[:\-–—]?\s*(.+)$/i.exec(cleaned);
  if (thBranch) {
    const fac = thBranch[1].replace(/[,\s|·\-–—]+$/, "").trim();
    const maj = thBranch[2].trim();
    return {
      faculty: fac || "ไม่ระบุ",
      major: maj || "ไม่ระบุ",
    };
  }

  // 2. English degree + "in <Major>" or "Major in <Major>"
  const enIn = /^(.*?)\s+(?:major\s+in|in)\s+([A-Za-z].+)$/i.exec(cleaned);
  if (enIn && enIn[1].trim().length >= 2) {
    return {
      faculty: enIn[1].replace(/[,\s|·]+$/, "").trim() || "ไม่ระบุ",
      major: enIn[2].trim() || "ไม่ระบุ",
    };
  }

  // 3. Comma / pipe / dot separator ("Faculty of Engineering, Computer Engineering")
  const sepParts = cleaned
    .split(/\s*(?:,|·|\|)\s*/)
    .map((p) => p.trim())
    .filter(Boolean);
  if (sepParts.length >= 2) {
    return {
      faculty: sepParts[0] || "ไม่ระบุ",
      major: sepParts.slice(1).join(" · ") || "ไม่ระบุ",
    };
  }

  // 4. Abbreviated degree prefix ("B.Sc. Computer Science", "วศ.บ. วิศวกรรมคอมพิวเตอร์")
  const degPrefix =
    /^((?:B\.?\s*Sc\.?|B\.?\s*Eng\.?|B\.?\s*B\.?\s*A\.?|B\.?\s*A\.?|M\.?\s*Sc\.?|M\.?\s*Eng\.?|M\.?\s*B\.?\s*A\.?|Ph\.?\s*D\.?|วศ\.?\s*บ\.?|วท\.?\s*บ\.?|บธ\.?\s*บ\.?|ศศ\.?\s*บ\.?))\s+(.+)$/i.exec(
      cleaned
    );
  if (degPrefix) {
    return {
      faculty: degPrefix[1].trim(),
      major: degPrefix[2].trim(),
    };
  }

  // 5. Single value fallback: if it clearly names a faculty/degree, keep in faculty; otherwise put in major
  if (/^(?:คณะ|faculty|school|college)/i.test(cleaned) || /บัณฑิต|มหาบัณฑิต|ดุษฎีบัณฑิต/i.test(cleaned)) {
    return { faculty: cleaned, major: "ไม่ระบุ" };
  }
  return { faculty: "ไม่ระบุ", major: cleaned };
}

/** University | faculty | grade. */
export function educationColumns(profile: CandidateProfileSummary): EduColumn[] {
  const legacy = profile.university === undefined && profile.faculty === undefined;
  const [rawUniversity, rawFaculty] = legacy
    ? splitLegacyEducation(profile.education)
    : [profile.university ?? null, profile.faculty ?? null];
  const university = cleanUniversityName(rawUniversity);
  const { faculty } = splitFacultyAndMajor(rawFaculty);
  return [
    { label: "มหาวิทยาลัย", value: university || "ไม่ระบุ" },
    { label: "คณะ/หลักสูตร", value: faculty },
    { label: "เกรด", value: profile.gpax || "ไม่ระบุ" },
  ];
}

export interface EducationRowItem {
  level: string;
  university: string;
  faculty: string;
  major: string;
  gpax: string;
}

function detectClientEduLevel(text: string | null | undefined): string | null {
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

export function educationRows(profile: CandidateProfileSummary): EducationRowItem[] {
  const entries = profile.education_entries ?? [];
  if (entries.length > 0) {
    return entries.map((e) => {
      const uni = cleanUniversityName(e.university ?? null);
      const { faculty, major } = splitFacultyAndMajor(e.faculty ?? null);
      const lvl = e.level || detectClientEduLevel(e.faculty) || "ไม่ระบุ";
      return {
        level: lvl,
        university: uni || "ไม่ระบุ",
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
  const lvl =
    profile.education_level ||
    detectClientEduLevel(rawFaculty) ||
    detectClientEduLevel(profile.education) ||
    "ไม่ระบุ";
  return [{ level: lvl, university: uni, faculty, major, gpax: profile.gpax || "ไม่ระบุ" }];
}

/** "1997-03-12" -> "12/03/1997 (พ.ศ. 2540)", "1997" -> "1997 (พ.ศ. 2540)" */
function formatDob(iso: string | null): string | null {
  if (!iso) return null;
  const [y, m, d] = iso.split("-");
  const be = Number(y) + 543;
  return m && d ? `${d}/${m}/${y} (พ.ศ. ${be})` : `${y} (พ.ศ. ${be})`;
}

export function period(start: string | null, end: string | null): string {
  if (!start && !end) return "ไม่ระบุช่วงเวลา";
  return `${start ?? "?"} – ${end ?? "?"}`;
}

/**
 * Merge the original info rows with the application-form fields into one list.
 * Original rows keep their value (and "ไม่พบ" placeholders); form-only fields are added
 * in form order and shown only when the resume states them.
 */
export function mergeRows(
  info: ScanInfoRow[],
  form: ApplicationFormData | null | undefined
): ScanInfoRow[] {
  const old = new Map(info.map((r) => [r.label, r.value]));
  const used = new Set<string>();
  const out: ScanInfoRow[] = [];

  const pushOld = (label: string) => {
    if (old.has(label) && !used.has(label)) {
      out.push({ label, value: old.get(label)! });
      used.add(label);
    }
  };
  // Form fields always get a row (like the original rows) so HR sees what is missing
  const pushNew = (label: string, value: string | null | undefined) => {
    if (form && !used.has(label)) {
      out.push({ label, value: value || "ไม่พบ" });
      used.add(label);
    }
  };

  const addr = form?.address;
  pushOld("ชื่อ-นามสกุล");
  pushOld("อายุ");
  pushNew("วันเกิด", formatDob(form?.date_of_birth ?? null));
  pushNew("เพศ", form?.gender);
  pushNew("สัญชาติ", form?.nationality);
  pushNew("ศาสนา", form?.religion);
  pushNew("สถานภาพ", form?.marital_status);
  pushNew("การเกณฑ์ทหาร", form?.military_status);
  pushOld("อีเมล");
  pushOld("เบอร์โทรศัพท์");
  pushNew("Line ID", form?.line_id);
  // Interleave application fields (left column) with address parts (right column)
  pushNew("ที่อยู่", addr ? streetOf(addr) : null);
  pushNew("ตำแหน่งที่สนใจ", form?.desired_position);
  if (addr) pushNew("แขวง/ตำบล", addr.subdistrict);
  pushNew("เงินเดือนที่คาดหวัง", form?.expected_salary);
  if (addr) pushNew("เขต/อำเภอ", addr.district);
  pushNew("เริ่มงานได้", form?.available_start);
  if (addr) pushNew("จังหวัด", addr.province);
  pushOld("ภาษาที่ใช้");
  if (addr) pushNew("รหัสไปรษณีย์", addr.postal_code);
  // Remaining original rows (document length, ...) keep their original order
  for (const r of info) pushOld(r.label);
  return out;
}

function toText(
  rows: ScanInfoRow[],
  form: ApplicationFormData | null | undefined,
  profile: CandidateProfileSummary | null | undefined
): string {
  const lines = rows.map((r) => `${r.label}: ${r.value}`);
  if (profile) {
    lines.push("", "ประวัติการศึกษา");
    for (const c of educationColumns(profile)) lines.push(`${c.label}: ${c.value}`);
  }
  const jobs = form?.work_history ?? [];
  if (jobs.length > 0) {
    lines.push("", "ประวัติการทำงาน");
    jobs.forEach((w, i) => {
      lines.push(
        `${i + 1}. ${w.position ?? "-"} — ${w.company ?? "-"} (${period(w.start, w.end)})`
      );
      for (const r of w.responsibilities) lines.push(`   - ${r}`);
    });
  }
  return lines.join("\n");
}

/** 3x4 photo frame: the photo pulled from the resume, or a default silhouette until then. */
function CandidatePhoto({ src }: { src?: string | null }) {
  return (
    <div className="mx-auto flex aspect-[3/4] w-28 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-line-soft bg-black/[0.03] sm:mx-0">
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element -- data URL from the scan
        <img src={src} alt="รูปผู้สมัคร" className="size-full object-cover" />
      ) : (
        <div className="flex flex-col items-center gap-1 text-muted" title="ยังไม่มีรูปจากเรซูเม่">
          <UserRound className="size-12" strokeWidth={1.25} aria-hidden />
          <span className="text-[11px]">ไม่มีรูป</span>
        </div>
      )}
    </div>
  );
}

/** Candidate info card: the original rows merged with job-application form fields. */
export function CandidateInfoCard({
  info,
  form,
  profile,
}: {
  info: ScanInfoRow[];
  form?: ApplicationFormData | null;
  profile?: CandidateProfileSummary | null;
}) {
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const rows = mergeRows(info, form);
  const jobs = form?.work_history ?? [];

  async function copy(key: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey((k) => (k === key ? null : k)), 1500);
    } catch {
      // clipboard unavailable
    }
  }

  const copyIcon = (key: string) =>
    copiedKey === key ? (
      <Check className="size-3.5 text-ok" aria-hidden />
    ) : (
      <Copy className="size-3.5" aria-hidden />
    );

  return (
    <div className={`${card} gap-3`}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-[15px] font-semibold text-ink">ข้อมูลผู้สมัคร</h3>
        <button
          type="button"
          onClick={() => copy("__all__", toText(rows, form, profile))}
          title="คัดลอกข้อมูลทั้งหมดสำหรับกรอกใบสมัคร"
          aria-label="คัดลอกข้อมูลทั้งหมด"
          className="no-print cursor-pointer rounded p-0.5 text-muted hover:text-accent"
        >
          {copyIcon("__all__")}
        </button>
      </div>

      <div className={`flex flex-col gap-5 sm:flex-row sm:items-start ${PHOTO_ROW_GAP}`}>
        <CandidatePhoto src={form?.photo} />
        <dl className={`${gridCls} min-w-0 flex-1`}>
        {rows.map((row) => (
          <div key={row.label} className="contents">
            <dt className="text-muted">{row.label}</dt>
            <dd className="min-w-0 break-words font-medium text-ink">{row.value}</dd>
          </div>
        ))}
        </dl>
      </div>

      {(form || profile) && (
        <div className="mt-2 flex flex-col gap-5 border-t border-line-soft pt-4">
          {profile && (() => {
            const eduRows = educationRows(profile);
            return (
              <section className="flex min-w-0 flex-col gap-3">
                <h3 className="text-[15px] font-semibold text-ink">ประวัติการศึกษา</h3>
                <div className="flex flex-col divide-y divide-line-soft/70">
                  {eduRows.map((row, idx) => (
                    <div
                      key={idx}
                      className={`${eduRowGridCls} ${
                        idx === 0 ? "pb-2.5" : "py-2.5"
                      } last:pb-0`}
                    >
                      <div className="min-w-0">
                        {idx === 0 && <div className="mb-0.5 text-muted">ระดับ</div>}
                        <div className="font-medium text-ink">{row.level}</div>
                      </div>

                      <div className="grid min-w-0 grid-cols-1 gap-x-5 gap-y-2 sm:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] sm:gap-x-6 md:col-span-2">
                        <div className="min-w-0">
                          {idx === 0 && <div className="mb-0.5 text-muted">มหาวิทยาลัย</div>}
                          <div className="whitespace-pre-line break-words leading-[1.6] font-medium text-ink">
                            {row.university}
                          </div>
                        </div>
                        <div className="min-w-0">
                          {idx === 0 && <div className="mb-0.5 text-muted">คณะ/หลักสูตร</div>}
                          <div className="whitespace-pre-line break-words leading-[1.6] font-medium text-ink">
                            {row.faculty}
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-x-6 sm:grid-cols-[185px_auto] md:col-span-2 md:grid-cols-[240px_auto]">
                        <div className="min-w-0">
                          {idx === 0 && <div className="mb-0.5 text-muted">สาขาวิชา</div>}
                          <div className="whitespace-pre-line break-words leading-[1.6] font-medium text-ink">
                            {row.major}
                          </div>
                        </div>
                        <div className="min-w-0">
                          {idx === 0 && <div className="mb-0.5 text-muted">เกรด</div>}
                          <div className="font-medium tabular-nums text-ink">
                            {row.gpax}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            );
          })()}

          {form && (
            <section
              className={`flex min-w-0 flex-col gap-3 ${
                profile ? "border-t border-line-soft pt-4" : ""
              }`}
            >
              <h3 className="text-[15px] font-semibold text-ink">ประวัติการทำงาน</h3>
              {jobs.length === 0 ? (
                <p className="text-sm font-medium text-ink">ไม่พบ</p>
              ) : (
                <dl className={workGridCls}>
                  {jobs.map((w, i) => (
                    <div key={i} className="contents">
                      <dt className="text-muted tabular-nums">{period(w.start, w.end)}</dt>
                      <dd className={`min-w-0 ${i % 2 === 0 ? "md:col-span-2" : ""}`}>
                        <div className="font-medium text-ink">
                          {w.position ?? "ไม่ระบุตำแหน่ง"}
                        </div>
                        {w.company && <div className="text-muted">{w.company}</div>}
                      </dd>
                    </div>
                  ))}
                </dl>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
