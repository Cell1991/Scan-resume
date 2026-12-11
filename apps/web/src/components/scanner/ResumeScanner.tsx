"use client";

import { useEffect, useRef, useState } from "react";
import {
  BookmarkCheck,
  Download,
  Loader2,
  Plus,
  RotateCw,
  Upload,
  X,
} from "lucide-react";
import { CustomSelect } from "@/components/ui/CustomSelect";
import { downloadCsvFile, formatFileMeta } from "@/lib/api";
import {
  DEFAULT_PROFILES,
  loadActiveCriteria,
  saveActiveProfileId,
  type CriteriaProfile,
} from "@/lib/criteriaStorage";
import {
  useScannerSession,
  type RankedCandidateEntry,
} from "@/lib/scannerSession";
import { ScanResults } from "./ScanResults";

const MAX_BATCH_FILES = 30;
const ACCEPTED = [".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];

function getCandidateDisplayName(entry: RankedCandidateEntry): string {
  const fromInfo = entry.report?.info.find((r) => r.label === "ชื่อผู้สมัคร")?.value;
  if (fromInfo && fromInfo !== "ไม่พบในส่วนหัว") return fromInfo;
  return entry.name;
}

function scoreChipClass(score: number, selected: boolean): string {
  if (score >= 75) {
    return selected ? "bg-ok text-white" : "bg-ok-bg text-ok";
  }
  if (score >= 55) {
    return selected ? "bg-accent text-white" : "bg-accent-soft text-accent";
  }
  return selected ? "bg-warn text-white" : "bg-warn-bg text-warn";
}

export function ResumeScanner() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [profiles, setProfiles] = useState<CriteriaProfile[]>(DEFAULT_PROFILES);
  const [defaultProfileId, setDefaultProfileId] = useState<string>(
    DEFAULT_PROFILES[0].id
  );

  const {
    entries,
    selectedEntry,
    activeResultTab,
    fileError,
    isScanningAny,
    getPreviewUrl,
    setSelectedId,
    setActiveResultTab,
    addFiles,
    removeEntry,
    clearAll,
    setEntryCriteria,
    syncCriteria,
    scanEntries,
    setEntrySaveStatus,
  } = useScannerSession();

  useEffect(() => {
    const loaded = loadActiveCriteria();
    setProfiles(loaded.profiles);
    setDefaultProfileId(loaded.activeProfile.id);
    void syncCriteria(loaded.profiles);
  }, [syncCriteria]);

  const defaultProfile =
    profiles.find((p) => p.id === defaultProfileId) ?? profiles[0];

  const profileOptions = profiles.map((p) => ({
    value: p.id,
    label: p.jobTitle,
  }));

  const doneEntries = entries.filter((e) => e.status === "done" && e.report);
  const hasMultipleDone = doneEntries.length >= 2;

  function handleAddFiles(incoming: FileList | File[] | null | undefined) {
    if (!incoming || incoming.length === 0) return;
    addFiles(Array.from(incoming), defaultProfile);
  }

  function handleInputChange(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = e.target.files ? Array.from(e.target.files) : [];
    e.target.value = "";
    if (picked.length > 0) {
      addFiles(picked, defaultProfile);
    }
  }

  function handleExportCsv() {
    if (doneEntries.length === 0) return;
    const headers = [
      "อันดับ",
      "ชื่อผู้สมัคร",
      "อายุ",
      "อีเมล",
      "ตำแหน่ง",
      "คะแนนรวม",
      "ผลการประเมิน",
      "ทักษะหลัก",
      "ประสบการณ์",
      "ไฟล์",
    ];
    const rows = doneEntries.map((entry) => {
      const report = entry.report!;
      const age = report.info.find((r) => r.label === "อายุ")?.value ?? "ไม่ระบุ";
      const email = report.info.find((r) => r.label === "อีเมล")?.value ?? "-";
      const dec = report.hrDecision;
      const mustTotal = dec
        ? dec.must_have_matched.length + dec.must_have_missing.length
        : 0;
      return [
        entry.rank ?? "-",
        getCandidateDisplayName(entry),
        age,
        email,
        entry.jobTitle,
        report.score,
        dec?.verdict_label ?? "-",
        mustTotal > 0 ? `${dec!.must_have_matched.length}/${mustTotal}` : "-",
        report.candidateProfile?.experience_label ?? "-",
        entry.name,
      ];
    });
    downloadCsvFile(headers, rows, "resume-ranking.csv");
  }

  const selectedFileUrl = selectedEntry ? getPreviewUrl(selectedEntry.id) : null;

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
      {/* LEFT: Soft Card — Upload + Ranked List + Per-Person Position */}
      <aside className="no-print flex min-w-0 flex-col gap-3 rounded-2xl border border-black/[0.06] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
        {entries.length === 0 ? (
          <>
            <div
              onDragEnter={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setDragging(true);
              }}
              onDragOver={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setDragging(true);
              }}
              onDragLeave={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setDragging(false);
              }}
              onDrop={(e) => {
                e.preventDefault();
                e.stopPropagation();
                setDragging(false);
                handleAddFiles(e.dataTransfer.files);
              }}
              className={`relative flex cursor-pointer select-none flex-col items-center gap-2 rounded-xl border-[1.5px] border-dashed px-4 py-8 text-center transition-colors focus-within:ring-2 focus-within:ring-accent/40 ${
                dragging
                  ? "border-accent bg-accent-soft"
                  : "border-[#C7D2FE] bg-[#F8FAFF] hover:border-accent/60"
              }`}
            >
              <input
                ref={inputRef}
                id="resume-file"
                type="file"
                multiple
                accept={ACCEPTED.join(",")}
                onChange={handleInputChange}
                aria-label="เลือกหรือวางไฟล์เรซูเม่"
                className="absolute inset-0 z-10 size-full cursor-pointer opacity-0"
              />
              <Upload className="size-6 text-accent" strokeWidth={1.8} aria-hidden />
              <span className="text-sm font-semibold text-ink">
                เลือกหรือวางไฟล์เรซูเม่
              </span>
              <span className="text-xs text-muted">
                PDF, DOCX, รูปภาพ · สูงสุด {MAX_BATCH_FILES} ไฟล์
              </span>
            </div>

            <div className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-muted">ตำแหน่ง</span>
              <CustomSelect
                ariaLabel="เลือกตำแหน่งเริ่มต้น"
                value={defaultProfile.id}
                options={profileOptions}
                onChange={(id) => {
                  setDefaultProfileId(id);
                  saveActiveProfileId(id);
                }}
              />
            </div>
          </>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <div
                onDragEnter={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setDragging(true);
                }}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setDragging(true);
                }}
                onDragLeave={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setDragging(false);
                }}
                onDrop={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setDragging(false);
                  handleAddFiles(e.dataTransfer.files);
                }}
                className={`relative flex h-9 flex-1 cursor-pointer select-none items-center justify-center gap-1.5 rounded-xl border border-dashed text-xs font-semibold transition-colors focus-within:ring-2 focus-within:ring-accent/40 ${
                  dragging
                    ? "border-accent bg-accent-soft text-accent"
                    : "border-black/15 bg-page/50 text-ink-2 hover:border-accent/50 hover:text-accent"
                }`}
              >
                <input
                  ref={inputRef}
                  id="resume-file"
                  type="file"
                  multiple
                  accept={ACCEPTED.join(",")}
                  onChange={handleInputChange}
                  aria-label="เพิ่มไฟล์เรซูเม่"
                  className="absolute inset-0 z-10 size-full cursor-pointer opacity-0"
                />
                <Plus className="size-3.5" aria-hidden />
                เพิ่มไฟล์
              </div>

              {hasMultipleDone && (
                <button
                  type="button"
                  onClick={handleExportCsv}
                  title="ส่งออกตาราง"
                  className="inline-flex h-9 cursor-pointer items-center gap-1 rounded-xl border border-black/10 bg-white px-2.5 text-xs font-medium text-ink-2 transition-colors hover:bg-page"
                >
                  <Download className="size-3.5 text-accent" aria-hidden />
                  ตาราง
                </button>
              )}

              <button
                type="button"
                disabled={isScanningAny}
                onClick={clearAll}
                className="inline-flex h-9 cursor-pointer items-center rounded-xl px-2.5 text-xs font-medium text-muted transition-colors hover:bg-bad-bg/60 hover:text-bad disabled:opacity-40"
              >
                ล้าง
              </button>
            </div>

            <div className="flex max-h-[62vh] flex-col gap-2 overflow-y-auto p-1">
              {entries.map((entry) => {
                const isSelected = selectedEntry?.id === entry.id;
                const displayName = getCandidateDisplayName(entry);
                const dec = entry.report?.hrDecision;
                const mustMatchedCount = dec ? dec.must_have_matched.length : 0;
                const mustTotal = dec
                  ? dec.must_have_matched.length + dec.must_have_missing.length
                  : 0;
                const assignedProfile =
                  profiles.find((p) => p.id === entry.criteriaId) ?? defaultProfile;

                return (
                  <div
                    key={entry.id}
                    onClick={() => setSelectedId(entry.id)}
                    role="button"
                    tabIndex={0}
                    aria-current={isSelected ? "true" : undefined}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelectedId(entry.id);
                      }
                    }}
                    className={`group flex cursor-pointer flex-col gap-2 rounded-xl p-3 transition-all outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${
                      isSelected
                        ? "bg-[#EDF2FF] ring-1.5 ring-accent/45 shadow-[0_2px_10px_rgba(35,71,200,0.08)]"
                        : "bg-page/45 ring-1 ring-black/[0.05] hover:bg-page/80"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      {hasMultipleDone && entry.rank && (
                        <span
                          className={`shrink-0 text-xs font-bold tabular-nums ${
                            isSelected ? "text-accent" : "text-muted"
                          }`}
                        >
                          #{entry.rank}
                        </span>
                      )}
                      <span
                        className={`min-w-0 flex-1 truncate text-sm font-semibold ${
                          isSelected ? "text-accent-dark" : "text-ink"
                        }`}
                      >
                        {displayName}
                      </span>

                      {entry.status === "scanning" && (
                        <Loader2
                          className="size-4 shrink-0 animate-spin text-accent"
                          aria-label="กำลังวิเคราะห์"
                        />
                      )}
                      {entry.status === "done" && entry.report && (
                        <div className="flex shrink-0 items-center gap-1.5">
                          {entry.saveStatus === "shortlisted" && (
                            <BookmarkCheck
                              className="size-4 text-ok"
                              aria-label="คัดเลือกแล้ว"
                            />
                          )}
                          <span
                            className={`rounded-lg px-2 py-0.5 text-xs font-bold tabular-nums ${scoreChipClass(
                              entry.report.score,
                              isSelected
                            )}`}
                          >
                            {entry.report.score}
                          </span>
                        </div>
                      )}
                      {entry.status === "error" && (
                        <span className="shrink-0 text-xs font-semibold text-bad">
                          ผิดพลาด
                        </span>
                      )}
                      {entry.status === "pending" && (
                        <span className="shrink-0 text-[11px] font-medium text-muted">
                          {formatFileMeta(entry).split(" · ")[0]}
                        </span>
                      )}

                      <button
                        type="button"
                        disabled={entry.status === "scanning"}
                        onClick={(e) => {
                          e.stopPropagation();
                          removeEntry(entry.id);
                        }}
                        aria-label={`ลบ ${displayName}`}
                        className="flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-md text-muted opacity-0 transition-opacity group-hover:opacity-100 focus:opacity-100 hover:bg-black/5 hover:text-bad disabled:opacity-30"
                      >
                        <X className="size-3.5" aria-hidden />
                      </button>
                    </div>

                    <div
                      className="flex items-center justify-between gap-2"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <CustomSelect
                        size="sm"
                        tone="tonal"
                        selectedCard={isSelected}
                        className="min-w-0 flex-1"
                        ariaLabel={`ตำแหน่งสำหรับ ${displayName}`}
                        disabled={entry.status === "scanning"}
                        value={assignedProfile.id}
                        options={profileOptions}
                        onChange={(id) => {
                          const picked = profiles.find((p) => p.id === id);
                          if (picked) {
                            setEntryCriteria(entry.id, picked);
                          }
                        }}
                      />

                      <span
                        className={`shrink-0 text-xs tabular-nums ${
                          isSelected ? "font-medium text-accent-dark/80" : "text-muted"
                        }`}
                      >
                        {entry.status === "done" && mustTotal > 0
                          ? `${mustMatchedCount}/${mustTotal}`
                          : entry.status === "done"
                          ? entry.report?.candidateProfile?.experience_label || ""
                          : formatFileMeta(entry).split(" · ")[1] ?? ""}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </>
        )}

        {fileError && (
          <p role="alert" className="text-xs text-bad">
            {fileError}
          </p>
        )}

        {entries.length > 0 && (
          <button
            type="button"
            onClick={() => scanEntries(profiles, defaultProfile, "force_all")}
            disabled={isScanningAny}
            className="flex h-10 cursor-pointer items-center justify-center gap-2 rounded-xl bg-page text-sm font-semibold text-ink-2 transition-all hover:bg-line disabled:cursor-not-allowed disabled:opacity-45"
          >
            {isScanningAny ? (
              <>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                กำลังวิเคราะห์ทีละไฟล์…
              </>
            ) : (
              <>
                <RotateCw className="size-4" aria-hidden />
                สแกนซ้ำ
              </>
            )}
          </button>
        )}
      </aside>

      {/* RIGHT: Focused Candidate View */}
      <section aria-live="polite" className="flex min-w-0 flex-col gap-4">
        {!selectedEntry && (
          <div className="flex flex-col items-center justify-center gap-1.5 rounded-2xl border border-black/[0.06] bg-white px-6 py-20 text-center shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
            <div className="text-base font-semibold text-ink">
              ยังไม่ได้เลือกไฟล์เรซูเม่
            </div>
            <p className="text-sm text-muted">
              เลือกไฟล์ทางซ้ายเพื่อเริ่มประเมินผู้สมัคร
            </p>
          </div>
        )}

        {selectedEntry?.status === "pending" && (
          <div className="flex flex-col items-center justify-center gap-1.5 rounded-2xl border border-black/[0.06] bg-white px-6 py-20 text-center shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
            <div className="text-base font-semibold text-ink">
              {selectedEntry.name}
            </div>
            <p className="text-sm text-muted">{selectedEntry.jobTitle}</p>
          </div>
        )}

        {selectedEntry?.status === "scanning" && (
          <div className="flex flex-col items-center justify-center gap-3 rounded-2xl border border-black/[0.06] bg-white px-6 py-20 text-center shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
            <Loader2 className="size-6 animate-spin text-accent" aria-hidden />
            <div className="text-sm font-medium text-ink-2">
              กำลังวิเคราะห์สำหรับตำแหน่ง {selectedEntry.jobTitle}…
            </div>
          </div>
        )}

        {selectedEntry?.status === "error" && (
          <div
            role="alert"
            className="flex flex-col items-center gap-1.5 rounded-2xl border border-bad/25 bg-bad-bg px-6 py-16 text-center"
          >
            <div className="text-base font-semibold text-bad">
              ไม่สามารถวิเคราะห์ {selectedEntry.name} ได้
            </div>
            <p className="text-sm text-muted">{selectedEntry.error}</p>
          </div>
        )}

        {selectedEntry?.status === "done" && selectedEntry.report && (
          <ScanResults
            key={selectedEntry.id}
            report={selectedEntry.report}
            filename={selectedEntry.name}
            jobTitle={selectedEntry.jobTitle}
            fileUrl={selectedFileUrl}
            activeTab={activeResultTab}
            onTabChange={setActiveResultTab}
            initialSaveStatus={selectedEntry.saveStatus}
            onSavedStatusChange={(st) => setEntrySaveStatus(selectedEntry.id, st)}
          />
        )}
      </section>
    </div>
  );
}
