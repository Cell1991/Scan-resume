"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  reevaluateScanReport,
  scanResume,
  type ScanCriteriaPayload,
} from "@/lib/api";
import {
  clearPreviewFiles,
  deletePreviewFile,
  loadPreviewFiles,
  savePreviewFile,
} from "@/lib/filePreviewStore";
import {
  criteriaToJobDescription,
  splitMustAndNice,
  type CriteriaProfile,
} from "@/lib/criteriaStorage";
import type { HrVerdict, ScanReport } from "@/types/scan";

export type ResultTab = "overview" | "interview" | "ats";
export type SingleSaveStatus = "idle" | "saved" | "shortlisted";

export interface CandidateEntry {
  id: string;
  name: string;
  size: number;
  criteriaId: string;
  criteriaSig?: string;
  jobTitle: string;
  status: "pending" | "scanning" | "done" | "error";
  report: ScanReport | null;
  error: string | null;
  saveStatus: SingleSaveStatus;
  previewDataUrl: string | null;
}

export interface RankedCandidateEntry extends CandidateEntry {
  rank: number | null;
}

interface PersistedSnapshot {
  entries: CandidateEntry[];
  selectedId: string | null;
  activeResultTab: ResultTab;
}

const SESSION_STORAGE_KEY = "scan-resume:scanner-session:v2";
const MAX_BATCH_FILES = 30;
const MAX_BYTES = 10 * 1024 * 1024;
const MAX_PREVIEW_PERSIST_BYTES = 1.2 * 1024 * 1024;
const ACCEPTED = [".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];

const VERDICT_RANK: Record<HrVerdict, number> = {
  strong_match: 3,
  consider: 2,
  not_recommended: 1,
};

export function isImageFilename(name: string): boolean {
  const lower = name.toLowerCase();
  return (
    lower.endsWith(".png") ||
    lower.endsWith(".jpg") ||
    lower.endsWith(".jpeg") ||
    lower.endsWith(".webp")
  );
}

function profileToPayload(profile: CriteriaProfile): ScanCriteriaPayload {
  const { mustHave, niceToHave } = splitMustAndNice(profile);
  return {
    jobTitle: profile.jobTitle,
    jobDescription: criteriaToJobDescription(profile),
    requiredHardSkills: profile.hardSkills,
    requiredSoftSkills: profile.softSkills,
    mustHaveSkills: mustHave,
    niceToHaveSkills: niceToHave,
    minExperienceYears: profile.minExperienceYears ?? 0,
  };
}

function profileSignature(profile: CriteriaProfile): string {
  return JSON.stringify({
    v: 2,
    t: profile.jobTitle,
    h: profile.hardSkills,
    s: profile.softSkills,
    m: profile.mustHaveSkills,
    e: profile.minExperienceYears ?? 0,
  });
}

function entrySortScore(entry: CandidateEntry): [number, number, number] {
  const report = entry.report;
  if (!report) return [0, 0, 0];
  const decision = report.hrDecision;
  const vRank = decision ? VERDICT_RANK[decision.verdict] ?? 0 : 0;
  const mustM = decision ? decision.must_have_matched.length : 0;
  const mustT = decision
    ? decision.must_have_matched.length + decision.must_have_missing.length
    : 0;
  const mRatio = mustT > 0 ? mustM / mustT : 1;
  return [vRank, mRatio, report.score];
}

function rankEntries(entries: CandidateEntry[]): RankedCandidateEntry[] {
  const done = entries.filter((e) => e.status === "done" && e.report);

  const sortedIds = [...done]
    .sort((a, b) => {
      const [va, ma, sa] = entrySortScore(a);
      const [vb, mb, sb] = entrySortScore(b);
      if (vb !== va) return vb - va;
      if (mb !== ma) return mb - ma;
      return sb - sa;
    })
    .map((e) => e.id);

  const rankById = new Map<string, number>();
  sortedIds.forEach((id, idx) => rankById.set(id, idx + 1));

  // Preserve upload order so cards never jump around when scores/positions change
  return entries.map((entry) => ({
    ...entry,
    rank: rankById.get(entry.id) ?? null,
  }));
}

function readSnapshot(): PersistedSnapshot | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedSnapshot>;
    if (!parsed || !Array.isArray(parsed.entries)) return null;
    const entries: CandidateEntry[] = parsed.entries
      .filter((e): e is CandidateEntry => Boolean(e && typeof e.id === "string"))
      .map((e) => ({
        ...e,
        status: e.status === "scanning" ? "pending" : e.status,
      }));
    return {
      entries,
      selectedId: typeof parsed.selectedId === "string" ? parsed.selectedId : null,
      activeResultTab:
        parsed.activeResultTab === "interview" || parsed.activeResultTab === "ats"
          ? parsed.activeResultTab
          : "overview",
    };
  } catch {
    return null;
  }
}

