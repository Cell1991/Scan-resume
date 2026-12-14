"use client";

import type { HrVerdict, ScanInfoRow, ScanReport } from "@/types/scan";
import { educationRows, mergeRows, period } from "./CandidateInfoCard";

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

const SKIP_PRINT_LABELS = new Set([
  "ความยาวเอกสาร",
  "ชื่อ-นามสกุล",
]);

const SUB_ADDR_LABELS = new Set([
  "แขวง/ตำบล",
  "เขต/อำเภอ",
  "จังหวัด",
  "รหัสไปรษณีย์",
]);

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

  const rawMergedRows = mergeRows(cleanInfo, report.applicationForm);
  const hasFullAddress = rawMergedRows.some(
    (r) => r.label === "ที่อยู่" && r.value !== "ไม่พบ" && r.value.trim() !== ""
  );
  const profileRows = rawMergedRows.filter((r) => {
    if (SKIP_PRINT_LABELS.has(r.label)) return false;
    if (hasFullAddress && SUB_ADDR_LABELS.has(r.label)) return false;
    return r.value !== "ไม่พบ" && r.value !== "ไม่ระบุ" && r.value.trim() !== "";
  });

  const jobs = report.applicationForm?.work_history ?? [];
  const eduList = candidateProfile ? educationRows(candidateProfile) : [];
  const questions = hrDecision?.interview_questions ?? [];
  const strengths = hrDecision?.strengths ?? [];
  const redFlags = hrDecision?.red_flags ?? [];

  const mustMatched = hrDecision?.must_have_matched ?? [];
  const mustMissing = hrDecision?.must_have_missing ?? [];
  const niceMatched = hrDecision?.nice_to_have_matched ?? [];
  const niceMissing = hrDecision?.nice_to_have_missing ?? [];
  const softMatched = softSkills?.matched ?? [];
  const softMissing = softSkills?.missing ?? [];

  const hasSkills =
    mustMatched.length +
      mustMissing.length +
      niceMatched.length +
      niceMissing.length +
      softMatched.length +
      softMissing.length >
    0;

  const hasPage2 =
    eduList.length > 0 ||
    jobs.length > 0 ||
    strengths.length > 0 ||
    redFlags.length > 0 ||
    questions.length > 0;

  const phoneVal = cleanInfo.find((r) => r.label === "เบอร์โทรศัพท์")?.value;
  const todayThai = new Intl.DateTimeFormat("th-TH", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  }).format(new Date());

  const portfolioLinks = [
    candidateProfile?.github_url ? "GitHub" : null,
    candidateProfile?.linkedin_url ? "LinkedIn" : null,
    candidateProfile && candidateProfile.portfolio_urls.length > 0
      ? "Portfolio"
      : null,
  ].filter(Boolean);

  return (
    <article className="print-only hidden bg-white text-[#14161c]">
      {/* Repeating table shell guarantees clean top/bottom margins on every A4 page with @page margin: 0 */}
      <table className="w-full border-collapse">
        <thead>
          <tr>
            <td className="h-[11mm]" />
          </tr>
        </thead>
        <tfoot>
          <tr>
            <td className="h-[11mm]" />
          </tr>
        </tfoot>
        <tbody>
          <tr>
            <td className="px-[15mm] align-top">
              {/* PAGE 1: EXECUTIVE ASSESSMENT & CANDIDATE PROFILE */}
              <header className="mb-4 flex items-end justify-between border-b-2 border-[#14161c] pb-2.5">
                <div className="flex items-center gap-2.5">
                  <svg
                    viewBox="0 0 64 64"
                    width={30}
                    height={30}
                    fill="none"
                    className="size-7.5 shrink-0"
                    aria-hidden
                  >
                    <ellipse cx="26.5" cy="55" rx="1.8" ry="1.15" transform="rotate(-14 26.5 55)" fill="#38A822" />
                    <ellipse cx="20.5" cy="50.5" rx="2.05" ry="1.45" transform="rotate(-24 20.5 50.5)" fill="#38A822" />
                    <ellipse cx="15.2" cy="44.2" rx="2.35" ry="1.85" transform="rotate(-30 15.2 44.2)" fill="#48B824" />
                    <ellipse cx="11.8" cy="36.5" rx="2.65" ry="2.25" transform="rotate(-18 11.8 36.5)" fill="#48B824" />
                    <ellipse cx="11.2" cy="28" rx="2.95" ry="2.65" transform="rotate(-6 11.2 28)" fill="#5FD02D" />
                    <ellipse cx="13.8" cy="19.5" rx="3.25" ry="3.05" transform="rotate(10 13.8 19.5)" fill="#5FD02D" />
                    <ellipse cx="34.5" cy="57" rx="1.8" ry="1.15" transform="rotate(-10 34.5 57)" fill="#38A822" />
                    <ellipse cx="29" cy="53" rx="2.1" ry="1.5" transform="rotate(-18 29 53)" fill="#38A822" />
                    <ellipse cx="24" cy="47.2" rx="2.45" ry="1.95" transform="rotate(-22 24 47.2)" fill="#48B824" />
                    <ellipse cx="20.8" cy="39.8" rx="2.8" ry="2.4" transform="rotate(-12 20.8 39.8)" fill="#48B824" />
                    <ellipse cx="20" cy="31.5" rx="3.15" ry="2.85" transform="rotate(-2 20 31.5)" fill="#5FD02D" />
                    <ellipse cx="21.8" cy="22.5" rx="3.5" ry="3.25" transform="rotate(10 21.8 22.5)" fill="#5FD02D" />
                    <ellipse cx="26.5" cy="13.5" rx="3.9" ry="3.65" transform="rotate(20 26.5 13.5)" fill="#5FD02D" />
                    <path
                      d="M36 21H33.5C31.84 21 30.5 22.34 30.5 24V27M50 21H52.5C54.16 21 55.5 22.34 55.5 24V27M36 45H33.5C31.84 45 30.5 43.66 30.5 42V39M50 45H52.5C54.16 45 55.5 43.66 55.5 42V39"
                      stroke="#5A6068"
                      strokeWidth="3"
                      strokeLinecap="round"
                    />
                    <rect x="28.5" y="31.8" width="29" height="2.5" rx="1.25" fill="#48B824" />
                  </svg>
                  <div>
                    <div className="text-[9.5px] font-bold uppercase tracking-[0.12em] text-[#5d6270]">
                      <span className="text-[#38A822]">i</span>Scan · Candidate Assessment Report
                    </div>
                    <h1 className="mt-0.5 text-[18px] font-bold leading-tight text-[#14161c]">
                      แบบสรุปผลการประเมินผู้สมัครงาน
                    </h1>
                  </div>
                </div>
                <div className="text-right text-[11px] leading-snug text-[#3a3f4b]">
                  {jobTitle && (
                    <div className="font-bold text-[#14161c]">
                      ตำแหน่งที่พิจารณา {jobTitle}
                    </div>
                  )}
                  <div className="text-[#5d6270]">วันที่ประเมิน {todayThai}</div>
                </div>
              </header>

              {/* 1. EXECUTIVE SUMMARY & SCORE */}
              <section className="print-avoid-break mb-5 rounded-lg border border-[#e3e5ea] bg-[#fafbfc] p-4">
                <div className="flex items-start justify-between gap-4">
                  {report.applicationForm?.photo && (
                    // eslint-disable-next-line @next/next/no-img-element -- data URL from the scan
                    <img
                      src={report.applicationForm.photo}
                      alt="รูปผู้สมัคร"
                      className="aspect-[3/4] w-[66px] shrink-0 rounded-md border border-[#cfd4de] object-cover"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h2 className="text-[19px] font-bold tracking-tight text-[#14161c]">
                        {candidateName}
                      </h2>
                      {candidateAge && candidateAge !== "ไม่ระบุ" && (
                        <span className="text-[12px] font-medium text-[#5d6270]">
                          อายุ {candidateAge}
                        </span>
                      )}
                      <span
                        className={`inline-flex items-center rounded border px-2.5 py-0.5 text-[11px] font-bold ${verdict.badge}`}
                      >
                        {verdict.label}
                      </span>
                    </div>

                    <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-0.5 text-[11.5px] text-[#3a3f4b]">
                      {candidateEmail && candidateEmail !== "ไม่พบ" && (
                        <span>อีเมล {candidateEmail}</span>
                      )}
                      {phoneVal && phoneVal !== "ไม่พบ" && (
                        <span>โทร {phoneVal}</span>
                      )}
                      {candidateProfile && (
                        <span>
                          ประสบการณ์ {candidateProfile.experience_label}
                          {seniorityLabel ? ` (${seniorityLabel})` : ""}
                        </span>
                      )}
                    </div>

                    {hrDecision?.summary && (
                      <p className="mt-2.5 text-[12px] leading-[1.6] text-[#14161c]">
                        {hrDecision.summary}
                      </p>
                    )}
                  </div>

                  {/* Formal Score Box */}
                  <div
                    className={`flex w-[94px] shrink-0 flex-col items-center justify-center rounded-md border-2 bg-white px-2 py-2.5 text-center ${verdict.border}`}
                  >
                    <div className="text-[9.5px] font-semibold uppercase tracking-wider text-[#5d6270]">
                      คะแนนประเมิน
                    </div>
                    <div
                      className="mt-0.5 text-[28px] font-extrabold leading-none tabular-nums"
                      style={{ color: verdict.accent }}
                    >
                      {score}
                    </div>
                    <div className="mt-1 text-[10px] font-medium text-[#5d6270]">
                      เต็ม 100
                    </div>
                  </div>
                </div>

                {/* Sub-metrics Strip */}
                {heroBars.length > 0 && (
                  <div className="mt-3 grid grid-cols-3 gap-4 border-t border-[#e3e5ea] pt-2.5">
                    {heroBars.map((m) => (
                      <div key={m.label}>
                        <div className="flex items-baseline justify-between text-[11px]">
                          <span className="text-[#5d6270]">{m.label}</span>
                          <span className="font-bold tabular-nums text-[#14161c]">
                            {m.value}%
                          </span>
                        </div>
                        <div className="mt-1 h-1.5 w-full overflow-hidden bg-[#e3e5ea]">
                          <div
                            className="h-full bg-[#14161c]"
                            style={{ width: `${m.value}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {candidateProfile && (
                  <div className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1 border-t border-[#e3e5ea] pt-2 text-[11px] text-[#3a3f4b]">
                    <span>
                      <strong className="font-semibold text-[#14161c]">ภาษา</strong>{" "}
                      {candidateProfile.languages.length > 0
                        ? candidateProfile.languages.join(" · ")
                        : "ไม่ระบุ"}
                    </span>
                    <span>
                      <strong className="font-semibold text-[#14161c]">
                        ลิงก์ผลงาน
                      </strong>{" "}
                      {portfolioLinks.length > 0
                        ? portfolioLinks.join(" · ")
                        : "—"}
                    </span>
                  </div>
                )}
              </section>

              {/* 2. SKILLS ASSESSMENT MATRIX */}
              {hasSkills && (
                <section className="print-avoid-break mb-5">
                  <SectionHeading title="1. ผลการประเมินทักษะเทียบกับเกณฑ์ตำแหน่ง" />
                  <table className="w-full border-collapse text-[11px]">
                    <thead>
                      <tr className="border-b border-[#cfd4de] bg-[#f6f7fa] text-left text-[#5d6270]">
                        <th className="w-[120px] px-2.5 py-1.5 font-semibold">
                          หมวดทักษะ
                        </th>
                        <th className="px-2.5 py-1.5 font-semibold">
                          ทักษะที่ตรงตามเกณฑ์
                        </th>
                        <th className="w-[34%] px-2.5 py-1.5 font-semibold">
                          ทักษะที่ยังไม่พบ
                        </th>
                        <th className="w-[62px] px-2 py-1.5 text-right font-semibold">
                          สัดส่วน
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#eef0f3]">
                      {mustMatched.length + mustMissing.length > 0 && (
                        <PrintSkillTableRow
                          label="ทักษะหลัก"
                          matched={mustMatched}
                          missing={mustMissing}
                          criticalMissing
                        />
                      )}
                      {niceMatched.length + niceMissing.length > 0 && (
                        <PrintSkillTableRow
                          label="ทักษะเสริม"
                          matched={niceMatched}
                          missing={niceMissing}
                        />
                      )}
                      {softMatched.length + softMissing.length > 0 && (
                        <PrintSkillTableRow
                          label="ทักษะการเข้าสังคม"
                          matched={softMatched}
                          missing={softMissing}
                        />
                      )}
                    </tbody>
                  </table>
                </section>
              )}

              {/* 3. CANDIDATE PERSONAL & APPLICATION DETAILS */}
              {profileRows.length > 0 && (
                <section className="print-avoid-break mb-4">
                  <SectionHeading title="2. ข้อมูลผู้สมัครและรายละเอียดการสมัครงาน" />
                  <div className="grid grid-cols-2 gap-x-8 text-[11px]">
                    {profileRows.map((row) => (
                      <div
                        key={row.label}
                        className="grid grid-cols-[100px_minmax(0,1fr)] border-b border-[#eef0f3] py-1.5"
                      >
                        <span className="text-[#5d6270]">{row.label}</span>
                        <span className="break-words font-medium text-[#14161c]">
                          {row.value}
                        </span>
                      </div>
                    ))}
                  </div>
                </section>
              )}

              {/* PAGE 2: EDUCATION, WORK HISTORY, HR DECISION & INTERVIEW GUIDE */}
              {hasPage2 && (
                <div className="print-break-before">
                  {/* Compact Page 2 Running Header */}
                  <div className="mb-4 flex items-baseline justify-between border-b border-[#cfd4de] pb-1.5 text-[10.5px] text-[#5d6270]">
                    <span>
                      <strong className="font-bold text-[#14161c]">
                        {candidateName}
                      </strong>
                      {jobTitle ? ` · ${jobTitle}` : ""}
                    </span>
                    <span>ประวัติการทำงานและแนวทางสัมภาษณ์ (หน้า 2)</span>
                  </div>

                  {/* 4. EDUCATION & WORK HISTORY */}
                  {(eduList.length > 0 || jobs.length > 0) && (
                    <section className="print-avoid-break mb-5">
                      <SectionHeading title="3. ประวัติการศึกษาและประวัติการทำงาน" />

                      {eduList.length > 0 && (
                        <table className="mb-3.5 w-full border-collapse text-[11px]">
                          <thead>
                            <tr className="border-b border-[#cfd4de] bg-[#f6f7fa] text-left text-[#5d6270]">
                              <th className="w-[86px] px-2.5 py-1.5 font-semibold">
                                ระดับ
                              </th>
                              <th className="px-2.5 py-1.5 font-semibold">
                                มหาวิทยาลัย
                              </th>
                              <th className="px-2.5 py-1.5 font-semibold">
                                คณะ
                              </th>
                              <th className="w-[54px] px-2 py-1.5 text-right font-semibold">
                                เกรด
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#eef0f3]">
                            {eduList.map((e, idx) => (
                              <tr key={idx}>
                                <td className="px-2.5 py-1.5 align-top font-medium text-[#14161c]">
                                  {e.level}
                                </td>
                                <td className="px-2.5 py-1.5 align-top font-medium text-[#14161c]">
                                  {e.university}
                                </td>
                                <td className="px-2.5 py-1.5 align-top text-[#14161c]">
                                  {e.faculty}
                                </td>
                                <td className="px-2 py-1.5 text-right align-top font-semibold tabular-nums text-[#14161c]">
                                  {e.gpax}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}

                      {jobs.length > 0 && (
                        <table className="w-full border-collapse text-[11px]">
                          <thead>
                            <tr className="border-b border-[#cfd4de] bg-[#f6f7fa] text-left text-[#5d6270]">
                              <th className="w-[128px] px-2.5 py-1.5 font-semibold">
                                ช่วงเวลา
                              </th>
                              <th className="px-2.5 py-1.5 font-semibold">
                                ตำแหน่งงาน และองค์กร
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#eef0f3]">
                            {jobs.map((w, idx) => (
                              <tr key={idx}>
                                <td className="px-2.5 py-2 align-top tabular-nums text-[#5d6270]">
                                  {period(w.start, w.end)}
                                </td>
                                <td className="px-2.5 py-2 align-top">
                                  <div className="font-semibold text-[#14161c]">
                                    {w.position ?? "ไม่ระบุตำแหน่ง"}
                                    {w.company && (
                                      <span className="font-normal text-[#5d6270]">
                                        {" "}
                                        — {w.company}
                                      </span>
                                    )}
                                  </div>
                                  {w.responsibilities.length > 0 && (
                                    <ul className="mt-1 list-disc space-y-0.5 pl-4 text-[10.5px] text-[#3a3f4b]">
                                      {w.responsibilities
                                        .slice(0, 2)
                                        .map((resp, rIdx) => (
                                          <li key={rIdx}>{resp}</li>
                                        ))}
                                    </ul>
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </section>
                  )}

                  {/* 5. HR STRENGTHS & CONCERNS */}
                  {(strengths.length > 0 || redFlags.length > 0) && (
                    <section className="print-avoid-break mb-5">
                      <SectionHeading title="4. สรุปจุดแข็งและข้อสังเกตประกอบการพิจารณา" />
                      <div className="grid grid-cols-2 gap-4 text-[11px]">
                        <div className="rounded-md bg-[#fafbfc] p-3">
                          <div className="mb-1.5 font-bold text-[#1e6b34]">
                            จุดแข็งเด่น
                          </div>
                          <ul className="space-y-1 leading-[1.5] text-[#3a3f4b]">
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

                        <div className="rounded-md bg-[#fafbfc] p-3">
                          <div className="mb-1.5 font-bold text-[#9a4a06]">
                            จุดสังเกตที่ควรตรวจสอบเพิ่มเติม
                          </div>
                          <ul className="space-y-1 leading-[1.5] text-[#3a3f4b]">
                            {redFlags.length > 0 ? (
                              redFlags.map((flag, i) => (
                                <li key={i} className="flex items-start gap-1.5">
                                  <span className="mt-1.5 size-1 shrink-0 rounded-full bg-[#9a4a06]" />
                                  <span>{flag}</span>
                                </li>
                              ))
                            ) : (
                              <li className="text-[#1e6b34]">
                                ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น
                              </li>
                            )}
                          </ul>
                        </div>
                      </div>
                    </section>
                  )}

                  {/* 6. INTERVIEW GUIDE */}
                  {questions.length > 0 && (
                    <section className="print-avoid-break mb-4">
                      <SectionHeading title="5. แนวทางคำถามสัมภาษณ์แนะนำ" />
                      <table className="w-full border-collapse text-[11px]">
                        <thead>
                          <tr className="border-b border-[#cfd4de] bg-[#f6f7fa] text-left text-[#5d6270]">
                            <th className="w-[34px] px-2 py-1.5 text-center font-semibold">
                              #
                            </th>
                            <th className="w-[105px] px-2.5 py-1.5 font-semibold">
                              หัวข้อ
                            </th>
                            <th className="px-2.5 py-1.5 font-semibold">
                              คำถามและแนวทางประเมินคำตอบ
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#eef0f3]">
                          {questions.slice(0, 5).map((q, idx) => (
                            <tr key={idx}>
                              <td className="px-2 py-2 text-center align-top font-semibold tabular-nums text-[#5d6270]">
                                {idx + 1}
                              </td>
                              <td className="px-2.5 py-2 align-top font-semibold text-[#14161c]">
                                {q.tag}
                              </td>
                              <td className="px-2.5 py-2 align-top leading-[1.5]">
                                <div className="font-medium text-[#14161c]">
                                  {q.question}
                                </div>
                                {q.hint && (
                                  <div className="mt-0.5 text-[10.5px] text-[#5d6270]">
                                    แนวทางประเมิน — {q.hint}
                                  </div>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </section>
                  )}
                </div>
              )}

              {/* Quiet Confidential Footer */}
              <footer className="mt-3 flex items-center justify-between border-t border-[#cfd4de] pt-2 text-[9.5px] text-[#5d6270]">
                <span>
                  เอกสารประเมินผู้สมัครงาน (Confidential — For Internal Hiring
                  Review Only)
                </span>
                {filename && (
                  <span className="max-w-[220px] truncate">อ้างอิง {filename}</span>
                )}
              </footer>
            </td>
          </tr>
        </tbody>
      </table>
    </article>
  );
}

function SectionHeading({ title }: { title: string }) {
  return (
    <h3 className="mb-2.5 border-b border-[#cfd4de] pb-1 text-[12.5px] font-bold tracking-tight text-[#14161c]">
      {title}
    </h3>
  );
}

function PrintSkillTableRow({
  label,
  matched,
  missing,
  criticalMissing = false,
}: {
  label: string;
  matched: string[];
  missing: string[];
  criticalMissing?: boolean;
}) {
  const total = matched.length + missing.length;
  return (
    <tr>
      <td className="px-2.5 py-2 align-top font-semibold text-[#14161c]">
        {label}
      </td>
      <td className="px-2.5 py-2 align-top font-medium text-[#1e6b34]">
        {matched.length > 0 ? matched.join(", ") : "—"}
      </td>
      <td
        className={`px-2.5 py-2 align-top ${
          criticalMissing && missing.length > 0
            ? "font-semibold text-[#b42318]"
            : "text-[#5d6270]"
        }`}
      >
        {missing.length > 0 ? missing.join(", ") : "ครบถ้วน"}
      </td>
      <td className="px-2 py-2 text-right align-top font-bold tabular-nums text-[#14161c]">
        {matched.length}/{total}
      </td>
    </tr>
  );
}
