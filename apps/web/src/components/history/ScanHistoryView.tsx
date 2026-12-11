"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Check, Download, Search, Trash2 } from "lucide-react";
import { ScanResults } from "@/components/scanner/ScanResults";
import { CustomSelect } from "@/components/ui/CustomSelect";
import {
  deleteScanHistory,
  downloadCsvFile,
  getScanHistoryDetail,
  listScanHistory,
  reevaluateScanReport,
  updateScanHistoryStatus,
} from "@/lib/api";
import { loadProfiles } from "@/lib/criteriaStorage";
import { criteriaToJobDescription, splitMustAndNice } from "@/lib/mockCriteria";
import type {
  CandidateStatus,
  ScanHistoryDetail,
  ScanHistorySummary,
} from "@/types/scan";

const card =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";

const STATUS_META: Record<
  CandidateStatus,
  { label: string; textCls: string }
> = {
  new: { label: "รอตรวจ", textCls: "text-muted" },
  shortlisted: { label: "คัดเลือกแล้ว", textCls: "text-accent" },
  interview: { label: "นัดสัมภาษณ์", textCls: "text-ok" },
  rejected: { label: "ไม่ผ่าน", textCls: "text-bad" },
};

const ALL_STATUSES: CandidateStatus[] = [
  "new",
  "shortlisted",
  "interview",
  "rejected",
];

// Stale-while-revalidate memory cache so switching back to ประวัติ renders in 0ms without jitter
const historyCache: {
  items: ScanHistorySummary[];
  selectedId: string | null;
  details: Map<string, ScanHistoryDetail>;
  hasLoadedOnce: boolean;
} = {
  items: [],
  selectedId: null,
  details: new Map(),
  hasLoadedOnce: false,
};

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString("th-TH", {
      dateStyle: "medium",
      timeStyle: "short",
    });
  } catch {
    return iso;
  }
}

function scoreChipClass(score: number, selected: boolean): string {
  if (score >= 75) return selected ? "bg-ok text-white" : "bg-ok-bg text-ok";
  if (score >= 55)
    return selected ? "bg-accent text-white" : "bg-accent-soft text-accent";
  return selected ? "bg-warn text-white" : "bg-warn-bg text-warn";
}

