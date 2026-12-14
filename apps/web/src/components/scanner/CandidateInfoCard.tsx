"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import type { ApplicationFormData, ScanInfoRow } from "@/types/scan";

const card =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";

const PLACEHOLDERS = new Set(["ไม่พบ", "ไม่ระบุ", "ไม่พบในส่วนหัว", "—", ""]);

/** "1997-03-12" -> "12/03/1997 (พ.ศ. 2540)", "1997" -> "1997 (พ.ศ. 2540)" */
function formatDob(iso: string | null): string | null {
  if (!iso) return null;
  const [y, m, d] = iso.split("-");
  const be = Number(y) + 543;
  return m && d ? `${d}/${m}/${y} (พ.ศ. ${be})` : `${y} (พ.ศ. ${be})`;
}

function period(start: string | null, end: string | null): string {
  if (!start && !end) return "ไม่ระบุช่วงเวลา";
  return `${start ?? "?"} – ${end ?? "?"}`;
}

/**
 * Merge the original info rows with the application-form fields into one list.
 * Original rows keep their value (and "ไม่พบ" placeholders); form-only fields are added
 * in form order and shown only when the resume states them.
 */
function mergeRows(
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
  pushNew("ที่อยู่", addr?.full);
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

function toText(rows: ScanInfoRow[], form: ApplicationFormData | null | undefined): string {
  const lines = rows.map((r) => `${r.label}: ${r.value}`);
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
}: {
  info: ScanInfoRow[];
  form?: ApplicationFormData | null;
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
          onClick={() => copy("__all__", toText(rows, form))}
          title="คัดลอกข้อมูลทั้งหมดสำหรับกรอกใบสมัคร"
          aria-label="คัดลอกข้อมูลทั้งหมด"
          className="no-print cursor-pointer rounded p-0.5 text-muted hover:text-accent"
        >
          {copyIcon("__all__")}
        </button>
      </div>

      <dl className="grid grid-cols-[96px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm md:grid-cols-[96px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-5">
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

      {form && (
        <h3 className="mt-2 border-t border-line-soft pt-4 text-[15px] font-semibold text-ink">
          ประวัติการทำงาน
        </h3>
      )}
      {form && jobs.length === 0 && (
        <p className="text-sm font-medium text-ink">ไม่พบ</p>
      )}
      {jobs.length > 0 && (
        <>
          <dl className="grid grid-cols-[96px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm md:grid-cols-[96px_minmax(0,1fr)_96px_minmax(0,1fr)] md:gap-x-5">
            {jobs.map((w, i) => (
              <div key={i} className="contents">
                <dt className="text-muted tabular-nums">{period(w.start, w.end)}</dt>
                <dd className="min-w-0">
                  <div className="font-medium text-ink">{w.position ?? "ไม่ระบุตำแหน่ง"}</div>
                  {w.company && <div className="text-muted">{w.company}</div>}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </div>
  );
}
