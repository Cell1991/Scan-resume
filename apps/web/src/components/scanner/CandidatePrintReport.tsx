"use client";

import type { HrVerdict, ScanInfoRow, ScanReport } from "@/types/scan";
import { educationColumns, mergeRows, period } from "./CandidateInfoCard";

const VERDICT_PRINT: Record<
  HrVerdict,
  { badge: string; accent: string; border: string; label: string }
> = {
  strong_match: {
    badge: "bg-[#e6f4ea] text-[#1e6b34] border-[#b7dfc2]",
    accent: "#1e6b34",
    border: "border-[#1e6b34]",
    label: "แนะนำสัมภาษณ์",
  },
  consider: {
    badge: "bg-[#eef1fb] text-[#2347c8] border-[#c7d2f5]",
    accent: "#2347c8",
    border: "border-[#2347c8]",
    label: "น่าสนใจ",
  },
  not_recommended: {
    badge: "bg-[#fff1e5] text-[#9a4a06] border-[#f3cfa9]",
    accent: "#9a4a06",
    border: "border-[#9a4a06]",
    label: "ยังไม่ตรงเกณฑ์",
  },
};

function fallbackPrintVerdict(score: number) {
  if (score >= 75) return VERDICT_PRINT.strong_match;
  if (score >= 55) return VERDICT_PRINT.consider;
  return VERDICT_PRINT.not_recommended;
}