export function ScanHistoryView() {
  const [items, setItems] = useState<ScanHistorySummary[]>(
    () => historyCache.items
  );
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<CandidateStatus | "">("");
  const [loadingList, setLoadingList] = useState(!historyCache.hasLoadedOnce);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(
    () => historyCache.selectedId ?? historyCache.items[0]?.id ?? null
  );
  const [detail, setDetail] = useState<ScanHistoryDetail | null>(() => {
    const id = historyCache.selectedId ?? historyCache.items[0]?.id ?? null;
    return id ? historyCache.details.get(id) ?? null : null;
  });
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [noteDraft, setNoteDraft] = useState(() => detail?.notes ?? "");
  const [savingMeta, setSavingMeta] = useState(false);
  const [savedMetaFlash, setSavedMetaFlash] = useState(false);
  const initialMountRef = useRef(true);

  const syncWithLatestCriteria = useCallback(
    async (record: ScanHistoryDetail): Promise<ScanHistoryDetail> => {
      if (!record.report?.extractedText) return record;
      const profiles = loadProfiles();
      const matchedProfile = profiles.find(
        (p) => p.jobTitle.trim().toLowerCase() === record.job_title.trim().toLowerCase()
      );
      if (!matchedProfile) return record;

      try {
        const { mustHave, niceToHave } = splitMustAndNice(matchedProfile);
        const updatedReport = await reevaluateScanReport(record.report, {
          jobTitle: matchedProfile.jobTitle,
          jobDescription: criteriaToJobDescription(matchedProfile),
          requiredHardSkills: matchedProfile.hardSkills,
          requiredSoftSkills: matchedProfile.softSkills,
          mustHaveSkills: mustHave,
          niceToHaveSkills: niceToHave,
          minExperienceYears: matchedProfile.minExperienceYears ?? 0,
        });
        const nextRecord: ScanHistoryDetail = {
          ...record,
          score: updatedReport.score,
          atsPassed: updatedReport.atsPassed,
          report: updatedReport,
        };
        historyCache.details.set(record.id, nextRecord);
        setItems((prev) => {
          const updatedList = prev.map((it) =>
            it.id === record.id
              ? { ...it, score: updatedReport.score, atsPassed: updatedReport.atsPassed }
              : it
          );
          if (!query && !statusFilter) {
            historyCache.items = updatedList;
          }
          return updatedList;
        });
        return nextRecord;
      } catch {
        return record;
      }
    },
    [query, statusFilter]
  );

  const loadList = useCallback(
    async (search: string, st: CandidateStatus | "") => {
      if (!historyCache.hasLoadedOnce) {
        setLoadingList(true);
      }
      setListError(null);
      try {
        const rows = await listScanHistory(search, "", st);
        setItems(rows);
        if (!search && !st) {
          historyCache.items = rows;
          historyCache.hasLoadedOnce = true;
        }
        setSelectedId((prev) => {
          const nextId =
            prev && rows.some((r) => r.id === prev) ? prev : rows[0]?.id ?? null;
          historyCache.selectedId = nextId;
          return nextId;
        });
      } catch (err) {
        setListError(
          err instanceof Error ? err.message : "ไม่สามารถโหลดประวัติได้"
        );
      } finally {
        setLoadingList(false);
      }
    },
    []
  );

  useEffect(() => {
    if (initialMountRef.current) {
      initialMountRef.current = false;
      // Fetch immediately with zero 200ms artificial delay on mount
      void loadList(query, statusFilter);
      return;
    }
    const timer = window.setTimeout(() => {
      void loadList(query, statusFilter);
    }, 180);
    return () => window.clearTimeout(timer);
  }, [query, statusFilter, loadList]);

  useEffect(() => {
    historyCache.selectedId = selectedId;
    if (!selectedId) {
      setDetail(null);
      setNoteDraft("");
      return;
    }
    let cancelled = false;
    const cached = historyCache.details.get(selectedId);
    if (cached) {
      setDetail(cached);
      setNoteDraft(cached.notes ?? "");
      setLoadingDetail(false);
    } else {
      setLoadingDetail(true);
    }

    getScanHistoryDetail(selectedId)
      .then(async (res) => {
        if (cancelled) return;
        const synced = await syncWithLatestCriteria(res);
        if (!cancelled) {
          historyCache.details.set(selectedId, synced);
          setDetail(synced);
          setNoteDraft(synced.notes ?? "");
        }
      })
      .catch(() => {
        if (!cancelled && !cached) setDetail(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, syncWithLatestCriteria]);

  async function handleStatusChange(nextStatus: CandidateStatus) {
    if (!detail) return;
    setSavingMeta(true);
    try {
      const updated = await updateScanHistoryStatus(detail.id, {
        status: nextStatus,
      });
      setDetail((prev) => {
        const next = prev ? { ...prev, status: updated.status } : prev;
        if (next) historyCache.details.set(detail.id, next);
        return next;
      });
      setItems((prev) => {
        const mapped = prev.map((it) =>
          it.id === updated.id ? { ...it, status: updated.status } : it
        );
        const filtered = statusFilter
          ? mapped.filter((it) => it.status === statusFilter)
          : mapped;
        if (!query && !statusFilter) historyCache.items = filtered;
        return filtered;
      });
      setSavedMetaFlash(true);
      window.setTimeout(() => setSavedMetaFlash(false), 1600);
    } catch (err) {
      setListError(err instanceof Error ? err.message : "อัปเดตสถานะไม่สำเร็จ");
    } finally {
      setSavingMeta(false);
    }
  }

  async function handleSaveNote() {
    if (!detail) return;
    if (noteDraft.trim() === (detail.notes ?? "").trim()) return;
    setSavingMeta(true);
    try {
      const updated = await updateScanHistoryStatus(detail.id, {
        notes: noteDraft.trim(),
      });
      setDetail((prev) => {
        const next = prev ? { ...prev, notes: updated.notes } : prev;
        if (next) historyCache.details.set(detail.id, next);
        return next;
      });
      setItems((prev) => {
        const mapped = prev.map((it) =>
          it.id === updated.id ? { ...it, notes: updated.notes } : it
        );
        if (!query && !statusFilter) historyCache.items = mapped;
        return mapped;
      });
      setSavedMetaFlash(true);
      window.setTimeout(() => setSavedMetaFlash(false), 1600);
    } catch (err) {
      setListError(err instanceof Error ? err.message : "บันทึกข้อมูลไม่สำเร็จ");
    } finally {
      setSavingMeta(false);
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteScanHistory(id);
      historyCache.details.delete(id);
      const next = items.filter((item) => item.id !== id);
      setItems(next);
      if (!query && !statusFilter) historyCache.items = next;
      if (selectedId === id) {
        const nextId = next[0]?.id ?? null;
        setSelectedId(nextId);
        historyCache.selectedId = nextId;
      }
    } catch (err) {
      setListError(err instanceof Error ? err.message : "ไม่สามารถลบรายการได้");
    }
  }

  function handleExportCsv() {
    const headers = [
      "ชื่อผู้สมัคร",
      "อีเมล",
      "ตำแหน่ง",
      "คะแนน",
      "สถานะการคัดเลือก",
      "บันทึกเพิ่มเติม",
      "ไฟล์",
      "วันที่บันทึก",
    ];
    const rows = items.map((it) => [
      it.candidate_name,
      it.email,
      it.job_title,
      it.score,
      STATUS_META[it.status]?.label ?? it.status,
      it.notes,
      it.filename,
      formatDate(it.created_at),
    ]);
    downloadCsvFile(headers, rows, "candidates-list.csv");
  }

  const filterOptions = [
    { value: "", label: "ทุกสถานะ" },
    ...ALL_STATUSES.map((st) => ({
      value: st,
      label: STATUS_META[st].label,
    })),
  ];

  const statusOptions = ALL_STATUSES.map((st) => ({
    value: st,
    label: STATUS_META[st].label,
  }));

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
      {/* LEFT */}
      <aside className={`${card} gap-3`}>
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted"
            aria-hidden
          />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="ค้นหาชื่อ อีเมล หรือตำแหน่ง…"
            className="box-border h-10 w-full rounded-xl border border-black/10 bg-white pr-3 pl-9 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15"
          />
        </div>

        <div className="flex items-center gap-2">
          <CustomSelect
            size="sm"
            className="min-w-0 flex-1"
            ariaLabel="กรองตามสถานะการคัดเลือก"
            value={statusFilter}
            options={filterOptions}
            onChange={(v) => setStatusFilter(v as CandidateStatus | "")}
          />
          <button
            type="button"
            disabled={items.length === 0}
            onClick={handleExportCsv}
            className="inline-flex h-8 shrink-0 cursor-pointer items-center gap-1.5 rounded-lg border border-black/10 bg-white px-2.5 text-xs font-medium text-ink-2 transition-colors hover:bg-page disabled:cursor-not-allowed disabled:opacity-45"
          >
            <Download className="size-3.5 text-accent" aria-hidden />
            ตาราง
          </button>
        </div>

        {listError && (
          <p role="alert" className="text-xs text-bad">
            {listError}
          </p>
        )}

        {loadingList ? (
          <div className="py-10 text-center text-sm text-muted">
            กำลังโหลด…
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center gap-2 py-10 text-center">
            <div className="text-sm font-semibold text-ink">
              {statusFilter ? "ไม่พบผู้สมัครในสถานะนี้" : "ยังไม่มีรายชื่อที่บันทึกไว้"}
            </div>
            {!statusFilter && (
              <Link
                href="/"
                className="mt-1 inline-flex h-9 shrink-0 items-center justify-center rounded-xl bg-accent px-4 text-sm font-semibold text-white transition-colors hover:bg-accent-dark"
              >
                ไปหน้าสแกนเรซูเม่
              </Link>
            )}
          </div>
        ) : (
          <div className="flex max-h-[66vh] flex-col gap-2 overflow-y-auto p-1">
            {items.map((item) => {
              const selected = item.id === selectedId;
              const stMeta = STATUS_META[item.status] ?? STATUS_META.new;
              return (
                <div
                  key={item.id}
                  className={`group flex items-start justify-between gap-2 rounded-xl p-3 transition-all ${
                    selected
                      ? "bg-[#EDF2FF] ring-1.5 ring-accent/45 shadow-[0_2px_10px_rgba(35,71,200,0.08)]"
                      : "bg-page/45 ring-1 ring-black/[0.05] hover:bg-page/80"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className="min-w-0 flex-1 cursor-pointer text-left outline-none"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`truncate text-sm font-semibold ${
                          selected ? "text-accent-dark" : "text-ink"
                        }`}
                      >
                        {item.candidate_name}
                      </span>
                      <span
                        className={`shrink-0 rounded-lg px-2 py-0.5 text-xs font-bold tabular-nums ${scoreChipClass(
                          item.score,
                          selected
                        )}`}
                      >
                        {item.score}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center gap-1.5 text-xs">
                      <span className="truncate font-medium text-accent">
                        {item.job_title}
                      </span>
                      <span className="text-muted" aria-hidden>
                        ·
                      </span>
                      <span className={`shrink-0 font-medium ${stMeta.textCls}`}>
                        {stMeta.label}
                      </span>
                    </div>
                    <div className="mt-0.5 truncate text-[11px] text-muted">
                      {formatDate(item.created_at)}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    aria-label={`ลบ ${item.candidate_name}`}
                    className="shrink-0 cursor-pointer rounded-md p-1 text-muted opacity-0 transition-opacity group-hover:opacity-100 focus:opacity-100 hover:bg-black/5 hover:text-bad"
                  >
                    <Trash2 className="size-3.5" aria-hidden />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </aside>

      {/* RIGHT */}
      <section className="flex min-w-0 flex-col gap-4">
        {loadingDetail && !detail ? (
          <div className={`${card} py-16 text-center text-sm text-muted`}>
            กำลังโหลด…
          </div>
        ) : detail ? (
          <>
            <div className="no-print flex flex-wrap items-center gap-3 rounded-2xl border border-black/[0.06] bg-white px-4 py-3 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
              <CustomSelect
                size="sm"
                className="w-40 shrink-0"
                ariaLabel="เปลี่ยนสถานะการคัดเลือก"
                disabled={savingMeta}
                value={detail.status}
                options={statusOptions}
                onChange={(v) => handleStatusChange(v as CandidateStatus)}
              />

              <input
                value={noteDraft}
                onChange={(e) => setNoteDraft(e.target.value)}
                onBlur={handleSaveNote}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    handleSaveNote();
                  }
                }}
                placeholder="บันทึกเพิ่มเติม เช่น เงินเดือนที่คาดหวัง หรือวันนัดสัมภาษณ์…"
                className="box-border h-8 min-w-52 flex-1 rounded-lg border border-transparent bg-page/60 px-3 text-sm text-ink outline-none transition-colors hover:border-black/10 focus:border-accent focus:bg-white"
              />

              {savedMetaFlash && (
                <span className="inline-flex shrink-0 items-center gap-1 text-xs font-medium text-ok">
                  <Check className="size-3.5" aria-hidden /> บันทึกแล้ว
                </span>
              )}
            </div>

            <ScanResults
              report={detail.report}
              filename={detail.filename}
              jobTitle={detail.job_title}
              readOnly
            />
          </>
        ) : (
          <div className={`${card} py-16 text-center text-sm text-muted`}>
            เลือกรายชื่อด้านซ้ายเพื่อดูผลการวิเคราะห์
          </div>
        )}
      </section>
    </div>
  );
}
