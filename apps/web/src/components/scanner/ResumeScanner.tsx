"use client";

import { useEffect, useRef, useState } from "react";
import {
  BookmarkCheck,
  Loader2,
  Plus,
  RotateCw,
  Upload,
  X,
} from "lucide-react";
import { RolePicker } from "@/components/ui/RolePicker";
import { formatFileMeta } from "@/lib/api";
import {
  JOB_CATEGORY_ORDER,
  fetchAndCacheCompanyProfiles,
  loadActiveCriteria,
  loadActiveProfileId,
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
  const [profiles, setProfiles] = useState<CriteriaProfile[]>([]);
  const [defaultProfileId, setDefaultProfileId] = useState<string>("");
  const [multiSelectedIds, setMultiSelectedIds] = useState<string[]>([]);
  const lastAnchorIdRef = useRef<string | null>(null);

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
    sortByScore,
    setEntryCriteria,
    setMultipleEntriesCriteria,
    syncCriteria,
    scanEntries,
    setEntrySaveStatus,
  } = useScannerSession();

  useEffect(() => {
    const loaded = loadActiveCriteria();
    if (loaded.profiles.length > 0 && loaded.activeProfile) {
      setProfiles(loaded.profiles);
      setDefaultProfileId(loaded.activeProfile.id);
      void syncCriteria(loaded.profiles);
    }

    let cancelled = false;
    fetchAndCacheCompanyProfiles().then((res) => {
      if (cancelled || res.profiles.length === 0) return;
      setProfiles(res.profiles);
      setDefaultProfileId(loadActiveProfileId(res.profiles));
      void syncCriteria(res.profiles);
    });
    return () => {
      cancelled = true;
    };
  }, [syncCriteria]);

  const defaultProfile =
    profiles.find((p) => p.id === defaultProfileId) ?? profiles[0] ?? null;

  const profileOptions = profiles.map((p) => ({
    value: p.id,
    label: p.jobTitle,
    category: p.category || "อื่นๆ",
  }));

  const doneEntries = entries.filter((e) => e.status === "done" && e.report);
  const hasMultipleDone = doneEntries.length >= 2;

  // Keep multiSelectedIds synced with existing entries
  const activeMultiIds = multiSelectedIds.filter((id) =>
    entries.some((e) => e.id === id)
  );
  const multiSet = new Set(activeMultiIds);

  function selectContiguousRange(targetId: string) {
    const anchor = lastAnchorIdRef.current ?? selectedEntry?.id ?? entries[0]?.id;
    const startIdx = entries.findIndex((item) => item.id === anchor);
    const endIdx = entries.findIndex((item) => item.id === targetId);
    if (startIdx !== -1 && endIdx !== -1) {
      const [lo, hi] = startIdx <= endIdx ? [startIdx, endIdx] : [endIdx, startIdx];
      setMultiSelectedIds(entries.slice(lo, hi + 1).map((item) => item.id));
      setSelectedId(targetId);
      return true;
    }
    return false;
  }

  useEffect(() => {
    if (entries.length < 2) return;
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      const isEditingOrModal = Boolean(
        target &&
          (target.tagName === "INPUT" ||
            target.tagName === "TEXTAREA" ||
            target.tagName === "SELECT" ||
            target.isContentEditable ||
            target.closest('[role="dialog"]'))
      );

      if (e.key === "Escape" && activeMultiIds.length > 0) {
        setMultiSelectedIds([]);
        return;
      }

      const isSelectAll =
        (e.ctrlKey || e.metaKey) &&
        !e.altKey &&
        (e.code === "KeyA" || e.key.toLowerCase() === "a" || e.key === "ฟ");
      if (isSelectAll) {
        if (isEditingOrModal) return;
        e.preventDefault();
        e.stopPropagation();
        window.getSelection()?.removeAllRanges();
        setMultiSelectedIds((prev) => {
          const clean = prev.filter((id) => entries.some((item) => item.id === id));
          return clean.length === entries.length
            ? []
            : entries.map((item) => item.id);
        });
        return;
      }

      if (
        e.shiftKey &&
        !e.ctrlKey &&
        !e.metaKey &&
        !e.altKey &&
        (e.key === "ArrowDown" || e.key === "ArrowUp")
      ) {
        if (isEditingOrModal) return;
        e.preventDefault();
        const currId = selectedEntry?.id ?? entries[0]?.id;
        const currIdx = entries.findIndex((item) => item.id === currId);
        if (currIdx === -1) return;
        const nextIdx =
          e.key === "ArrowDown"
            ? Math.min(entries.length - 1, currIdx + 1)
            : Math.max(0, currIdx - 1);
        const nextEntry = entries[nextIdx];
        if (!nextEntry) return;
        if (!lastAnchorIdRef.current) {
          lastAnchorIdRef.current = currId;
        }
        const anchorIdx = entries.findIndex(
          (item) => item.id === lastAnchorIdRef.current
        );
        const start = anchorIdx === -1 ? currIdx : anchorIdx;
        const [lo, hi] = start <= nextIdx ? [start, nextIdx] : [nextIdx, start];
        setMultiSelectedIds(entries.slice(lo, hi + 1).map((item) => item.id));
        setSelectedId(nextEntry.id);
      }
    }
    document.addEventListener("keydown", onKeyDown, true);
    return () => document.removeEventListener("keydown", onKeyDown, true);
  }, [entries, activeMultiIds.length, selectedEntry?.id, setSelectedId]);

  function toggleMultiSelect(entryId: string) {
    setMultiSelectedIds((prev) => {
      const clean = prev.filter((id) => entries.some((item) => item.id === id));
      if (clean.includes(entryId)) {
        return clean.filter((id) => id !== entryId);
      }
      // If starting multi-select from a currently viewed card, include it naturally
      if (clean.length === 0 && selectedEntry && selectedEntry.id !== entryId) {
        return [selectedEntry.id, entryId];
      }
      return [...clean, entryId];
    });
    lastAnchorIdRef.current = entryId;
    setSelectedId(entryId);
  }

  function handleRankBadgeClick(e: React.MouseEvent, entryId: string) {
    e.stopPropagation();
    e.preventDefault();
    if (e.shiftKey && selectContiguousRange(entryId)) {
      return;
    }
    toggleMultiSelect(entryId);
  }

  function handleCardClick(
    e: React.MouseEvent,
    entryId: string
  ) {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      toggleMultiSelect(entryId);
      return;
    }

    if (e.shiftKey) {
      e.preventDefault();
      if (selectContiguousRange(entryId)) return;
    }

    if (activeMultiIds.length > 0) {
      setMultiSelectedIds([]);
    }
    lastAnchorIdRef.current = entryId;
    setSelectedId(entryId);
  }

  async function resolveActiveProfile(): Promise<CriteriaProfile | null> {
    if (defaultProfile) return defaultProfile;
    const res = await fetchAndCacheCompanyProfiles(true);
    if (res.profiles.length === 0) return null;
    const nextId = loadActiveProfileId(res.profiles);
    setProfiles(res.profiles);
    setDefaultProfileId(nextId);
    return res.profiles.find((p) => p.id === nextId) ?? res.profiles[0] ?? null;
  }

  function handleAddFiles(incoming: FileList | File[] | null | undefined) {
    if (!incoming || incoming.length === 0) return;
    const files = Array.from(incoming);
    if (defaultProfile) {
      addFiles(files, defaultProfile);
      return;
    }
    void resolveActiveProfile().then((prof) => {
      if (prof) addFiles(files, prof);
    });
  }

  function handleInputChange(e: React.ChangeEvent<HTMLInputElement>) {
    const picked = e.target.files ? Array.from(e.target.files) : [];
    e.target.value = "";
    if (picked.length > 0) {
      handleAddFiles(picked);
    }
  }

  const selectedFileUrl = selectedEntry ? getPreviewUrl(selectedEntry.id) : null;

  return (
    <div className="grid items-start gap-6 print:block lg:grid-cols-[340px_minmax(0,1fr)]">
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
              <RolePicker
                ariaLabel="เลือกตำแหน่งเริ่มต้น"
                disabled={profiles.length === 0}
                placeholder="กำลังโหลดตำแหน่งงาน…"
                value={defaultProfile?.id ?? ""}
                options={profileOptions}
                categoryOrder={JOB_CATEGORY_ORDER}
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
                  onClick={sortByScore}
                  title="เรียงลำดับตามคะแนนสูงสุด"
                  className="inline-flex h-9 shrink-0 cursor-pointer items-center gap-1.5 rounded-xl border border-accent/20 bg-accent-soft/75 px-3 text-xs font-semibold text-accent shadow-[0_1px_2px_rgba(35,71,200,0.06)] transition-all hover:border-accent/35 hover:bg-accent-soft active:scale-[0.98]"
                >
                  <svg
                    viewBox="0 0 20 20"
                    width={15}
                    height={15}
                    fill="none"
                    className="size-[15px] shrink-0"
                    aria-hidden
                  >
                    <rect x="2.5" y="4.5" width="8.5" height="2" rx="1" fill="currentColor" />
                    <rect x="2.5" y="9" width="6.2" height="2" rx="1" fill="currentColor" fillOpacity="0.82" />
                    <rect x="2.5" y="13.5" width="4" height="2" rx="1" fill="currentColor" fillOpacity="0.6" />
                    <path
                      d="M14.75 4.75V15.25M14.75 15.25L12.1 12.6M14.75 15.25L17.4 12.6"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                  เรียงคะแนน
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
              {entries.map((entry, idx) => {
                const isSelected = selectedEntry?.id === entry.id;
                const isMultiChecked = multiSet.has(entry.id);
                const highlighted = isMultiChecked || (activeMultiIds.length === 0 && isSelected);
                const displayName = getCandidateDisplayName(entry);
                const dec = entry.report?.hrDecision;
                const mustMatchedCount = dec ? dec.must_have_matched.length : 0;
                const mustTotal = dec
                  ? dec.must_have_matched.length + dec.must_have_missing.length
                  : 0;
                const assignedProfile =
                  profiles.find((p) => p.id === entry.criteriaId) ??
                  profiles.find(
                    (p) =>
                      p.jobTitle.trim().toLowerCase() ===
                      entry.jobTitle.trim().toLowerCase()
                  ) ??
                  defaultProfile;

                return (
                  <div
                    key={entry.id}
                    onClick={(e) => handleCardClick(e, entry.id)}
                    role="button"
                    tabIndex={0}
                    aria-current={isSelected ? "true" : undefined}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setSelectedId(entry.id);
                      }
                    }}
                    className={`group flex cursor-pointer select-none flex-col gap-2 rounded-xl p-3 transition-all outline-none focus-visible:ring-2 focus-visible:ring-accent/40 ${
                      highlighted
                        ? "bg-[#EDF2FF] ring-1.5 ring-accent/45 shadow-[0_2px_10px_rgba(35,71,200,0.08)]"
                        : "bg-page/45 ring-1 ring-black/[0.05] hover:bg-page/80"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      {entries.length >= 2 && (
                        <button
                          type="button"
                          onClick={(e) => handleRankBadgeClick(e, entry.id)}
                          aria-label={`เลือก ${displayName}`}
                          aria-pressed={isMultiChecked}
                          title="คลิกเพื่อเลือกหลายรายการ"
                          className={`flex size-5 shrink-0 cursor-pointer items-center justify-center rounded-md text-[11px] font-bold tabular-nums transition-colors ${
                            isMultiChecked
                              ? "bg-accent text-white hover:bg-accent-dark"
                              : highlighted
                              ? "bg-accent/15 text-accent-dark hover:bg-accent hover:text-white"
                              : "bg-black/[0.045] text-muted hover:bg-accent/15 hover:text-accent-dark"
                          }`}
                        >
                          {idx + 1}
                        </button>
                      )}
                      <span
                        className={`min-w-0 flex-1 truncate text-sm font-semibold ${
                          highlighted ? "text-accent-dark" : "text-ink"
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
                              highlighted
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
                      <RolePicker
                        size="sm"
                        tone="tonal"
                        selectedCard={highlighted}
                        className="min-w-0 flex-1"
                        ariaLabel={`ตำแหน่งสำหรับ ${displayName}`}
                        disabled={entry.status === "scanning" || profiles.length === 0}
                        placeholder={entry.jobTitle || "เลือกตำแหน่ง…"}
                        value={assignedProfile?.id ?? ""}
                        options={profileOptions}
                        categoryOrder={JOB_CATEGORY_ORDER}
                        onChange={(id) => {
                          const picked = profiles.find((p) => p.id === id);
                          if (!picked) return;
                          if (isMultiChecked && activeMultiIds.length >= 2) {
                            void setMultipleEntriesCriteria(activeMultiIds, picked);
                          } else {
                            void setEntryCriteria(entry.id, picked);
                          }
                        }}
                      />

                      <span
                        className={`shrink-0 text-xs tabular-nums ${
                          highlighted ? "font-medium text-accent-dark/80" : "text-muted"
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
            onClick={() => {
              if (defaultProfile) {
                void scanEntries(profiles, defaultProfile, "force_all");
              }
            }}
            disabled={isScanningAny || !defaultProfile}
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
            onSelectRecommendedJob={(jobId, position) => {
              const target =
                profiles.find((p) => p.id === jobId) ??
                profiles.find(
                  (p) =>
                    p.jobTitle.trim().toLowerCase() === position.trim().toLowerCase()
                );
              if (target) {
                void setEntryCriteria(selectedEntry.id, target);
              }
            }}
          />
        )}
      </section>
    </div>
  );
}
