"use client";

import { useEffect, useState } from "react";
import {
  BookmarkCheck,
  Check,
  Copy,
  ExternalLink,
  Eye,
  Printer,
  Sparkles,
  Star,
  X,
} from "lucide-react";
import { recommendJobsFromText, saveScanHistory } from "@/lib/api";
import type { ResultTab, SingleSaveStatus } from "@/lib/scannerSession";
import type {
  CandidateStatus,
  HrVerdict,
  RecommendedJobItem,
  ScanInfoRow,
  ScanReport,
  SkillEvidenceItem,
  TipLevel,
} from "@/types/scan";
import { ResumePreviewModal } from "./ResumePreviewModal";

const card =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";

const TIP_STYLE: Record<TipLevel, { label: string; cls: string }> = {
  important: { label: "สำคัญ", cls: "bg-bad-bg text-bad" },
  fix: { label: "ควรแก้", cls: "bg-warn-bg text-warn" },
  suggest: { label: "แนะนำ", cls: "bg-accent-soft text-accent" },
};

const VERDICT_STYLE: Record<
  HrVerdict,
  { badgeCls: string; ringColor: string; label: string }
> = {
  strong_match: {
    badgeCls: "bg-ok-bg text-ok",
    ringColor: "var(--color-ok)",
    label: "แนะนำสัมภาษณ์",
  },
  consider: {
    badgeCls: "bg-accent-soft text-accent",
    ringColor: "var(--color-accent)",
    label: "น่าสนใจ",
  },
  not_recommended: {
    badgeCls: "bg-warn-bg text-warn",
    ringColor: "var(--color-warn)",
    label: "ยังไม่ตรงเกณฑ์",
  },
};

const SENIORITY_TH: Record<string, string> = {
  Senior: "ระดับอาวุโส",
  "Mid-Level": "ระดับกลาง",
  Junior: "ระดับเริ่มต้น",
};

function fallbackVerdict(score: number): {
  badgeCls: string;
  ringColor: string;
  label: string;
} {
  if (score >= 75) return VERDICT_STYLE.strong_match;
  if (score >= 55) return VERDICT_STYLE.consider;
  return VERDICT_STYLE.not_recommended;
}

function normalizeInfoRows(rows: ScanInfoRow[]): ScanInfoRow[] {
  const out: ScanInfoRow[] = [];
  for (const row of rows) {
    if (
      row.label === "ระบบ OCR" ||
      row.label === "วิธีอ่านข้อความ" ||
      row.label === "วิธีอ่านเอกสาร" ||
      row.label === "ความแม่นยำการอ่าน"
    ) {
      continue;
    }
    const labelMap: Record<string, string> = {
      ชื่อผู้สมัคร: "ชื่อ-นามสกุล",
      เบอร์โทร: "เบอร์โทรศัพท์",
      "จำนวนหน้า / คำ": "ความยาวเอกสาร",
      ภาษาเอกสาร: "ภาษาที่ใช้",
    };
    out.push({
      label: labelMap[row.label] ?? row.label,
      value: row.value,
    });
  }
  return out;
}

const RADIUS = 52;
const CIRC = 2 * Math.PI * RADIUS;