function writeSnapshot(snapshot: PersistedSnapshot | null) {
  if (typeof window === "undefined") return;
  try {
    if (!snapshot || snapshot.entries.length === 0) {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      return;
    }
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(snapshot));
  } catch {
    // Quota exceeded — retry without inline image data URLs
    if (snapshot) {
      try {
        window.sessionStorage.setItem(
          SESSION_STORAGE_KEY,
          JSON.stringify({
            ...snapshot,
            entries: snapshot.entries.map((e) => ({ ...e, previewDataUrl: null })),
          })
        );
      } catch {
        // ignore storage quota errors; in-memory state still works across pages
      }
    }
  }
}

interface ScannerSessionContextValue {
  entries: RankedCandidateEntry[];
  selectedId: string | null;
  selectedEntry: RankedCandidateEntry | null;
  activeResultTab: ResultTab;
  fileError: string | null;
  isScanningAny: boolean;
  hasLiveFile: (entryId: string) => boolean;
  getPreviewUrl: (entryId: string) => string | null;
  setSelectedId: (id: string | null) => void;
  setActiveResultTab: (tab: ResultTab) => void;
  addFiles: (
    incoming: FileList | File[] | null | undefined,
    defaultProfile: CriteriaProfile
  ) => void;
  removeEntry: (id: string) => void;
  clearAll: () => void;
  sortByScore: () => void;
  setEntryCriteria: (
    entryId: string,
    profile: CriteriaProfile,
    forceRefresh?: boolean
  ) => Promise<void>;
  setMultipleEntriesCriteria: (
    entryIds: string[],
    profile: CriteriaProfile
  ) => Promise<void>;
  syncCriteria: (profiles: CriteriaProfile[]) => Promise<void>;
  scanEntries: (
    profiles: CriteriaProfile[],
    fallbackProfile: CriteriaProfile,
    mode?: "pending_or_all" | "force_all"
  ) => Promise<void>;
  setEntrySaveStatus: (entryId: string, status: SingleSaveStatus) => void;
}

const ScannerSessionContext = createContext<ScannerSessionContextValue | null>(
  null
);

