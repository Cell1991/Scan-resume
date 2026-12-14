"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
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

// Label/value pairs: one pair per row, two pairs per row from md up
const gridCls =
  "grid grid-cols-[96px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm md:grid-cols-[96px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-5";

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

function extractYearRanges(text: string | null | undefined): string[] {
  if (!text) return [];
  const years: string[] = [];
  for (const match of text.matchAll(EDU_YEAR_RANGE_RE)) {
    const normalized = (match[1] ?? "").replace(/\s+/g, " ").trim();
    if (normalized && !years.includes(normalized)) years.push(normalized);
  }
  return years;
}

function moveYearRangeToUniversity(
  university: string | null,
  faculty: string | null,
  fallbackSummary?: string | null
): [string | null, string | null] {
  const facultyYears = extractYearRanges(faculty);
  const cleanedFaculty = faculty
    ? faculty
        .replace(EDU_YEAR_RANGE_RE, " ")
        .replace(/\s*[|·]\s*$/g, "")
        .replace(/\s{2,}/g, " ")
        .trim() || null
    : null;

  const years = facultyYears.length > 0 ? facultyYears : extractYearRanges(fallbackSummary);
  if (years.length === 0 || !university) {
    return [university, cleanedFaculty];
  }
  const yearLabel = years.join(", ");
  const nextUniversity = university.includes(yearLabel)
    ? university
    : `${university} (${yearLabel})`;
  return [nextUniversity, cleanedFaculty];
}

/** University | faculty | grade. */
export function educationColumns(profile: CandidateProfileSummary): EduColumn[] {
  const legacy = profile.university === undefined && profile.faculty === undefined;
  const [rawUniversity, rawFaculty] = legacy
    ? splitLegacyEducation(profile.education)
    : [profile.university ?? null, profile.faculty ?? null];
  const [university, faculty] = moveYearRangeToUniversity(
    rawUniversity,
    rawFaculty,
    profile.education
  );
  return [
    { label: "มหาวิทยาลัย", value: university || "ไม่ระบุ" },
    { label: "คณะ", value: faculty || "ไม่ระบุ" },
    { label: "เกรด", value: profile.gpax || "ไม่ระบุ" },
  ];
}

const PLACEHOLDERS = new Set(["ไม่พบ", "ไม่ระบุ", "ไม่พบในส่วนหัว", "—", ""]);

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
  // House no. / soi / road only; subdistrict…postal code have their own rows below.
  pushNew("ที่อยู่", addr ? streetOf(addr) : null);
  // Address parts only make sense once an address was found
  if (addr) {
    pushNew("แขวง/ตำบล", addr.subdistrict);
    pushNew("เขต/อำเภอ", addr.district);
    pushNew("จังหวัด", addr.province);
    pushNew("รหัสไปรษณีย์", addr.postal_code);
  }
  pushNew("ตำแหน่งที่สนใจ", form?.desired_position);
  pushNew("เงินเดือน", form?.expected_salary);
  pushNew("เริ่มงานได้", form?.available_start);
  // Remaining original rows (document length, language, ...) keep their original order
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

      <dl className={gridCls}>
        {rows.map((row) => (
          <div key={row.label} className="contents">
            <dt className="text-muted">{row.label}</dt>
            <dd className="group flex min-w-0 items-start gap-1.5 font-medium text-ink">
              <span className="min-w-0 break-words">{row.value}</span>
              {!PLACEHOLDERS.has(row.value) && (
                <button
                  type="button"
                  onClick={() => copy(row.label, row.value)}
                  aria-label={`คัดลอก${row.label}`}
                  title="คัดลอก"
                  className="no-print mt-0.5 shrink-0 cursor-pointer text-muted opacity-0 transition-opacity hover:text-accent focus-visible:opacity-100 group-hover:opacity-100"
                >
                  {copyIcon(row.label)}
                </button>
              )}
            </dd>
          </div>
        ))}
      </dl>

      {(form || profile) && (
        <div className="mt-2 flex flex-col gap-5 border-t border-line-soft pt-4">
          {profile && (
            <section className="flex min-w-0 flex-col gap-3">
              <h3 className="text-[15px] font-semibold text-ink">ประวัติการศึกษา</h3>
              <div className="grid grid-cols-1 gap-y-2.5 text-sm sm:grid-cols-[minmax(0,38fr)_minmax(0,50fr)_68px] sm:gap-x-6">
                {educationColumns(profile).map((c) => (
                  <div key={c.label} className="min-w-0">
                    <div className="text-muted">{c.label}</div>
                    <div
                      className={`mt-0.5 whitespace-pre-line break-words leading-[1.6] font-medium text-ink ${
                        c.label === "เกรด" ? "tabular-nums" : ""
                      }`}
                    >
                      {c.value}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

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
                <dl className={gridCls}>
                  {jobs.map((w, i) => (
                    <div key={i} className="contents">
                      <dt className="text-muted tabular-nums">{period(w.start, w.end)}</dt>
                      <dd className="min-w-0">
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