export function ScanResults({
  report,
  filename = "",
  jobTitle = "",
  fileUrl = null,
  readOnly = false,
  activeTab: controlledActiveTab,
  onTabChange,
  initialSaveStatus,
  onSavedStatusChange,
  onSelectRecommendedJob,
}: {
  report: ScanReport;
  filename?: string;
  jobTitle?: string;
  fileUrl?: string | null;
  readOnly?: boolean;
  activeTab?: ResultTab;
  onTabChange?: (tab: ResultTab) => void;
  initialSaveStatus?: SingleSaveStatus;
  onSavedStatusChange?: (status: "saved" | "shortlisted") => void;
  onSelectRecommendedJob?: (jobId: string, position: string) => void;
}) {
  const [internalTab, setInternalTab] = useState<ResultTab>("overview");
  const [selectedSkill, setSelectedSkill] = useState<string | null>(null);
  const [copiedQuestions, setCopiedQuestions] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [aiJobs, setAiJobs] = useState<RecommendedJobItem[]>([]);
  const [aiJobsLoading, setAiJobsLoading] = useState(false);
  const [saveState, setSaveState] = useState<
    "idle" | "saving" | "saved" | "shortlisted" | "error"
  >(initialSaveStatus ?? "idle");
  const [saveError, setSaveError] = useState<string | null>(null);

  const activeTab = controlledActiveTab ?? internalTab;

  function setActiveTab(tab: ResultTab) {
    setInternalTab(tab);
    onTabChange?.(tab);
  }

  useEffect(() => {
    if (initialSaveStatus && saveState !== "saving") {
      setSaveState(initialSaveStatus);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialSaveStatus]);

  useEffect(() => {
    const raw = report.extractedText?.trim();
    if (!raw || raw.length < 30) {
      setAiJobs([]);
      return;
    }
    let cancelled = false;
    setAiJobsLoading(true);
    recommendJobsFromText(raw, 4, jobTitle, false)
      .then((res) => {
        if (!cancelled) {
          setAiJobs(res.available ? res.items : []);
        }
      })
      .catch(() => {
        if (!cancelled) setAiJobs([]);
      })
      .finally(() => {
        if (!cancelled) setAiJobsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [report.extractedText, jobTitle]);

  const { score, metrics, info, tips, hrDecision, candidateProfile } = report;

  const candidateName =
    info.find((r) => r.label === "ชื่อผู้สมัคร")?.value || filename || "ผู้สมัคร";
  const candidateAge = info.find((r) => r.label === "อายุ")?.value;
  const candidateEmail = info.find((r) => r.label === "อีเมล")?.value;
  const cleanInfo = normalizeInfoRows(info);

  const verdictStyle = hrDecision
    ? VERDICT_STYLE[hrDecision.verdict]
    : fallbackVerdict(score);

  const mustTotal = hrDecision
    ? hrDecision.must_have_matched.length + hrDecision.must_have_missing.length
    : 0;
  const mustPct =
    mustTotal > 0 && hrDecision
      ? Math.round((100 * hrDecision.must_have_matched.length) / mustTotal)
      : null;

  const hardGroup = report.hardSkills;
  const softGroup = report.softSkills;
  const hardTotal = hardGroup ? hardGroup.matched.length + hardGroup.missing.length : 0;
  const softTotal = softGroup ? softGroup.matched.length + softGroup.missing.length : 0;

  const impactMetric = metrics.find(
    (m) => m.label === "การเล่าผลงาน" || m.label === "Action Verbs และผลลัพธ์"
  );

  // Document structure (ATS layout) has 0% weight in overall score — shown only in its own tab
  const heroBars: { label: string; value: number }[] = [];
  if (mustPct !== null) {
    heroBars.push({ label: "ทักษะหลัก", value: mustPct });
  } else if (hardTotal > 0 && hardGroup) {
    heroBars.push({
      label: "ทักษะเฉพาะทาง",
      value: Math.round((100 * hardGroup.matched.length) / hardTotal),
    });
  }
  if (softTotal > 0 && softGroup) {
    heroBars.push({
      label: "ทักษะการทำงาน",
      value: Math.round((100 * softGroup.matched.length) / softTotal),
    });
  }
  if (impactMetric) {
    heroBars.push({ label: "การเล่าผลงาน", value: impactMetric.value });
  }

  const evidenceMap = new Map<string, SkillEvidenceItem>();
  for (const item of hrDecision?.skill_evidence ?? []) {
    evidenceMap.set(item.skill.toLowerCase(), item);
  }
  const activeEvidence = selectedSkill
    ? evidenceMap.get(selectedSkill.toLowerCase()) ?? null
    : null;

  const questions = hrDecision?.interview_questions ?? [];

  async function handleSave(status: CandidateStatus) {
    setSaveState("saving");
    setSaveError(null);
    try {
      await saveScanHistory({
        filename,
        job_title: jobTitle,
        status,
        report,
      });
      const nextStatus = status === "shortlisted" ? "shortlisted" : "saved";
      setSaveState(nextStatus);
      onSavedStatusChange?.(nextStatus);
    } catch (err) {
      setSaveState("error");
      setSaveError(
        err instanceof Error ? err.message : "ไม่สามารถบันทึกผู้สมัครได้"
      );
    }
  }

  async function copyAllQuestions() {
    if (questions.length === 0) return;
    const text = questions
      .map(
        (q, idx) =>
          `${idx + 1}. [${q.tag}] ${q.question}\n   แนวทางฟังคำตอบ — ${q.hint}`
      )
      .join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopiedQuestions(true);
      window.setTimeout(() => setCopiedQuestions(false), 2000);
    } catch {
      // clipboard unavailable
    }
  }

  const hasLinks = Boolean(
    candidateProfile &&
      (candidateProfile.github_url ||
        candidateProfile.linkedin_url ||
        candidateProfile.portfolio_urls.length > 0)
  );

  const seniorityLabel = candidateProfile
    ? SENIORITY_TH[candidateProfile.seniority_level] ??
      candidateProfile.seniority_level
    : undefined;

  return (
    <div className="flex flex-col gap-5">
      {/* 1. DECISION HERO CARD */}
      <div className="flex flex-col gap-5 rounded-2xl border border-black/[0.06] bg-white p-6 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
        {/* Candidate Identity + Actions */}
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line-soft pb-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-baseline gap-2">
              <h2 className="text-xl font-bold tracking-tight text-ink">
                {candidateName}
              </h2>
              {candidateAge && candidateAge !== "ไม่ระบุ" && (
                <span className="text-sm font-medium text-muted">{candidateAge}</span>
              )}
            </div>
            <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-sm text-muted">
              {jobTitle && <span className="font-medium text-accent">{jobTitle}</span>}
              {jobTitle && candidateEmail && candidateEmail !== "ไม่พบ" && (
                <span aria-hidden>·</span>
              )}
              {candidateEmail && candidateEmail !== "ไม่พบ" && (
                <span>{candidateEmail}</span>
              )}
            </div>
          </div>

          <div className="no-print flex flex-wrap items-center gap-2">
            {saveError && (
              <span role="alert" className="text-xs text-bad">
                {saveError}
              </span>
            )}
            {fileUrl && (
              <button
                type="button"
                onClick={() => setPreviewOpen(true)}
                className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl border border-black/10 bg-white px-3 text-sm font-medium text-ink-2 transition-colors hover:bg-page"
              >
                <Eye className="size-4" aria-hidden />
                ดูต้นฉบับ
              </button>
            )}
            <button
              type="button"
              onClick={() => window.print()}
              title="พิมพ์หรือบันทึกเป็นไฟล์ PDF"
              aria-label="พิมพ์หรือบันทึกเป็นไฟล์ PDF"
              className="flex size-9 cursor-pointer items-center justify-center rounded-xl border border-black/10 bg-white text-ink-2 transition-colors hover:bg-page"
            >
              <Printer className="size-4" aria-hidden />
            </button>
            {!readOnly && (
              <button
                type="button"
                disabled={saveState === "saving" || saveState === "shortlisted"}
                onClick={() => handleSave("shortlisted")}
                className={`inline-flex h-9 items-center gap-1.5 rounded-xl px-4 text-sm font-semibold transition-all ${
                  saveState === "shortlisted"
                    ? "cursor-default bg-ok-bg text-ok"
                    : "cursor-pointer bg-accent text-white shadow-[0_2px_8px_rgba(35,71,200,0.20)] hover:bg-accent-dark disabled:cursor-wait disabled:opacity-70"
                }`}
              >
                <BookmarkCheck className="size-4" aria-hidden />
                {saveState === "saving"
                  ? "กำลังบันทึก…"
                  : saveState === "shortlisted"
                  ? "คัดเลือกแล้ว"
                  : "คัดเลือกผู้สมัคร"}
              </button>
            )}
          </div>
        </div>

        {/* Score Ring + Verdict + 1-Line Summary + 3 Bars */}
        <div className="flex flex-wrap items-center gap-8 py-1">
          <div className="relative size-[124px] shrink-0">
            <svg
              width="124"
              height="124"
              viewBox="0 0 124 124"
              role="img"
              aria-label={`คะแนนรวม ${score} จาก 100`}
            >
              <circle
                cx="62"
                cy="62"
                r={RADIUS}
                fill="none"
                stroke="var(--color-track)"
                strokeWidth="10"
              />
              <circle
                cx="62"
                cy="62"
                r={RADIUS}
                fill="none"
                stroke={verdictStyle.ringColor}
                strokeWidth="10"
                strokeLinecap="round"
                strokeDasharray={CIRC}
                strokeDashoffset={CIRC * (1 - score / 100)}
                transform="rotate(-90 62 62)"
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-[34px] leading-none font-bold tabular-nums">
                {score}
              </span>
              <span className="mt-1 text-xs text-muted">คะแนน</span>
            </div>
          </div>

          <div className="flex min-w-0 flex-[1_1_280px] flex-col gap-3.5">
            <div>
              <span
                className={`inline-flex items-center rounded-full px-3 py-1 text-xs font-semibold ${verdictStyle.badgeCls}`}
              >
                {verdictStyle.label}
              </span>
            </div>

            {hrDecision?.summary && (
              <p className="text-[15px] leading-[1.6] text-ink-2">
                {hrDecision.summary}
              </p>
            )}

            <div className="flex flex-col gap-2">
              {heroBars.map((m) => (
                <div
                  key={m.label}
                  className="grid grid-cols-[120px_minmax(0,1fr)_32px] items-center gap-3 text-[13px]"
                >
                  <span className="truncate text-muted">{m.label}</span>
                  <div className="h-1.5 overflow-hidden rounded-full bg-track">
                    <div
                      className="h-full rounded-full bg-ink/85 transition-[width] duration-300"
                      style={{ width: `${m.value}%` }}
                    />
                  </div>
                  <span className="text-right font-semibold tabular-nums">
                    {m.value}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Quiet 4-Column Metadata Strip */}
        {candidateProfile && (
          <div className="grid grid-cols-2 gap-4 border-t border-line-soft pt-4 sm:grid-cols-4">
            <QuietFact
              label="ประสบการณ์"
              value={candidateProfile.experience_label}
              sub={seniorityLabel}
            />
            <QuietFact
              label="การศึกษา"
              value={candidateProfile.education || "ไม่ระบุ"}
              sub={
                candidateProfile.gpax
                  ? `เกรดเฉลี่ย ${candidateProfile.gpax}`
                  : undefined
              }
            />
            <QuietFact
              label="ภาษา"
              value={
                candidateProfile.languages.length > 0
                  ? candidateProfile.languages.join(" · ")
                  : "ไม่ระบุ"
              }
            />
            <div className="min-w-0">
              <div className="text-xs text-muted">ลิงก์ผลงาน</div>
              {hasLinks ? (
                <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
                  {candidateProfile.github_url && (
                    <a
                      href={candidateProfile.github_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-sm font-medium text-accent hover:underline"
                    >
                      GitHub
                      <ExternalLink className="size-3" aria-hidden />
                    </a>
                  )}
                  {candidateProfile.linkedin_url && (
                    <a
                      href={candidateProfile.linkedin_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-sm font-medium text-accent hover:underline"
                    >
                      LinkedIn
                      <ExternalLink className="size-3" aria-hidden />
                    </a>
                  )}
                  {candidateProfile.portfolio_urls.slice(0, 1).map((url) => (
                    <a
                      key={url}
                      href={url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-sm font-medium text-accent hover:underline"
                    >
                      เว็บไซต์ผลงาน
                      <ExternalLink className="size-3" aria-hidden />
                    </a>
                  ))}
                </div>
              ) : (
                <div className="mt-0.5 text-sm text-muted">—</div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* 2. SOFT SEGMENTED TABS */}
      <div
        role="tablist"
        aria-label="รายละเอียดผู้สมัคร"
        className="no-print inline-flex w-fit flex-wrap gap-1 rounded-xl bg-black/[0.045] p-1"
      >
        <SegmentedTab
          active={activeTab === "overview"}
          onClick={() => setActiveTab("overview")}
          label="ข้อมูลและทักษะ"
        />
        <SegmentedTab
          active={activeTab === "interview"}
          onClick={() => setActiveTab("interview")}
          label="แนวทางสัมภาษณ์"
          count={questions.length}
        />
        <SegmentedTab
          active={activeTab === "ats"}
          onClick={() => setActiveTab("ats")}
          label="โครงสร้างเอกสาร"
          count={tips.length}
        />
      </div>

      {/* TAB 1: PROFILE INFO & SKILLS + ASYNC AI JOB RECOMMENDATIONS */}
      {activeTab === "overview" && (
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(280px,0.95fr)_minmax(320px,1.25fr)]">
            <div className={`${card} gap-3`}>
              <h3 className="text-[15px] font-semibold text-ink">ข้อมูลผู้สมัคร</h3>
              <dl className="grid grid-cols-[96px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm">
                {cleanInfo.map((row) => (
                  <div key={row.label} className="contents">
                    <dt className="text-muted">{row.label}</dt>
                    <dd className="min-w-0 font-medium text-ink">
                      {row.value}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>

            <div className={`${card} gap-4`}>
              <h3 className="text-[15px] font-semibold text-ink">
                ทักษะเทียบกับเกณฑ์
              </h3>

              {!hrDecision && !hardGroup && !softGroup ? (
                <p className="text-sm text-muted">
                  ยังไม่ได้กำหนดเกณฑ์ทักษะ
                </p>
              ) : (
                <div className="flex flex-col gap-4">
                  {hrDecision &&
                    hrDecision.must_have_matched.length +
                      hrDecision.must_have_missing.length >
                      0 && (
                      <SkillTierSection
                        title="ทักษะหลักที่ต้องมี"
                        icon={
                          <Star
                            className="size-3.5 fill-accent text-accent"
                            aria-hidden
                          />
                        }
                        matched={hrDecision.must_have_matched}
                        missing={hrDecision.must_have_missing}
                        missingTone="critical"
                        selectedSkill={selectedSkill}
                        evidenceMap={evidenceMap}
                        onSelectSkill={(s) =>
                          setSelectedSkill((prev) => (prev === s ? null : s))
                        }
                      />
                    )}

                  {hrDecision &&
                    hrDecision.nice_to_have_matched.length +
                      hrDecision.nice_to_have_missing.length >
                      0 && (
                      <SkillTierSection
                        title="ทักษะเสริม"
                        matched={hrDecision.nice_to_have_matched}
                        missing={hrDecision.nice_to_have_missing}
                        missingTone="neutral"
                        selectedSkill={selectedSkill}
                        evidenceMap={evidenceMap}
                        onSelectSkill={(s) =>
                          setSelectedSkill((prev) => (prev === s ? null : s))
                        }
                      />
                    )}

                  {softGroup && softTotal > 0 && (
                    <SkillTierSection
                      title="ทักษะการทำงาน"
                      matched={softGroup.matched}
                      missing={softGroup.missing}
                      missingTone="neutral"
                      selectedSkill={selectedSkill}
                      evidenceMap={evidenceMap}
                      onSelectSkill={(s) =>
                        setSelectedSkill((prev) => (prev === s ? null : s))
                      }
                    />
                  )}

                  {activeEvidence && (
                    <div className="rounded-xl bg-[#F4F7FF] p-3.5 ring-1 ring-accent/20">
                      <div className="mb-1.5 flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-accent">
                          หลักฐาน “{activeEvidence.skill}”
                        </span>
                        <button
                          type="button"
                          onClick={() => setSelectedSkill(null)}
                          aria-label="ปิดข้อความอ้างอิง"
                          className="cursor-pointer rounded p-0.5 text-accent/70 hover:bg-accent/10 hover:text-accent"
                        >
                          <X className="size-3.5" aria-hidden />
                        </button>
                      </div>
                      <ul className="flex flex-col gap-1.5 text-[13px] leading-relaxed text-ink-2">
                        {activeEvidence.snippets.map((sn, i) => (
                          <li key={i} className="rounded-lg bg-white px-3 py-2">
                            “{sn}”
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {(aiJobsLoading || aiJobs.length > 0) && (
            <div className={`${card} gap-3`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="size-4 text-accent" aria-hidden />
                  <h3 className="text-[15px] font-semibold text-ink">
                    ตำแหน่งงานอื่นที่เหมาะกับผู้สมัครรายนี้
                  </h3>
                </div>
                {onSelectRecommendedJob && aiJobs.length > 0 && (
                  <span className="text-xs text-muted">คลิกเพื่อลองเทียบเกณฑ์</span>
                )}
              </div>

              {aiJobsLoading && aiJobs.length === 0 ? (
                <div className="grid gap-2.5 sm:grid-cols-2">
                  <div className="h-14 animate-pulse rounded-xl bg-page" />
                  <div className="h-14 animate-pulse rounded-xl bg-page" />
                </div>
              ) : (
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {aiJobs.map((job, idx) => {
                    const subtitle =
                      [job.must_summary, job.matched_preview]
                        .filter(Boolean)
                        .join(" · ") || "ตรงกับทักษะหลักของผู้สมัคร";
                    const pct = Math.round(job.final_score);
                    const scoreTone =
                      pct >= 75
                        ? "bg-ok-bg text-ok"
                        : "bg-accent-soft text-accent";
                    const inner = (
                      <>
                        <div className="min-w-0 flex-1 text-left">
                          <div className="truncate text-sm font-semibold text-ink">
                            {job.position}
                          </div>
                          <div className="mt-0.5 truncate text-xs text-muted">
                            {subtitle}
                          </div>
                        </div>
                        <span
                          className={`shrink-0 rounded-lg px-2.5 py-1 text-xs font-bold tabular-nums ${scoreTone}`}
                        >
                          {pct}%
                        </span>
                      </>
                    );

                    if (onSelectRecommendedJob) {
                      return (
                        <button
                          key={`${job.job_id}-${idx}`}
                          type="button"
                          title={`ประเมินผู้สมัครในตำแหน่ง ${job.position}`}
                          onClick={() =>
                            onSelectRecommendedJob(job.job_id, job.position)
                          }
                          className="flex cursor-pointer items-center justify-between gap-3 rounded-xl bg-page/60 px-3.5 py-2.5 ring-1 ring-black/[0.04] transition-all hover:bg-[#EDF2FF] hover:ring-accent/35"
                        >
                          {inner}
                        </button>
                      );
                    }

                    return (
                      <div
                        key={`${job.job_id}-${idx}`}
                        className="flex items-center justify-between gap-3 rounded-xl bg-page/60 px-3.5 py-2.5 ring-1 ring-black/[0.04]"
                      >
                        {inner}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: INTERVIEW GUIDE */}
      {activeTab === "interview" && (
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 md:grid-cols-2">
            <div className={`${card} gap-2.5`}>
              <h3 className="text-[15px] font-semibold text-ink">จุดแข็งเด่น</h3>
              <ul className="flex flex-col gap-2 text-[14px] leading-[1.65] text-ink-2">
                {(hrDecision?.strengths ?? []).length > 0 ? (
                  hrDecision!.strengths.map((s, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span
                        className="mt-2.5 size-1.5 shrink-0 rounded-full bg-ok"
                        aria-hidden
                      />
                      <span>{s}</span>
                    </li>
                  ))
                ) : (
                  <li className="text-muted">—</li>
                )}
              </ul>
            </div>

            <div className={`${card} gap-2.5`}>
              <h3 className="text-[15px] font-semibold text-ink">
                จุดสังเกตที่ควรถามเพิ่ม
              </h3>
              <ul className="flex flex-col gap-2 text-[14px] leading-[1.65] text-ink-2">
                {(hrDecision?.red_flags ?? []).length > 0 ? (
                  hrDecision!.red_flags.map((flag, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <span
                        className="mt-2.5 size-1.5 shrink-0 rounded-full bg-warn"
                        aria-hidden
                      />
                      <span>{flag}</span>
                    </li>
                  ))
                ) : (
                  <li className="text-ok">ไม่พบจุดเสี่ยงสำคัญในเบื้องต้น</li>
                )}
              </ul>
            </div>
          </div>

          <div className={`${card} gap-3`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-[15px] font-semibold text-ink">
                คำถามสัมภาษณ์แนะนำ
              </h3>
              {questions.length > 0 && (
                <button
                  type="button"
                  onClick={copyAllQuestions}
                  className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-accent hover:underline"
                >
                  {copiedQuestions ? (
                    <>
                      <Check className="size-3.5 text-ok" aria-hidden />
                      คัดลอกแล้ว
                    </>
                  ) : (
                    <>
                      <Copy className="size-3.5" aria-hidden />
                      คัดลอกทั้งหมด
                    </>
                  )}
                </button>
              )}
            </div>

            {questions.length === 0 ? (
              <p className="text-sm text-muted">—</p>
            ) : (
              <ol className="divide-y divide-line-soft">
                {questions.map((q, idx) => (
                  <li
                    key={idx}
                    className="flex flex-col gap-1 py-3.5 first:pt-1 last:pb-0"
                  >
                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                      <span className="font-bold text-ink tabular-nums">
                        #{idx + 1}
                      </span>
                      <span className="font-medium text-accent">{q.tag}</span>
                      <span>· {q.topic}</span>
                    </div>
                    <p className="text-[15px] leading-[1.65] font-medium text-ink">
                      {q.question}
                    </p>
                    <p className="text-[13px] leading-relaxed text-muted">
                      แนวทางฟังคำตอบ — {q.hint}
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: DOCUMENT STRUCTURE & TIPS */}
      {activeTab === "ats" && (
        <div className={`${card} gap-1`}>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-[15px] font-semibold text-ink">
              โครงสร้างเอกสาร
            </h3>
            <span className="text-xs text-muted tabular-nums">
              {tips.length} รายการ
            </span>
          </div>
          {tips.length === 0 && (
            <p className="border-t border-line-soft py-3 text-sm text-muted">
              โครงสร้างเอกสารเรียบร้อยดี
            </p>
          )}
          {tips.map((t, i) => (
            <div
              key={i}
              className="flex gap-3.5 border-t border-line-soft py-3"
            >
              <span
                className={`h-fit shrink-0 rounded-md px-2 py-0.5 text-xs font-semibold ${TIP_STYLE[t.level].cls}`}
              >
                {TIP_STYLE[t.level].label}
              </span>
              <div className="flex flex-col gap-0.5">
                <span className="text-sm font-semibold text-ink">{t.title}</span>
                <span className="text-[14px] leading-[1.65] text-[#565B67]">
                  {t.body}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      <ResumePreviewModal
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        fileUrl={fileUrl}
        filename={filename}
      />
    </div>
  );
}

function QuietFact({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <div className="min-w-0">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-0.5 text-sm font-semibold text-ink">
        {value}
      </div>
      {sub && <div className="text-xs text-muted">{sub}</div>}
    </div>
  );
}

function SegmentedTab({
  active,
  onClick,
  label,
  count,
}: {
  active: boolean;
  onClick: () => void;
  label: string;
  count?: number;
}) {
  return (
    <button
      type="button"
      role="tab"
      aria-selected={active}
      onClick={onClick}
      className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-semibold transition-all ${
        active
          ? "bg-white text-ink shadow-[0_1px_2px_rgba(15,23,42,0.08)]"
          : "text-muted hover:text-ink-2"
      }`}
    >
      <span>{label}</span>
      {typeof count === "number" && count > 0 && (
        <span className="text-xs font-medium text-muted tabular-nums">
          {count}
        </span>
      )}
    </button>
  );
}

function SkillTierSection({
  title,
  icon,
  matched,
  missing,
  missingTone,
  selectedSkill,
  evidenceMap,
  onSelectSkill,
}: {
  title: string;
  icon?: React.ReactNode;
  matched: string[];
  missing: string[];
  missingTone: "critical" | "neutral";
  selectedSkill: string | null;
  evidenceMap: Map<string, SkillEvidenceItem>;
  onSelectSkill: (skill: string) => void;
}) {
  const total = matched.length + missing.length;
  return (
    <div className="flex flex-col gap-2 border-t border-line-soft pt-3 first:border-t-0 first:pt-0">
      <div className="flex items-baseline justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
          {icon}
          {title}
        </span>
        <span className="text-xs font-medium text-muted tabular-nums">
          {matched.length}/{total}
        </span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {matched.map((s) => {
          const hasEvidence = evidenceMap.has(s.toLowerCase());
          const isSelected = selectedSkill?.toLowerCase() === s.toLowerCase();
          return (
            <button
              key={s}
              type="button"
              disabled={!hasEvidence}
              onClick={() => hasEvidence && onSelectSkill(s)}
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[13px] font-medium transition-all ${
                isSelected
                  ? "bg-ok text-white"
                  : "bg-ok-bg text-ok hover:brightness-95"
              } ${hasEvidence ? "cursor-pointer" : "cursor-default"}`}
            >
              <Check className="size-3" strokeWidth={2.5} aria-hidden />
              {s}
            </button>
          );
        })}
        {missing.map((s) => (
          <span
            key={s}
            className={`inline-flex items-center rounded-lg px-2.5 py-1 text-[13px] font-medium ${
              missingTone === "critical"
                ? "bg-bad-bg text-bad"
                : "bg-page text-muted"
            }`}
          >
            {missingTone === "critical" ? `ขาด ${s}` : s}
          </span>
        ))}
      </div>
    </div>
  );
}