export function ScannerSessionProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [entries, setEntries] = useState<CandidateEntry[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [activeResultTab, setActiveResultTab] = useState<ResultTab>("overview");
  const [fileError, setFileError] = useState<string | null>(null);
  const [, setObjectUrlTick] = useState(0);

  const fileMapRef = useRef<Map<string, File>>(new Map());
  const objectUrlMapRef = useRef<Map<string, string>>(new Map());
  const reportCacheRef = useRef<Map<string, ScanReport>>(new Map());
  const seqRef = useRef(1);
  const hydratedRef = useRef(false);

  // Hydrate once on client mount (preserves results + PDF/image previews across F5 refresh too)
  useEffect(() => {
    const saved = readSnapshot();
    if (saved && saved.entries.length > 0) {
      setEntries(saved.entries);
      setSelectedId(saved.selectedId ?? saved.entries[0]?.id ?? null);
      setActiveResultTab(saved.activeResultTab);
      void loadPreviewFiles(saved.entries.map((e) => e.id)).then((blobs) => {
        if (blobs.size === 0) return;
        for (const [id, blob] of blobs.entries()) {
          if (!objectUrlMapRef.current.has(id)) {
            objectUrlMapRef.current.set(id, URL.createObjectURL(blob));
          }
        }
        setObjectUrlTick((t) => t + 1);
      });
    }
    hydratedRef.current = true;
  }, []);

  // Revoke any remaining object URLs only when whole app unmounts
  useEffect(() => {
    const urls = objectUrlMapRef.current;
    return () => {
      for (const u of urls.values()) {
        URL.revokeObjectURL(u);
      }
      urls.clear();
    };
  }, []);

  const rankedEntries = useMemo(() => rankEntries(entries), [entries]);
  const isScanningAny = useMemo(
    () => entries.some((e) => e.status === "scanning"),
    [entries]
  );

  // Persist settled state to sessionStorage
  useEffect(() => {
    if (!hydratedRef.current || isScanningAny) return;
    if (entries.length === 0) {
      writeSnapshot(null);
      return;
    }
    writeSnapshot({
      entries,
      selectedId,
      activeResultTab,
    });
  }, [entries, selectedId, activeResultTab, isScanningAny]);

  const selectedEntry = useMemo(() => {
    if (rankedEntries.length === 0) return null;
    return (
      rankedEntries.find((e) => e.id === selectedId) ?? rankedEntries[0] ?? null
    );
  }, [rankedEntries, selectedId]);

  const hasLiveFile = useCallback((entryId: string) => {
    return fileMapRef.current.has(entryId);
  }, []);

  const getPreviewUrl = useCallback(
    (entryId: string) => {
      const live = objectUrlMapRef.current.get(entryId);
      if (live) return live;
      const found = entries.find((e) => e.id === entryId);
      return found?.previewDataUrl ?? null;
    },
    [entries]
  );

  const entriesRef = useRef<CandidateEntry[]>([]);
  entriesRef.current = entries;

  const runSingleEntryScan = useCallback(
    async (entryId: string, file: File, profile: CriteriaProfile) => {
      try {
        const payload = profileToPayload(profile);
        const report = await scanResume(
          file,
          payload.jobTitle,
          payload.jobDescription,
          payload.requiredHardSkills,
          payload.requiredSoftSkills,
          payload.mustHaveSkills,
          payload.niceToHaveSkills,
          payload.minExperienceYears ?? 0
        );
        reportCacheRef.current.set(`${entryId}:${profile.id}`, report);
        const sig = profileSignature(profile);
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  criteriaId: profile.id,
                  criteriaSig: sig,
                  jobTitle: profile.jobTitle,
                  status: "done",
                  report,
                  error: null,
                }
              : e
          )
        );
        setSelectedId((curr) => curr ?? entryId);
      } catch (err) {
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  status: "error",
                  error:
                    err instanceof Error
                      ? err.message
                      : "ไม่สามารถวิเคราะห์ไฟล์นี้ได้",
                }
              : e
          )
        );
      }
    },
    []
  );

  const addFiles = useCallback(
    (
      incoming: FileList | File[] | null | undefined,
      defaultProfile: CriteriaProfile
    ) => {
      if (!incoming || incoming.length === 0) return;
      const picked = Array.from(incoming);
      const valid: File[] = [];
      for (const f of picked) {
        const ok = ACCEPTED.some((ext) => f.name.toLowerCase().endsWith(ext));
        if (!ok) {
          setFileError("รองรับเฉพาะไฟล์ PDF, DOCX หรือรูปภาพ (PNG/JPG/WebP)");
          return;
        }
        if (f.size > MAX_BYTES) {
          setFileError(`ไฟล์ "${f.name}" ใหญ่เกิน 10 MB`);
          return;
        }
        valid.push(f);
      }

      const currentEntries = entriesRef.current;
      const remainingSlots = Math.max(0, MAX_BATCH_FILES - currentEntries.length);
      if (remainingSlots === 0) {
        setFileError(`เลือกได้สูงสุด ${MAX_BATCH_FILES} ไฟล์ต่อครั้ง`);
        return;
      }
      const accepted = valid.slice(0, remainingSlots);
      if (valid.length > remainingSlots) {
        setFileError(`เลือกได้สูงสุด ${MAX_BATCH_FILES} ไฟล์ต่อครั้ง`);
      } else {
        setFileError(null);
      }

      const created: { entry: CandidateEntry; file: File }[] = accepted.map(
        (file) => {
          const id = `cand-${Date.now()}-${seqRef.current++}`;
          fileMapRef.current.set(id, file);
          objectUrlMapRef.current.set(id, URL.createObjectURL(file));
          void savePreviewFile(id, file);
          if (isImageFilename(file.name) && file.size <= MAX_PREVIEW_PERSIST_BYTES) {
            const reader = new FileReader();
            reader.onload = () => {
              if (typeof reader.result === "string") {
                const dataUrl = reader.result;
                setEntries((prev) =>
                  prev.map((item) =>
                    item.id === id ? { ...item, previewDataUrl: dataUrl } : item
                  )
                );
              }
            };
            reader.readAsDataURL(file);
          }
          return {
            file,
            entry: {
              id,
              name: file.name,
              size: file.size,
              criteriaId: defaultProfile.id,
              criteriaSig: profileSignature(defaultProfile),
              jobTitle: defaultProfile.jobTitle,
              status: "scanning",
              report: null,
              error: null,
              saveStatus: "idle",
              previewDataUrl: null,
            },
          };
        }
      );

      setObjectUrlTick((t) => t + 1);
      setEntries((prev) => [...prev, ...created.map((c) => c.entry)]);
      if (!selectedId || currentEntries.length === 0) {
        setSelectedId(created[0].entry.id);
      }

      // Scan each file progressively (2 concurrent workers) so results appear one by one immediately
      void (async () => {
        const queue = [...created];
        const workerCount = Math.min(2, queue.length);
        await Promise.all(
          Array.from({ length: workerCount }, async () => {
            while (queue.length > 0) {
              const next = queue.shift();
              if (!next) break;
              await runSingleEntryScan(next.entry.id, next.file, defaultProfile);
            }
          })
        );
      })();
    },
    [selectedId, runSingleEntryScan]
  );

  const removeEntry = useCallback((id: string) => {
    fileMapRef.current.delete(id);
    void deletePreviewFile(id);
    for (const key of reportCacheRef.current.keys()) {
      if (key.startsWith(`${id}:`)) {
        reportCacheRef.current.delete(key);
      }
    }
    const oldUrl = objectUrlMapRef.current.get(id);
    if (oldUrl) {
      URL.revokeObjectURL(oldUrl);
      objectUrlMapRef.current.delete(id);
    }
    setEntries((prev) => prev.filter((e) => e.id !== id));
    setSelectedId((curr) => (curr === id ? null : curr));
    setFileError(null);
  }, []);

  const clearAll = useCallback(() => {
    fileMapRef.current.clear();
    void clearPreviewFiles();
    reportCacheRef.current.clear();
    for (const u of objectUrlMapRef.current.values()) {
      URL.revokeObjectURL(u);
    }
    objectUrlMapRef.current.clear();
    setEntries([]);
    setSelectedId(null);
    setFileError(null);
    setActiveResultTab("overview");
    writeSnapshot(null);
  }, []);

  const sortByScore = useCallback(() => {
    setEntries((prev) => {
      const done = prev.filter((e) => e.status === "done" && e.report);
      const others = prev.filter((e) => !(e.status === "done" && e.report));
      const sortedDone = [...done].sort((a, b) => {
        const [va, ma, sa] = entrySortScore(a);
        const [vb, mb, sb] = entrySortScore(b);
        if (vb !== va) return vb - va;
        if (mb !== ma) return mb - ma;
        return sb - sa;
      });
      return [...sortedDone, ...others];
    });
  }, []);

  const setEntrySaveStatus = useCallback(
    (entryId: string, status: SingleSaveStatus) => {
      setEntries((prev) =>
        prev.map((e) => (e.id === entryId ? { ...e, saveStatus: status } : e))
      );
    },
    []
  );

  const setEntryCriteria = useCallback(
    async (
      entryId: string,
      profile: CriteriaProfile,
      forceRefresh = false
    ) => {
      const target = entriesRef.current.find((e) => e.id === entryId);
      if (!target) return;

      const sameCriteria = target.criteriaId === profile.id;

      // Save current report into cache before switching (skip pending UAT reports so they refresh once warm)
      if (
        !forceRefresh &&
        target.status === "done" &&
        target.report &&
        !target.report.uatScorePending
      ) {
        reportCacheRef.current.set(
          `${entryId}:${target.criteriaId}`,
          target.report
        );
      }

      const cacheKey = `${entryId}:${profile.id}`;
      if (forceRefresh) {
        reportCacheRef.current.delete(cacheKey);
      }
      const cachedReport = forceRefresh
        ? undefined
        : reportCacheRef.current.get(cacheKey);
      if (cachedReport && !cachedReport.uatScorePending) {
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  criteriaId: profile.id,
                  jobTitle: profile.jobTitle,
                  status: "done",
                  report: cachedReport,
                  error: null,
                  saveStatus: "idle",
                }
              : e
          )
        );
        return;
      }

      const file = fileMapRef.current.get(entryId);
      const canReevaluate = Boolean(target.report?.extractedText);
      const shouldAutoRescan =
        (target.status === "done" || target.status === "error") &&
        (canReevaluate || Boolean(file));

      if (!shouldAutoRescan) {
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  criteriaId: profile.id,
                  jobTitle: profile.jobTitle,
                  saveStatus: "idle",
                }
              : e
          )
        );
        return;
      }

      // Keep existing report visible (no spinner/unmount flash!) while re-evaluating in background
      if (!(forceRefresh && sameCriteria)) {
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  criteriaId: profile.id,
                  jobTitle: profile.jobTitle,
                  saveStatus: "idle",
                }
              : e
          )
        );
      }

      try {
        const payload = profileToPayload(profile);
        const report =
          canReevaluate && target.report
            ? await reevaluateScanReport(target.report, payload)
            : await scanResume(
                file!,
                payload.jobTitle,
                payload.jobDescription,
                payload.requiredHardSkills,
                payload.requiredSoftSkills,
                payload.mustHaveSkills,
                payload.niceToHaveSkills,
                payload.minExperienceYears ?? 0
              );
        if (!report.uatScorePending) {
          reportCacheRef.current.set(cacheKey, report);
        }
        const newSig = profileSignature(profile);
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  criteriaId: profile.id,
                  jobTitle: profile.jobTitle,
                  criteriaSig: newSig,
                  status: "done",
                  report,
                  error: null,
                }
              : e
          )
        );
      } catch (err) {
        // Silent background UAT refresh failure should never break an already-visible report
        if (forceRefresh && sameCriteria && target.report) {
          return;
        }
        setEntries((prev) =>
          prev.map((e) =>
            e.id === entryId
              ? {
                  ...e,
                  status: "error",
                  error:
                    err instanceof Error
                      ? err.message
                      : "ไม่สามารถวิเคราะห์ไฟล์นี้ได้",
                }
              : e
          )
        );
      }
    },
    []
  );

  const setMultipleEntriesCriteria = useCallback(
    async (entryIds: string[], profile: CriteriaProfile) => {
      const uniqueIds = Array.from(new Set(entryIds));
      if (uniqueIds.length === 0) return;

      const targets = entriesRef.current.filter((e) => uniqueIds.includes(e.id));
      if (targets.length === 0) return;

      const targetIdSet = new Set(targets.map((t) => t.id));
      const payload = profileToPayload(profile);
      const newSig = profileSignature(profile);

      // Save previous reports into cache and apply optimistic title switch immediately
      const immediateDone = new Map<string, ScanReport>();
      const toEvaluate: CandidateEntry[] = [];

      for (const t of targets) {
        if (t.status === "done" && t.report && !t.report.uatScorePending) {
          reportCacheRef.current.set(`${t.id}:${t.criteriaId}`, t.report);
        }
        const cached = reportCacheRef.current.get(`${t.id}:${profile.id}`);
        if (cached && !cached.uatScorePending) {
          immediateDone.set(t.id, cached);
        } else if (
          (t.status === "done" || t.status === "error") &&
          (Boolean(t.report?.extractedText) || fileMapRef.current.has(t.id))
        ) {
          toEvaluate.push(t);
        }
      }

      setEntries((prev) =>
        prev.map((e) => {
          if (!targetIdSet.has(e.id)) return e;
          const cachedReport = immediateDone.get(e.id);
          if (cachedReport) {
            return {
              ...e,
              criteriaId: profile.id,
              criteriaSig: newSig,
              jobTitle: profile.jobTitle,
              status: "done",
              report: cachedReport,
              error: null,
              saveStatus: "idle",
            };
          }
          return {
            ...e,
            criteriaId: profile.id,
            jobTitle: profile.jobTitle,
            saveStatus: "idle",
          };
        })
      );

      if (toEvaluate.length === 0) return;

      await Promise.all(
        toEvaluate.map(async (target) => {
          const canReevaluate = Boolean(target.report?.extractedText);
          const file = fileMapRef.current.get(target.id);
          try {
            const report =
              canReevaluate && target.report
                ? await reevaluateScanReport(target.report, payload)
                : await scanResume(
                    file!,
                    payload.jobTitle,
                    payload.jobDescription,
                    payload.requiredHardSkills,
                    payload.requiredSoftSkills,
                    payload.mustHaveSkills,
                    payload.niceToHaveSkills,
                    payload.minExperienceYears ?? 0
                  );
            reportCacheRef.current.set(`${target.id}:${profile.id}`, report);
            setEntries((prev) =>
              prev.map((e) =>
                e.id === target.id
                  ? {
                      ...e,
                      criteriaId: profile.id,
                      criteriaSig: newSig,
                      jobTitle: profile.jobTitle,
                      status: "done",
                      report,
                      error: null,
                    }
                  : e
              )
            );
          } catch (err) {
            setEntries((prev) =>
              prev.map((e) =>
                e.id === target.id
                  ? {
                      ...e,
                      status: "error",
                      error:
                        err instanceof Error
                          ? err.message
                          : "ไม่สามารถวิเคราะห์ไฟล์นี้ได้",
                    }
                  : e
              )
            );
          }
        })
      );
    },
    []
  );

  const scanEntries = useCallback(
    async (
      profiles: CriteriaProfile[],
      fallbackProfile: CriteriaProfile,
      mode: "pending_or_all" | "force_all" = "pending_or_all"
    ) => {
      if (entries.length === 0) {
        setFileError("กรุณาเลือกไฟล์เรซูเม่ก่อน");
        return;
      }

      const pendingWithFiles = entries.filter(
        (e) => e.status !== "done" && fileMapRef.current.has(e.id)
      );
      const allWithFiles = entries.filter((e) => fileMapRef.current.has(e.id));

      const targets =
        mode === "force_all"
          ? allWithFiles
          : pendingWithFiles.length > 0
          ? pendingWithFiles
          : allWithFiles;

      if (targets.length === 0) {
        setFileError(
          "หลังรีเฟรชหน้าเว็บ กรุณาเลือกไฟล์เรซูเม่ใหม่อีกครั้งเพื่อสแกนซ้ำ"
        );
        return;
      }

      setFileError(null);
      const targetIds = new Set(targets.map((t) => t.id));
      const profileById = new Map(profiles.map((p) => [p.id, p]));

      setEntries((prev) =>
        prev.map((e) => {
          if (!targetIds.has(e.id)) return e;
          const prof = profileById.get(e.criteriaId) ?? fallbackProfile;
          return {
            ...e,
            criteriaId: prof.id,
            jobTitle: prof.jobTitle,
            status: "scanning",
            error: null,
            saveStatus: "idle",
          };
        })
      );

      // Progressive per-file rescan (2 concurrent workers)
      const queue = [...targets];
      const workerCount = Math.min(2, queue.length);
      await Promise.all(
        Array.from({ length: workerCount }, async () => {
          while (queue.length > 0) {
            const next = queue.shift();
            if (!next) break;
            const file = fileMapRef.current.get(next.id);
            if (!file) continue;
            const prof = profileById.get(next.criteriaId) ?? fallbackProfile;
            await runSingleEntryScan(next.id, file, prof);
          }
        })
      );
    },
    [entries, runSingleEntryScan]
  );

  const syncCriteria = useCallback(async (profiles: CriteriaProfile[]) => {
    const profileById = new Map(profiles.map((p) => [p.id, p]));
    const stale = entriesRef.current.filter((e) => {
      if (e.status !== "done" || !e.report?.extractedText) return false;
      const prof = profileById.get(e.criteriaId);
      if (!prof) return false;
      return (
        e.criteriaSig !== profileSignature(prof) ||
        e.report.scoreSource === "uat_ai" ||
        Boolean(e.report.hrDecision?.summary?.includes("ประเมินจากระบบ AI บริษัท"))
      );
    });
    if (stale.length === 0) return;

    // Clear stale cache entries for updated profiles and silently re-evaluate
    for (const entry of stale) {
      reportCacheRef.current.delete(`${entry.id}:${entry.criteriaId}`);
      const prof = profileById.get(entry.criteriaId)!;
      try {
        const updatedReport = await reevaluateScanReport(
          entry.report!,
          profileToPayload(prof)
        );
        const newSig = profileSignature(prof);
        reportCacheRef.current.set(`${entry.id}:${prof.id}`, updatedReport);
        setEntries((prev) =>
          prev.map((item) =>
            item.id === entry.id
              ? {
                  ...item,
                  jobTitle: prof.jobTitle,
                  criteriaSig: newSig,
                  report: updatedReport,
                }
              : item
          )
        );
      } catch {
        // Keep existing report if backend temporarily unreachable
      }
    }
  }, []);

  const value = useMemo<ScannerSessionContextValue>(
    () => ({
      entries: rankedEntries,
      selectedId,
      selectedEntry,
      activeResultTab,
      fileError,
      isScanningAny,
      hasLiveFile,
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
    }),
    [
      rankedEntries,
      selectedId,
      selectedEntry,
      activeResultTab,
      fileError,
      isScanningAny,
      hasLiveFile,
      getPreviewUrl,
      addFiles,
      removeEntry,
      clearAll,
      sortByScore,
      setEntryCriteria,
      setMultipleEntriesCriteria,
      syncCriteria,
      scanEntries,
      setEntrySaveStatus,
    ]
  );

  return (
    <ScannerSessionContext.Provider value={value}>
      {children}
    </ScannerSessionContext.Provider>
  );
}

export function useScannerSession(): ScannerSessionContextValue {
  const ctx = useContext(ScannerSessionContext);
  if (!ctx) {
    throw new Error(
      "useScannerSession must be used inside ScannerSessionProvider"
    );
  }
  return ctx;
}