export function CandidatePrintReport({
  report,
  candidateName,
  candidateAge,
  candidateEmail,
  jobTitle,
  filename,
  cleanInfo,
  heroBars,
  seniorityLabel,
}: {
  report: ScanReport;
  candidateName: string;
  candidateAge?: string;
  candidateEmail?: string;
  jobTitle: string;
  filename: string;
  cleanInfo: ScanInfoRow[];
  heroBars: { label: string; value: number }[];
  seniorityLabel?: string;
}) {
  const { score, hrDecision, candidateProfile, softSkills } = report;
  const verdict = hrDecision
    ? VERDICT_PRINT[hrDecision.verdict]
    : fallbackPrintVerdict(score);

  const mergedRows = mergeRows(cleanInfo, report.applicationForm);
  const jobs = report.applicationForm?.work_history ?? [];
  const eduCols = candidateProfile ? educationColumns(candidateProfile) : [];
  const questions = hrDecision?.interview_questions ?? [];
  const strengths = hrDecision?.strengths ?? [];
  const redFlags = hrDecision?.red_flags ?? [];

  const mustMatched = hrDecision?.must_have_matched ?? [];
  const mustMissing = hrDecision?.must_have_missing ?? [];
  const niceMatched = hrDecision?.nice_to_have_matched ?? [];
  const niceMissing = hrDecision?.nice_to_have_missing ?? [];
  const softMatched = softSkills?.matched ?? [];
  const softMissing = softSkills?.missing ?? [];

  const todayThai = new Intl.DateTimeFormat("th-TH", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date());

  return (
    <article className="print-only hidden bg-white text-[#14161c]">
      {/* Top Executive Header */}
      <header className="mb-4 flex items-end justify-between border-b-2 border-[#14161c] pb-2.5">
        <div>
          <div className="text-[10px] font-semibold uppercase tracking-[0.08em] text-[#5d6270]">
            Candidate Evaluation Report
          </div>
          <h1 className="mt-0.5 text-[18px] font-bold leading-tight text-[#14161c]">
            รายงานผลการประเมินผู้สมัคร
          </h1>
        </div>
        <div className="text-right text-[11px] leading-snug text-[#5d6270]">
          {jobTitle && (
            <div className="font-semibold text-[#2347c8]">ตำแหน่ง: {jobTitle}</div>
          )}
          <div>วันที่พิมพ์: {todayThai}</div>
          {filename && <div className="max-w-[240px] truncate">ไฟล์: {filename}</div>}
        </div>
      </header>

      {/* Hero Summary Band */}
      <section className="print-avoid-break mb-4 rounded-xl border border-[#e3e5ea] bg-[#f8f9fc] p-4">
        <div className="flex items-start justify-between gap-5">
          {/* Identity & Summary */}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-baseline gap-2">
              <h2 className="text-[18px] font-bold text-[#14161c]">
                {candidateName}
              </h2>
              {candidateAge && candidateAge !== "ไม่ระบุ" && (
                <span className="text-[12px] font-medium text-[#5d6270]">
                  ({candidateAge})
                </span>
              )}
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${verdict.badge}`}
              >
                {verdict.label}
              </span>
            </div>

            {candidateEmail && candidateEmail !== "ไม่พบ" && (
              <div className="mt-0.5 text-[12px] text-[#5d6270]">{candidateEmail}</div>
            )}

            {hrDecision?.summary && (
              <p className="mt-2 text-[12px] leading-[1.55] text-[#3a3f4b]">
                {hrDecision.summary}
              </p>
            )}

            {/* Compact Score Bars */}
            {heroBars.length > 0 && (
              <div className="mt-3 grid grid-cols-3 gap-3 border-t border-[#e3e5ea] pt-2.5">
                {heroBars.map((m) => (
                  <div key={m.label}>
                    <div className="flex items-baseline justify-between text-[11px]">
                      <span className="truncate text-[#5d6270]">{m.label}</span>
                      <span className="font-bold tabular-nums text-[#14161c]">
                        {m.value}%
                      </span>
                    </div>
                    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-[#e3e5ea]">
                      <div
                        className="h-full rounded-full bg-[#14161c]"
                        style={{ width: `${m.value}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Crisp Score Box */}
          <div
            className={`flex w-[92px] shrink-0 flex-col items-center justify-center rounded-xl border-2 bg-white px-2 py-2.5 text-center ${verdict.border}`}
          >
            <div
              className="text-[30px] font-extrabold leading-none tabular-nums"
              style={{ color: verdict.accent }}
            >
              {score}
            </div>
            <div className="mt-1 text-[10px] font-medium text-[#5d6270]">
              จาก 100 คะแนน
            </div>
          </div>
        </div>

        {/* 4-Column Quick Metadata */}
        {candidateProfile && (
          <div className="mt-3 grid grid-cols-4 gap-3 border-t border-[#e3e5ea] pt-2.5 text-[11px]">
            <div>
              <div className="text-[#5d6270]">ประสบการณ์</div>
              <div className="font-semibold text-[#14161c]">
                {candidateProfile.experience_label}
              </div>
              {seniorityLabel && (
                <div className="text-[10px] text-[#5d6270]">{seniorityLabel}</div>
              )}
            </div>
            <div>
              <div className="text-[#5d6270]">การศึกษา</div>
              <div className="font-semibold text-[#14161c]">
                {candidateProfile.education || "ไม่ระบุ"}
              </div>
              {candidateProfile.gpax && (
                <div className="text-[10px] text-[#5d6270]">
                  เกรดเฉลี่ย {candidateProfile.gpax}
                </div>
              )}
            </div>
            <div>
              <div className="text-[#5d6270]">ภาษา</div>
              <div className="font-semibold text-[#14161c]">
                {candidateProfile.languages.length > 0
                  ? candidateProfile.languages.join(" · ")
                  : "ไม่ระบุ"}
              </div>
            </div>
            <div>
              <div className="text-[#5d6270]">ลิงก์ผลงาน</div>
              <div className="truncate font-semibold text-[#14161c]">
                {[
                  candidateProfile.github_url ? "GitHub" : null,
                  candidateProfile.linkedin_url ? "LinkedIn" : null,
                  candidateProfile.portfolio_urls.length > 0 ? "Portfolio" : null,
                ]
                  .filter(Boolean)
                  .join(" · ") || "—"}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Skills Breakdown */}
      {(mustMatched.length + mustMissing.length > 0 ||
        niceMatched.length + niceMissing.length > 0 ||
        softMatched.length + softMissing.length > 0) && (
        <section className="print-avoid-break mb-4 rounded-xl border border-[#e3e5ea] p-3.5">
          <h3 className="mb-2.5 text-[13px] font-bold text-[#14161c]">
            ทักษะเทียบกับเกณฑ์ตำแหน่ง
          </h3>
          <div className="flex flex-col gap-2.5 text-[11px]">
            {mustMatched.length + mustMissing.length > 0 && (
              <PrintSkillRow
                title="ทักษะหลักที่ต้องมี"
                matched={mustMatched}
                missing={mustMissing}
                criticalMissing
              />
            )}
            {niceMatched.length + niceMissing.length > 0 && (
              <PrintSkillRow
                title="ทักษะเสริม"
                matched={niceMatched}
                missing={niceMissing}
              />
            )}
            {softMatched.length + softMissing.length > 0 && (
              <PrintSkillRow
                title="ทักษะการทำงาน"
                matched={softMatched}
                missing={softMissing}
              />
            )}
          </div>
        </section>
      )}

      {/* Candidate Profile, Education & Work History */}
      <section className="print-avoid-break mb-4 rounded-xl border border-[#e3e5ea] p-3.5">
        <h3 className="mb-2.5 text-[13px] font-bold text-[#14161c]">
          ข้อมูลผู้สมัครและประวัติ
        </h3>

        <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 text-[11px]">
          {mergedRows.map((row) => (
            <div
              key={row.label}
              className="grid grid-cols-[92px_minmax(0,1fr)] gap-2 border-b border-[#f1f3f6] pb-1"
            >
              <span className="text-[#5d6270]">{row.label}</span>
              <span className="break-words font-medium text-[#14161c]">
                {row.value}
              </span>
            </div>
          ))}
        </div>

        {eduCols.length > 0 && (
          <div className="mt-3 border-t border-[#e3e5ea] pt-2.5">
            <div className="mb-1.5 text-[12px] font-bold text-[#14161c]">
              ประวัติการศึกษา
            </div>
            <div className="grid grid-cols-[1.2fr_1.4fr_auto] gap-4 text-[11px]">
              {eduCols.map((c) => (
                <div
                  key={c.label}
                  className={c.label === "เกรด" ? "text-right" : ""}
                >
                  <div className="text-[#5d6270]">{c.label}</div>
                  <div className="font-medium text-[#14161c]">{c.value}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {jobs.length > 0 && (
          <div className="mt-3 border-t border-[#e3e5ea] pt-2.5">
            <div className="mb-1.5 text-[12px] font-bold text-[#14161c]">
              ประวัติการทำงาน
            </div>
            <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-[11px]">
              {jobs.map((w, idx) => (
                <div key={idx} className="grid grid-cols-[92px_minmax(0,1fr)] gap-2">
                  <span className="tabular-nums text-[#5d6270]">
                    {period(w.start, w.end)}
                  </span>
                  <div>
                    <div className="font-semibold text-[#14161c]">
                      {w.position ?? "ไม่ระบุตำแหน่ง"}
                    </div>
                    {w.company && <div className="text-[#5d6270]">{w.company}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* HR Strengths, Red Flags & Interview Questions */}
      {(strengths.length > 0 || redFlags.length > 0) && (
        <section className="print-avoid-break mb-4 grid grid-cols-2 gap-3">
          <div className="rounded-xl border border-[#e3e5ea] p-3.5">
            <h3 className="mb-1.5 text-[12px] font-bold text-[#1e6b34]">
              จุดแข็งเด่น
            </h3>
            <ul className="space-y-1 text-[11px] leading-[1.5] text-[#3a3f4b]">
              {strengths.length > 0 ? (
                strengths.map((s, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <span className="mt-1.5 size-1 shrink-0 rounded-full bg-[#1e6b34]" />
                    <span>{s}</span>
                  </li>
                ))
              ) : (
                <li className="text-[#5d6270]">—</li>
              )}
            </ul>
          </div>

          <div className="rounded-xl border border-[#e3e5ea] p-3.5">
            <h3 className="mb-1.5 text-[12px] font-bold text-[#9a4a06]">
              จุดสังเกตที่ควรถามเพิ่ม
            </h3>
            <ul className="space-y-1 text-[11px] leading-[1.5] text-[#3a3f4b]">
              {redFlags.length > 0 ? (
                redFlags.map((flag, i) => (
                  <li key={i} className="flex items-start gap-1.5">
                    <span className="mt-1.5 size-1 shrink-0 rounded-full bg-[#9a4a06]" />
                    <span>{flag}</span>
                  </li>
                ))
              ) : (
                <li className="text-[#1e6b34]">ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น</li>
              )}
            </ul>
          </div>
        </section>
      )}

      {questions.length > 0 && (
        <section className="print-avoid-break mb-3 rounded-xl border border-[#e3e5ea] p-3.5">
          <h3 className="mb-2 text-[13px] font-bold text-[#14161c]">
            คำถามสัมภาษณ์แนะนำ
          </h3>
          <ol className="space-y-2 text-[11px] leading-[1.5]">
            {questions.slice(0, 5).map((q, idx) => (
              <li
                key={idx}
                className="border-t border-[#f1f3f6] pt-1.5 first:border-t-0 first:pt-0"
              >
                <div className="font-semibold text-[#14161c]">
                  {idx + 1}. [{q.tag}] {q.question}
                </div>
                {q.hint && (
                  <div className="mt-0.5 text-[#5d6270]">
                    แนวทางฟังคำตอบ: {q.hint}
                  </div>
                )}
              </li>
            ))}
          </ol>
        </section>
      )}

      <footer className="mt-2 flex items-center justify-between border-t border-[#e3e5ea] pt-2 text-[10px] text-[#5d6270]">
        <span>Scan-Resume HR Evaluation Report</span>
        <span>เอกสารสำหรับประกอบการพิจารณาภายใน</span>
      </footer>
    </article>
  );
}

function PrintSkillRow({
  title,
  matched,
  missing,
  criticalMissing = false,
}: {
  title: string;
  matched: string[];
  missing: string[];
  criticalMissing?: boolean;
}) {
  const total = matched.length + missing.length;
  return (
    <div className="border-t border-[#f1f3f6] pt-2 first:border-t-0 first:pt-0">
      <div className="mb-1 flex items-center justify-between">
        <span className="font-semibold text-[#14161c]">{title}</span>
        <span className="tabular-nums text-[#5d6270]">
          ตรง {matched.length}/{total}
        </span>
      </div>
      <div className="flex flex-wrap gap-1">
        {matched.map((s) => (
          <span
            key={s}
            className="rounded border border-[#b7dfc2] bg-[#e6f4ea] px-2 py-0.5 font-medium text-[#1e6b34]"
          >
            {s}
          </span>
        ))}
        {missing.map((s) => (
          <span
            key={s}
            className={`rounded border px-2 py-0.5 font-medium ${
              criticalMissing
                ? "border-[#f5c2c0] bg-[#fdecec] text-[#b42318]"
                : "border-[#e3e5ea] bg-[#f4f5f7] text-[#5d6270]"
            }`}
          >
            {criticalMissing ? `ขาด ${s}` : s}
          </span>
        ))}
      </div>
    </div>
  );
}
