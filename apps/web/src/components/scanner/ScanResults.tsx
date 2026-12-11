"use client";

import { useState } from "react";
import { Check, ChevronDown, ChevronUp, Copy, FileText, X } from "lucide-react";
import { saveScanHistory } from "@/lib/api";
import type { ScanReport, TipLevel } from "@/types/scan";

// Soft-skill names the API returns (apps/api ats_scorer SOFT_SKILL_ALIASES);
// anything else in matched/missing is treated as a hard skill.
const SOFT_SKILLS = new Set([
  "Communication",
  "Leadership",
  "Teamwork",
  "Collaboration",
  "Problem Solving",
  "Agile / Scrum",
  "Ownership",
  "Time Management",
  "Analytical Thinking",
]);

type SkillGroup = { name: string; desc: string; matched: string[]; missing: string[] };

function groupSkills(report: ScanReport): SkillGroup[] {
  if (report.hardSkills || report.softSkills) {
    const groups: SkillGroup[] = [];
    if (report.hardSkills) {
      groups.push({
        name: "Hard Skill",
        desc: "ทักษะเทคนิค",
        matched: report.hardSkills.matched,
        missing: report.hardSkills.missing,
      });
    }
    if (report.softSkills) {
      groups.push({
        name: "Soft Skill",
        desc: "ทักษะการทำงานร่วมกับคน",
        matched: report.softSkills.matched,
        missing: report.softSkills.missing,
      });
    }
    return groups.filter((g) => g.matched.length + g.missing.length > 0);
  }

  const { matched, missing } = report;
  if (matched === null || missing === null) return [];
  const isSoft = (s: string) => SOFT_SKILLS.has(s);
  return [
    {
      name: "Hard Skill",
      desc: "ทักษะเทคนิค",
      matched: matched.filter((s) => !isSoft(s)),
      missing: missing.filter((s) => !isSoft(s)),
    },
    {
      name: "Soft Skill",
      desc: "ทักษะการทำงานร่วมกับคน",
      matched: matched.filter(isSoft),
      missing: missing.filter(isSoft),
    },
  ].filter((g) => g.matched.length + g.missing.length > 0);
}

const card = "flex flex-col rounded-[14px] border border-line bg-white p-5";

const TIP_STYLE: Record<TipLevel, { label: string; cls: string }> = {
  important: { label: "สำคัญ", cls: "bg-bad-bg text-bad" },
  fix: { label: "ควรแก้", cls: "bg-warn-bg text-warn" },
  suggest: { label: "แนะนำ", cls: "bg-accent-soft text-accent" },
};

function verdict(score: number): string {
  if (score >= 85) return "ผ่านเกณฑ์ระดับดีมาก";
  if (score >= 70) return "ผ่านเกณฑ์ระดับดี";
  if (score >= 55) return "ผ่านเกณฑ์ระดับพอใช้";
  return "ยังไม่ผ่านเกณฑ์";
}

const RADIUS = 54;
const CIRC = 2 * Math.PI * RADIUS;

export function ScanResults({
  report,
  filename = "",
  jobTitle = "",
  readOnly = false,
}: {
  report: ScanReport;
  filename?: string;
  jobTitle?: string;
  readOnly?: boolean;
}) {
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [textExpanded, setTextExpanded] = useState(Boolean(report.ocrEngine));
  const [copiedText, setCopiedText] = useState(false);
  const { score, atsPassed, metrics, info, matched, missing, tips, extractedText, ocrEngine, ocrConfidence } = report;
  const skillGroups = groupSkills(report);
  // Design shows per-group Hard/Soft bars in place of the combined keyword bar.
  const bars =
    skillGroups.length > 0
      ? [
          ...skillGroups.map((g) => ({
            label: g.name,
            value: Math.round((100 * g.matched.length) / (g.matched.length + g.missing.length)),
          })),
          ...metrics.filter((m) => m.label !== "คีย์เวิร์ดและทักษะ"),
        ]
      : metrics;

  return (
    <div className="flex flex-col gap-4">
      {/* score */}
      <div className="flex flex-wrap items-center gap-7 rounded-[14px] border border-line bg-white p-6">
        <div className="relative size-33 shrink-0">
          <svg
            width="132"
            height="132"
            viewBox="0 0 132 132"
            role="img"
            aria-label={`คะแนนรวม ${score} จาก 100`}
          >
            <circle cx="66" cy="66" r={RADIUS} fill="none" stroke="var(--color-track)" strokeWidth="12" />
            <circle
              cx="66"
              cy="66"
              r={RADIUS}
              fill="none"
              stroke="var(--color-accent)"
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={CIRC}
              strokeDashoffset={CIRC * (1 - score / 100)}
              transform="rotate(-90 66 66)"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[34px] leading-none font-bold">{score}</span>
            <span className="text-xs text-muted">จาก 100</span>
          </div>
        </div>
        <div className="flex min-w-0 flex-[1_1_280px] flex-col gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-lg font-bold">{verdict(score)}</span>
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                atsPassed ? "bg-ok-bg text-ok" : "bg-warn-bg text-warn"
              }`}
            >
              {atsPassed ? "ผ่านเกณฑ์ ATS" : "ยังไม่ผ่านเกณฑ์ ATS"}
            </span>
          </div>
          {bars.map((m) => (
            <div
              key={m.label}
              className="grid grid-cols-[140px_minmax(0,1fr)_40px] items-center gap-3 text-[13px]"
            >
              <span className="text-ink-2">{m.label}</span>
              <div className="h-2 overflow-hidden rounded-full bg-track">
                <div className="h-full rounded-full bg-ink" style={{ width: `${m.value}%` }} />
              </div>
              <span className="text-right font-semibold">{m.value}</span>
            </div>
          ))}
        </div>
      </div>

      {/* extracted + skills */}
      <div className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
        <div className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">ข้อมูลที่ดึงได้</h2>
          <dl className="grid grid-cols-[110px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm">
            {info.map((row) => (
              <div key={row.label} className="contents">
                <dt className="text-muted">{row.label}</dt>
                <dd className="font-medium wrap-break-word">{row.value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">ทักษะเทียบกับเกณฑ์</h2>
          {matched === null || missing === null ? (
            <p className="text-sm text-muted">
              ยังไม่ได้ตั้งเกณฑ์ทักษะ ตั้งได้ที่เมนู “ตั้งค่าเกณฑ์”
            </p>
          ) : skillGroups.length === 0 ? (
            <p className="text-sm text-muted">ไม่พบทักษะที่ระบุในเกณฑ์</p>
          ) : (
            <>
              <div className="flex flex-wrap gap-3.5 text-xs text-muted">
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-[3px] border border-ok bg-ok-bg" aria-hidden />
                  ตรงตามเกณฑ์
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="size-2.5 rounded-[3px] border border-dashed border-warn bg-warn-bg" aria-hidden />
                  ยังขาด
                </span>
              </div>
              {skillGroups.map((g) => (
                <div key={g.name} className="flex flex-col gap-2.5 border-t border-line-soft pt-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-sm font-bold">
                      {g.name} <span className="text-xs font-normal text-muted">{g.desc}</span>
                    </span>
                    <span className="text-xs font-semibold text-ink-2">
                      ตรง {g.matched.length} จาก {g.matched.length + g.missing.length}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {g.matched.map((s) => (
                      <span
                        key={s}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-ok-bg px-2.5 py-1.5 text-[13px] font-medium text-ok"
                      >
                        <Check className="size-3" strokeWidth={3} aria-hidden />
                        {s}
                      </span>
                    ))}
                    {g.missing.map((s) => (
                      <span
                        key={s}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-warn-line bg-warn-bg px-2.5 py-1.5 text-[13px] font-medium text-warn"
                      >
                        <X className="size-3" strokeWidth={3} aria-hidden />
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </>
          )}
        </div>
      </div>

      {/* extracted full text inspector (especially helpful to verify every OCR character) */}
      {extractedText && extractedText.trim().length > 0 && (
        <ExtractedTextCard
          text={extractedText}
          ocrEngine={ocrEngine}
          ocrConfidence={ocrConfidence}
          expanded={textExpanded}
          onToggle={() => setTextExpanded((prev) => !prev)}
          copied={copiedText}
          onCopy={async () => {
            try {
              await navigator.clipboard.writeText(extractedText);
              setCopiedText(true);
              window.setTimeout(() => setCopiedText(false), 2000);
            } catch {
              // clipboard unavailable in restricted context
            }
          }}
        />
      )}

      {/* suggestions */}
      <div className={`${card} gap-1`}>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">คำแนะนำเพื่อปรับปรุง</h2>
          <span className="text-[13px] text-muted">{tips.length} รายการ</span>
        </div>
        {tips.length === 0 && (
          <p className="border-t border-line-soft py-3 text-sm text-muted">ไม่มีจุดที่ต้องแก้ เยี่ยมมาก</p>
        )}
        {tips.map((t, i) => (
          <div key={i} className="flex gap-3.5 border-t border-line-soft py-3">
            <span
              className={`h-fit shrink-0 rounded-md px-2 py-0.75 text-[11px] font-bold ${TIP_STYLE[t.level].cls}`}
            >
              {TIP_STYLE[t.level].label}
            </span>
            <div className="flex flex-col gap-0.5">
              <span className="text-sm font-semibold">{t.title}</span>
              <span className="text-[13px] leading-relaxed text-[#565B67]">{t.body}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="no-print flex flex-wrap items-center justify-end gap-3">
        {saveError && (
          <span role="alert" className="text-xs text-bad">
            {saveError}
          </span>
        )}
        <button
          type="button"
          onClick={() => window.print()}
          className="h-11 cursor-pointer rounded-[10px] border border-field bg-white px-4.5 text-sm font-medium hover:bg-page"
        >
          ดาวน์โหลดรายงาน PDF
        </button>
        {!readOnly && (
          <button
            type="button"
            disabled={saveState === "saving" || saveState === "saved"}
            onClick={async () => {
              setSaveState("saving");
              setSaveError(null);
              try {
                await saveScanHistory({
                  filename,
                  job_title: jobTitle,
                  report,
                });
                setSaveState("saved");
              } catch (err) {
                setSaveState("error");
                setSaveError(
                  err instanceof Error ? err.message : "ไม่สามารถบันทึกผู้สมัครได้"
                );
              }
            }}
            className={`inline-flex h-11 items-center gap-1.5 rounded-[10px] px-4.5 text-sm font-semibold transition-colors ${
              saveState === "saved"
                ? "cursor-default bg-ok-bg text-ok"
                : "cursor-pointer bg-ink text-white hover:bg-ink-2 disabled:cursor-wait disabled:opacity-70"
            }`}
          >
            {saveState === "saved" && <Check className="size-4" aria-hidden />}
            {saveState === "saving"
              ? "กำลังบันทึก..."
              : saveState === "saved"
              ? "บันทึกผู้สมัครแล้ว"
              : "บันทึกผู้สมัคร"}
          </button>
        )}
      </div>
    </div>
  );
}

function formatEngineBadge(engine: string): string {
  if (engine === "ppocr_v5") return "PP-OCRv5 Neural";
  if (engine.startsWith("hybrid:")) return `Hybrid Vision AI`;
  if (engine.startsWith("vlm_")) return "Vision AI";
  if (engine === "tesseract") return "Tesseract";
  return engine;
}

function ExtractedTextCard({
  text,
  ocrEngine,
  ocrConfidence,
  expanded,
  onToggle,
  copied,
  onCopy,
}: {
  text: string;
  ocrEngine?: string | null;
  ocrConfidence?: number | null;
  expanded: boolean;
  onToggle: () => void;
  copied: boolean;
  onCopy: () => void;
}) {
  const lines = text.split("\n").filter((ln) => ln.trim().length > 0);
  const charCount = text.length;

  return (
    <div className={`${card} gap-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <FileText className="size-4.5 text-ink-2" aria-hidden />
          <h2 className="text-base font-semibold">
            {ocrEngine ? "ข้อความที่อ่านได้จากภาพ (OCR)" : "ข้อความที่ดึงได้จากเอกสาร"}
          </h2>
          {ocrEngine && (
            <span className="rounded-md bg-accent-soft px-2 py-0.5 text-xs font-semibold text-accent tabular-nums">
              {formatEngineBadge(ocrEngine)}
              {typeof ocrConfidence === "number" && ` · ${(ocrConfidence * 100).toFixed(1)}%`}
            </span>
          )}
        </div>
        <div className="no-print flex items-center gap-2">
          <span className="text-xs text-muted tabular-nums">
            {lines.length} บรรทัด · {charCount.toLocaleString("th-TH")} ตัวอักษร
          </span>
          <button
            type="button"
            onClick={onCopy}
            className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-lg border border-field bg-white px-2.5 text-xs font-medium text-ink-2 transition-colors hover:bg-page focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:outline-none"
          >
            {copied ? (
              <>
                <Check className="size-3.5 text-ok" aria-hidden />
                คัดลอกแล้ว
              </>
            ) : (
              <>
                <Copy className="size-3.5" aria-hidden />
                คัดลอก
              </>
            )}
          </button>
          <button
            type="button"
            onClick={onToggle}
            aria-expanded={expanded}
            className="inline-flex h-8 cursor-pointer items-center gap-1 rounded-lg border border-field bg-white px-2.5 text-xs font-medium text-ink-2 transition-colors hover:bg-page focus-visible:ring-2 focus-visible:ring-accent/40 focus-visible:outline-none"
          >
            {expanded ? (
              <>
                ย่อ
                <ChevronUp className="size-3.5" aria-hidden />
              </>
            ) : (
              <>
                ดูทั้งหมด
                <ChevronDown className="size-3.5" aria-hidden />
              </>
            )}
          </button>
        </div>
      </div>

      <div
        className={`overflow-y-auto rounded-[10px] border border-line-soft bg-page/70 px-4 py-3 text-[14px] leading-[1.75] text-ink whitespace-pre-wrap break-words transition-[max-height] duration-200 ${
          expanded ? "max-h-[460px]" : "max-h-36"
        }`}
      >
        {text}
      </div>
    </div>
  );
}
