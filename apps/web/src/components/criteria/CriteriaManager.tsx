"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Link2,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Star,
  Trash2,
  X,
} from "lucide-react";
import { CustomSelect } from "@/components/ui/CustomSelect";
import {
  createCompanyCriteria,
  deleteCompanyCriteria,
  extractJdFromText,
  extractJdFromUrl,
  getSkillsCatalog,
  syncCompanyCriteria,
  updateCompanyCriteria,
} from "@/lib/api";
import {
  JOB_CATEGORY_ORDER,
  fetchAndCacheCompanyProfiles,
  loadActiveProfileId,
  loadProfiles,
  saveActiveProfileId,
  saveProfiles,
  type CriteriaProfile,
} from "@/lib/criteriaStorage";

const card =
  "flex flex-col rounded-2xl border border-black/[0.06] bg-white p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]";
const inputCls =
  "box-border h-10 rounded-xl border border-black/10 bg-white px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15";

const EXP_OPTIONS = [
  { label: "ไม่จำกัด", value: 0 },
  { label: "1+ ปี", value: 1 },
  { label: "2+ ปี", value: 2 },
  { label: "3+ ปี", value: 3 },
  { label: "5+ ปี", value: 5 },
];

export function CriteriaManager() {
  const [profiles, setProfiles] = useState<CriteriaProfile[]>([]);
  const [activeId, setActiveId] = useState<string>("");
  const [roleSearch, setRoleSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({});
  const [newRoleName, setNewRoleName] = useState("");
  const [catalogHard, setCatalogHard] = useState<string[]>([]);
  const [catalogSoft, setCatalogSoft] = useState<string[]>([]);
  const [hardInput, setHardInput] = useState("");
  const [softInput, setSoftInput] = useState("");
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState<string | null>(null);
  const [loadingCatalog, setLoadingCatalog] = useState(true);

  // Collapsible JD AI importer (paste JD text or URL)
  const [showJdImport, setShowJdImport] = useState(false);
  const [jdMode, setJdMode] = useState<"text" | "url">("text");
  const [jdText, setJdText] = useState("");
  const [jdUrl, setJdUrl] = useState("");
  const [jdLoading, setJdLoading] = useState(false);
  const [jdError, setJdError] = useState<string | null>(null);

  const saveTimerRef = useRef<number | null>(null);
  const flashTimerRef = useRef<number | null>(null);

  useEffect(() => {
    const cached = loadProfiles();
    if (cached.length > 0) {
      const nextActive = loadActiveProfileId(cached);
      setProfiles(cached);
      setActiveId(nextActive);
      const act = cached.find((p) => p.id === nextActive) ?? cached[0];
      if (act?.category) {
        setExpandedCategories((prev) =>
          Object.keys(prev).length > 0 ? prev : { [act.category]: true }
        );
      }
      setLoadingCatalog(false);
    }

    let cancelled = false;
    fetchAndCacheCompanyProfiles()
      .then((res) => {
        if (cancelled) return;
        setProfiles(res.profiles);
        const nextActive = loadActiveProfileId(res.profiles);
        setActiveId(nextActive);
        const act = res.profiles.find((p) => p.id === nextActive) ?? res.profiles[0];
        if (act?.category) {
          setExpandedCategories((prev) =>
            Object.keys(prev).length > 0 ? prev : { [act.category]: true }
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingCatalog(false);
      });

    getSkillsCatalog()
      .then((cat) => {
        if (!cancelled) {
          setCatalogHard(cat.hard_skills);
          setCatalogSoft(cat.soft_skills);
        }
      })
      .catch(() => {
        // Autocomplete suggestions are optional
      });

    return () => {
      cancelled = true;
      if (saveTimerRef.current) window.clearTimeout(saveTimerRef.current);
      if (flashTimerRef.current) window.clearTimeout(flashTimerRef.current);
    };
  }, []);

  const activeProfile =
    profiles.find((p) => p.id === activeId) ?? profiles[0] ?? null;

  const mustSet = useMemo(
    () =>
      new Set(
        (activeProfile?.mustHaveSkills ?? []).map((s) => s.toLowerCase())
      ),
    [activeProfile]
  );

  // Ordered categories with real counts across all company roles
  const categoryStats = useMemo(() => {
    const counts = new Map<string, number>();
    for (const p of profiles) {
      const cat = p.category || "อื่นๆ";
      counts.set(cat, (counts.get(cat) ?? 0) + 1);
    }
    const list: { name: string; count: number }[] = [];
    for (const name of JOB_CATEGORY_ORDER) {
      const c = counts.get(name);
      if (c) {
        list.push({ name, count: c });
        counts.delete(name);
      }
    }
    for (const [name, c] of counts.entries()) {
      list.push({ name, count: c });
    }
    return list;
  }, [profiles]);

  const categoryFilterOptions = useMemo(
    () => [
      { value: "", label: `ทุกสายงาน (${profiles.length})` },
      ...categoryStats.map((c) => ({
        value: c.name,
        label: `${c.name} (${c.count})`,
      })),
    ],
    [categoryStats, profiles.length]
  );

  // Filter ALL matching positions (zero 60-item cap!) and group by category cleanly
  const groupedRoles = useMemo(() => {
    const q = roleSearch.trim().toLowerCase();
    const pool = selectedCategory
      ? profiles.filter((p) => (p.category || "อื่นๆ") === selectedCategory)
      : profiles;

    const filtered = q
      ? pool.filter(
          (p) =>
            p.jobTitle.toLowerCase().includes(q) ||
            (p.category || "").toLowerCase().includes(q) ||
            p.hardSkills.some((s) => s.toLowerCase().includes(q))
        )
      : pool;

    const buckets = new Map<string, CriteriaProfile[]>();
    for (const p of filtered) {
      const cat = p.category || "อื่นๆ";
      const arr = buckets.get(cat);
      if (arr) arr.push(p);
      else buckets.set(cat, [p]);
    }

    const groups: { category: string; items: CriteriaProfile[] }[] = [];
    for (const name of JOB_CATEGORY_ORDER) {
      const items = buckets.get(name);
      if (items && items.length > 0) {
        groups.push({ category: name, items });
        buckets.delete(name);
      }
    }
    for (const [category, items] of buckets.entries()) {
      groups.push({ category, items });
    }
    return { groups, totalMatched: filtered.length };
  }, [profiles, roleSearch, selectedCategory]);

  function toggleCategoryAccordion(cat: string) {
    setExpandedCategories((prev) => ({ ...prev, [cat]: !prev[cat] }));
  }

  function flashSaved(label = "บันทึกแล้ว") {
    setSavedNotice(label);
    if (flashTimerRef.current) window.clearTimeout(flashTimerRef.current);
    flashTimerRef.current = window.setTimeout(() => setSavedNotice(null), 2000);
  }

  function persistProfileToServer(updated: CriteriaProfile, debounce = false) {
    const run = () => {
      void updateCompanyCriteria(updated.id, {
        jobTitle: updated.jobTitle.trim() || "ตำแหน่งใหม่",
        category: updated.category,
        hardSkills: updated.hardSkills,
        mustHaveSkills: updated.mustHaveSkills,
        softSkills: updated.softSkills,
        minExperienceYears: updated.minExperienceYears ?? 0,
      }).catch(() => {
        // Local cache still holds the edit if backend temporarily unreachable
      });
    };

    if (saveTimerRef.current) {
      window.clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    if (debounce) {
      saveTimerRef.current = window.setTimeout(run, 450);
    } else {
      run();
    }
  }

  function selectProfile(id: string) {
    setActiveId(id);
    saveActiveProfileId(id);
  }

  async function handleSyncCompanyCatalog() {
    setSyncing(true);
    setSyncError(null);
    try {
      const syncRes = await syncCompanyCriteria();
      const fresh = await fetchAndCacheCompanyProfiles(true);
      setProfiles(fresh.profiles);
      setActiveId((prev) =>
        fresh.profiles.some((p) => p.id === prev)
          ? prev
          : loadActiveProfileId(fresh.profiles)
      );
      flashSaved(`ซิงก์แล้ว ${syncRes.total_catalog_jobs} ตำแหน่ง`);
    } catch (err) {
      setSyncError(
        err instanceof Error ? err.message : "ไม่สามารถซิงก์ตำแหน่งงานจากระบบบริษัทได้"
      );
    } finally {
      setSyncing(false);
    }
  }

  async function addProfile() {
    const title = newRoleName.trim();
    if (!title) return;
    const tempId = `custom-${Date.now().toString(36)}`;
    const initialCategory = selectedCategory || "อื่นๆ";
    const draft: CriteriaProfile = {
      id: tempId,
      jobTitle: title,
      category: initialCategory,
      hardSkills: [],
      softSkills: [],
      mustHaveSkills: [],
      minExperienceYears: 0,
      source: "custom",
      isCustom: true,
    };
    setNewRoleName("");
    setRoleSearch("");
    const optimistic = [draft, ...profiles];
    setProfiles(optimistic);
    setActiveId(tempId);
    setExpandedCategories((prev) => ({ ...prev, [initialCategory]: true }));
    saveProfiles(optimistic);
    saveActiveProfileId(tempId);
    flashSaved();

    try {
      const saved = await createCompanyCriteria({
        id: tempId,
        jobTitle: title,
        category: selectedCategory || "",
        hardSkills: [],
        mustHaveSkills: [],
        softSkills: [],
        minExperienceYears: 0,
      });
      setProfiles((prev) => {
        const next = prev.map((p) => (p.id === tempId ? { ...draft, ...saved } : p));
        saveProfiles(next);
        return next;
      });
      if (saved.category) {
        setExpandedCategories((prev) => ({ ...prev, [saved.category]: true }));
      }
    } catch {
      // Keep optimistic local profile
    }
  }

  async function removeProfile(id: string) {
    if (profiles.length <= 1) return;
    const next = profiles.filter((p) => p.id !== id);
    const nextActiveId = id === activeId ? next[0].id : activeId;
    setProfiles(next);
    setActiveId(nextActiveId);
    saveProfiles(next);
    saveActiveProfileId(nextActiveId);
    flashSaved();

    try {
      await deleteCompanyCriteria(id);
    } catch {
      // ignore if already absent on server
    }
  }

  function updateActive(
    patch: Partial<CriteriaProfile>,
    options?: { debounce?: boolean }
  ) {
    if (!activeProfile) return;
    let updatedProfile: CriteriaProfile | null = null;
    const next = profiles.map((p) => {
      if (p.id !== activeProfile.id) return p;
      updatedProfile = { ...p, ...patch, isCustom: true };
      return updatedProfile;
    });
    setProfiles(next);
    saveProfiles(next);
    flashSaved();
    if (updatedProfile) {
      persistProfileToServer(updatedProfile, options?.debounce);
    }
  }

  function addSkill(group: "hardSkills" | "softSkills", value: string) {
    if (!activeProfile) return;
    const cleaned = value.trim();
    if (!cleaned) return;
    const exists = activeProfile[group].some(
      (s) => s.toLowerCase() === cleaned.toLowerCase()
    );
    if (exists) return;
    if (group === "hardSkills") {
      const nextHard = [...activeProfile.hardSkills, cleaned];
      const nextMust =
        activeProfile.mustHaveSkills.length < 4
          ? [...activeProfile.mustHaveSkills, cleaned]
          : activeProfile.mustHaveSkills;
      updateActive({ hardSkills: nextHard, mustHaveSkills: nextMust });
    } else {
      updateActive({ softSkills: [...activeProfile.softSkills, cleaned] });
    }
  }

  function removeSkill(group: "hardSkills" | "softSkills", skill: string) {
    if (!activeProfile) return;
    if (group === "hardSkills") {
      updateActive({
        hardSkills: activeProfile.hardSkills.filter((s) => s !== skill),
        mustHaveSkills: activeProfile.mustHaveSkills.filter(
          (s) => s.toLowerCase() !== skill.toLowerCase()
        ),
      });
    } else {
      updateActive({
        softSkills: activeProfile.softSkills.filter((s) => s !== skill),
      });
    }
  }

  function toggleMustHave(skill: string) {
    if (!activeProfile) return;
    const isMust = mustSet.has(skill.toLowerCase());
    const nextMust = isMust
      ? activeProfile.mustHaveSkills.filter((s) => s.toLowerCase() !== skill.toLowerCase())
      : [...activeProfile.mustHaveSkills, skill];
    updateActive({ mustHaveSkills: nextMust });
  }

  async function handleImportJdText() {
    if (!activeProfile) return;
    const trimmed = jdText.trim();
    if (!trimmed) return;
    setJdLoading(true);
    setJdError(null);
    try {
      const res = await extractJdFromText(trimmed);
      const mergedHard = Array.from(
        new Set([...activeProfile.hardSkills, ...res.extracted_hard_skills])
      );
      const mergedSoft = Array.from(
        new Set([...activeProfile.softSkills, ...res.extracted_soft_skills])
      );
      const mergedMust = Array.from(
        new Set([...activeProfile.mustHaveSkills, ...res.must_have_skills])
      );
      updateActive({
        jobTitle: res.position || activeProfile.jobTitle,
        hardSkills: mergedHard,
        softSkills: mergedSoft,
        mustHaveSkills: mergedMust.length > 0 ? mergedMust : mergedHard.slice(0, 4),
        minExperienceYears:
          res.min_experience_years > 0
            ? res.min_experience_years
            : activeProfile.minExperienceYears,
      });
      setJdText("");
      setShowJdImport(false);
    } catch (err) {
      setJdError(err instanceof Error ? err.message : "ไม่สามารถสกัดเกณฑ์จากข้อความได้");
    } finally {
      setJdLoading(false);
    }
  }

  async function handleImportJd() {
    if (!activeProfile) return;
    const trimmed = jdUrl.trim();
    if (!trimmed) return;
    setJdLoading(true);
    setJdError(null);
    try {
      const res = await extractJdFromUrl(trimmed);
      const mergedHard = Array.from(
        new Set([...activeProfile.hardSkills, ...res.extracted_hard_skills])
      );
      const mergedSoft = Array.from(
        new Set([...activeProfile.softSkills, ...res.extracted_soft_skills])
      );
      const nextMust =
        activeProfile.mustHaveSkills.length > 0
          ? activeProfile.mustHaveSkills
          : mergedHard.slice(0, 4);
      updateActive({
        hardSkills: mergedHard,
        softSkills: mergedSoft,
        mustHaveSkills: nextMust,
      });
      setJdUrl("");
      setShowJdImport(false);
    } catch (err) {
      setJdError(err instanceof Error ? err.message : "ไม่สามารถดึงทักษะจากลิงก์นี้ได้");
    } finally {
      setJdLoading(false);
    }
  }

  const unusedHard = catalogHard.filter(
    (s) =>
      !(activeProfile?.hardSkills ?? []).some(
        (c) => c.toLowerCase() === s.toLowerCase()
      )
  );
  const filteredHard = hardInput.trim()
    ? unusedHard.filter((s) => s.toLowerCase().includes(hardInput.trim().toLowerCase()))
    : unusedHard;

  const unusedSoft = catalogSoft.filter(
    (s) =>
      !(activeProfile?.softSkills ?? []).some(
        (c) => c.toLowerCase() === s.toLowerCase()
      )
  );
  const filteredSoft = softInput.trim()
    ? unusedSoft.filter((s) => s.toLowerCase().includes(softInput.trim().toLowerCase()))
    : unusedSoft;

  const mustCount = (activeProfile?.hardSkills ?? []).filter((s) =>
    mustSet.has(s.toLowerCase())
  ).length;

  const isFilteredView = Boolean(roleSearch.trim() || selectedCategory);

  function renderProfileRow(profile: CriteriaProfile) {
    const active = profile.id === activeProfile?.id;
    return (
      <div
        key={profile.id}
        className={`group flex items-center justify-between rounded-xl px-3 py-2 transition-all ${
          active
            ? "bg-[#EDF2FF] text-accent-dark ring-1.5 ring-accent/45 shadow-[0_2px_8px_rgba(35,71,200,0.08)]"
            : "bg-page/55 text-ink hover:bg-page"
        }`}
      >
        <button
          type="button"
          onClick={() => selectProfile(profile.id)}
          className="min-w-0 flex-1 cursor-pointer text-left outline-none"
        >
          <div className="truncate text-[13px] font-semibold" title={profile.jobTitle}>
            {profile.jobTitle}
          </div>
          <div
            className={`text-[11px] tabular-nums ${
              active ? "text-accent/80" : "text-muted"
            }`}
          >
            ต้องมี {profile.mustHaveSkills.length} · รวม{" "}
            {profile.hardSkills.length + profile.softSkills.length} ทักษะ
          </div>
        </button>
        {profiles.length > 1 && (
          <button
            type="button"
            onClick={() => removeProfile(profile.id)}
            aria-label={`ลบตำแหน่ง ${profile.jobTitle}`}
            className={`ml-2 cursor-pointer rounded-md p-1.5 transition-opacity ${
              active
                ? "text-accent/70 hover:bg-accent/15 hover:text-accent"
                : "text-muted opacity-0 group-hover:opacity-100 hover:bg-black/5 hover:text-bad"
            }`}
          >
            <Trash2 className="size-3.5" aria-hidden />
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
      {/* LEFT: Categorized Real Company Positions List (ALL items browsable, zero 60-cap) */}
      <aside className={`${card} gap-3`}>
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[15px] font-bold tabular-nums">
            ตำแหน่งงาน ({profiles.length})
          </h2>
          <button
            type="button"
            disabled={syncing}
            onClick={handleSyncCompanyCatalog}
            title="ดึงรายชื่อตำแหน่งงานล่าสุดจากระบบบริษัทแบบอ่านอย่างเดียว"
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium text-accent transition-colors hover:bg-accent-soft disabled:cursor-wait disabled:opacity-55"
          >
            <RefreshCw
              className={`size-3.5 ${syncing ? "animate-spin" : ""}`}
              aria-hidden
            />
            {syncing ? "กำลังซิงก์…" : "ซิงก์ล่าสุด"}
          </button>
        </div>

        {/* Search across all real company roles */}
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted"
            aria-hidden
          />
          <input
            value={roleSearch}
            onChange={(e) => setRoleSearch(e.target.value)}
            placeholder="ค้นหาตำแหน่ง ทักษะ หรือสายงาน…"
            className={`${inputCls} w-full pr-8 pl-9`}
          />
          {roleSearch && (
            <button
              type="button"
              onClick={() => setRoleSearch("")}
              aria-label="ล้างคำค้นหา"
              className="absolute top-1/2 right-2 flex size-6 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md text-muted hover:bg-black/5 hover:text-ink"
            >
              <X className="size-3.5" aria-hidden />
            </button>
          )}
        </div>

        {/* Clean Job Category Filter */}
        {profiles.length > 0 && (
          <CustomSelect
            size="sm"
            searchable={false}
            ariaLabel="กรองตามสายงาน"
            value={selectedCategory}
            options={categoryFilterOptions}
            onChange={setSelectedCategory}
          />
        )}

        {syncError && (
          <p role="alert" className="text-xs text-bad">
            {syncError}
          </p>
        )}

        {loadingCatalog ? (
          <div className="flex flex-col gap-2 py-2">
            <div className="h-12 animate-pulse rounded-xl bg-page" />
            <div className="h-12 animate-pulse rounded-xl bg-page" />
            <div className="h-12 animate-pulse rounded-xl bg-page" />
          </div>
        ) : groupedRoles.totalMatched === 0 ? (
          <div className="py-8 text-center text-xs text-muted">
            ไม่พบตำแหน่งงานที่ตรงกับคำค้นหา
          </div>
        ) : (
          <div className="flex max-h-[54vh] flex-col gap-2 overflow-y-auto p-0.5">
            {groupedRoles.groups.map((group) => {
              const isOpen = isFilteredView || Boolean(expandedCategories[group.category]);
              const containsActive = group.items.some((p) => p.id === activeProfile?.id);

              if (selectedCategory) {
                return (
                  <div key={group.category} className="flex flex-col gap-1.5">
                    {group.items.map(renderProfileRow)}
                  </div>
                );
              }

              return (
                <div key={group.category} className="flex flex-col gap-1">
                  <button
                    type="button"
                    onClick={() =>
                      !isFilteredView && toggleCategoryAccordion(group.category)
                    }
                    className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-semibold transition-colors ${
                      isFilteredView
                        ? "cursor-default text-muted"
                        : containsActive
                        ? "cursor-pointer bg-accent/[0.06] text-accent-dark hover:bg-accent/[0.10]"
                        : "cursor-pointer text-ink-2 hover:bg-page"
                    }`}
                  >
                    <span className="flex min-w-0 items-center gap-1.5">
                      {!isFilteredView &&
                        (isOpen ? (
                          <ChevronDown className="size-3.5 shrink-0 text-muted" aria-hidden />
                        ) : (
                          <ChevronRight className="size-3.5 shrink-0 text-muted" aria-hidden />
                        ))}
                      <span className="truncate">{group.category}</span>
                    </span>
                    <span className="shrink-0 rounded-full bg-page px-2 py-0.5 text-[11px] font-semibold text-muted tabular-nums">
                      {group.items.length}
                    </span>
                  </button>

                  {isOpen && (
                    <div className="flex flex-col gap-1.5 pl-1">
                      {group.items.map(renderProfileRow)}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void addProfile();
          }}
          className="flex gap-2 border-t border-line-soft pt-3"
        >
          <input
            value={newRoleName}
            onChange={(e) => setNewRoleName(e.target.value)}
            placeholder="เพิ่มตำแหน่งใหม่…"
            className={`${inputCls} min-w-0 flex-1`}
          />
          <button
            type="submit"
            aria-label="เพิ่มตำแหน่ง"
            className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-ink px-3.5 text-xs font-semibold text-white hover:bg-ink-2"
          >
            <Plus className="size-4" aria-hidden /> เพิ่ม
          </button>
        </form>
      </aside>

      {/* RIGHT: Active Position Editor */}
      <section className="flex flex-col gap-4">
        {!activeProfile ? (
          loadingCatalog ? (
            <div className={`${card} gap-4 py-8`}>
              <div className="h-10 w-2/3 animate-pulse rounded-xl bg-page" />
              <div className="grid gap-4 md:grid-cols-2">
                <div className="h-44 animate-pulse rounded-xl bg-page" />
                <div className="h-44 animate-pulse rounded-xl bg-page" />
              </div>
            </div>
          ) : (
            <div className={`${card} items-center gap-3 py-16 text-center`}>
              <div className="text-base font-semibold text-ink">
                ยังไม่มีตำแหน่งงานในระบบ
              </div>
              <p className="text-sm text-muted">
                กดซิงก์ตำแหน่งงานจริงจากระบบบริษัท หรือเพิ่มตำแหน่งใหม่ทางซ้าย
              </p>
              <button
                type="button"
                disabled={syncing}
                onClick={handleSyncCompanyCatalog}
                className="mt-1 inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl bg-accent px-5 text-sm font-semibold text-white hover:bg-accent-dark disabled:opacity-55"
              >
                <RefreshCw
                  className={`size-4 ${syncing ? "animate-spin" : ""}`}
                  aria-hidden
                />
                {syncing ? "กำลังซิงก์…" : "ซิงก์ตำแหน่งงานบริษัท"}
              </button>
            </div>
          )
        ) : (
          <>
            {/* Selected Role Header + Category + Experience Filter + Optional JD AI Import */}
            <div className={`${card} gap-3.5 py-4`}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <label
                    htmlFor="active-role-name"
                    className="shrink-0 text-sm font-medium text-muted"
                  >
                    ชื่อตำแหน่ง
                  </label>
                  <input
                    id="active-role-name"
                    value={activeProfile.jobTitle}
                    onChange={(e) =>
                      updateActive({ jobTitle: e.target.value }, { debounce: true })
                    }
                    className={`${inputCls} max-w-md flex-1 font-semibold`}
                  />
                </div>
                <div className="flex items-center gap-2">
                  {savedNotice && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-ok-bg px-3 py-1 text-xs font-semibold text-ok">
                      <Check className="size-3.5" aria-hidden /> {savedNotice}
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setShowJdImport((prev) => !prev);
                      setJdError(null);
                    }}
                    className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl border border-black/10 bg-white px-3 text-xs font-semibold text-ink-2 transition-colors hover:bg-page"
                  >
                    <Sparkles className="size-3.5 text-accent" aria-hidden />
                    สร้างเกณฑ์จากประกาศงาน
                  </button>
                </div>
              </div>

              {/* Minimum Experience + Category badge */}
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft pt-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-muted">ประสบการณ์ขั้นต่ำ</span>
                  {EXP_OPTIONS.map((opt) => {
                    const selected = (activeProfile.minExperienceYears ?? 0) === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => updateActive({ minExperienceYears: opt.value })}
                        className={`cursor-pointer rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${
                          selected
                            ? "bg-ink text-white"
                            : "bg-page text-ink-2 hover:bg-line"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>

                <span className="rounded-lg bg-page px-2.5 py-1 text-xs font-medium text-muted">
                  {activeProfile.category || "อื่นๆ"}
                </span>
              </div>

              {/* Collapsible JD AI / URL Import Bar */}
              {showJdImport && (
                <div className="flex flex-col gap-2.5 rounded-xl border border-line bg-page/70 p-3.5">
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setJdMode("text");
                        setJdError(null);
                      }}
                      className={`inline-flex cursor-pointer items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                        jdMode === "text"
                          ? "bg-ink text-white"
                          : "bg-white text-ink-2 hover:bg-line"
                      }`}
                    >
                      <Sparkles className="size-3" aria-hidden />
                      วางข้อความประกาศงาน
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setJdMode("url");
                        setJdError(null);
                      }}
                      className={`inline-flex cursor-pointer items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold transition-colors ${
                        jdMode === "url"
                          ? "bg-ink text-white"
                          : "bg-white text-ink-2 hover:bg-line"
                      }`}
                    >
                      <Link2 className="size-3" aria-hidden />
                      ดึงจากลิงก์เว็บ
                    </button>
                  </div>

                  {jdMode === "text" ? (
                    <div className="flex flex-col gap-2">
                      <textarea
                        rows={3}
                        value={jdText}
                        onChange={(e) => setJdText(e.target.value)}
                        placeholder="วางข้อความรายละเอียดงาน คุณสมบัติ หรือประกาศรับสมัครงานภาษาไทยหรืออังกฤษที่นี่…"
                        className="box-border w-full rounded-xl border border-black/10 bg-white p-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/15"
                      />
                      <div className="flex justify-end">
                        <button
                          type="button"
                          disabled={jdLoading || jdText.trim().length < 10}
                          onClick={handleImportJdText}
                          className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl bg-accent px-4 text-xs font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-55"
                        >
                          {jdLoading ? "กำลังสกัดเกณฑ์…" : "สกัดเกณฑ์และน้ำหนักอัตโนมัติ"}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      <input
                        value={jdUrl}
                        onChange={(e) => setJdUrl(e.target.value)}
                        placeholder="วางลิงก์ประกาศรับสมัครงาน"
                        className={`${inputCls} min-w-60 flex-1`}
                      />
                      <button
                        type="button"
                        disabled={jdLoading || !jdUrl.trim()}
                        onClick={handleImportJd}
                        className="inline-flex h-10 cursor-pointer items-center gap-1.5 rounded-xl bg-accent px-4 text-xs font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"
                      >
                        {jdLoading ? "กำลังดึงข้อมูล…" : "ดึงทักษะอัตโนมัติ"}
                      </button>
                    </div>
                  )}

                  {jdError && (
                    <p role="alert" className="text-xs text-bad">
                      {jdError}
                    </p>
                  )}
                </div>
              )}
            </div>

            {/* Hard & Soft Skill Cards */}
            <div className="grid gap-4 md:grid-cols-2">
              {/* Hard Skills with Primary / Optional toggle */}
              <div className={`${card} gap-3`}>
                <div className="flex items-baseline justify-between gap-2">
                  <h3 className="text-[15px] font-bold">ทักษะเฉพาะทาง</h3>
                  <span className="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2 tabular-nums">
                    ทักษะหลัก {mustCount} / {activeProfile.hardSkills.length}
                  </span>
                </div>

                <p className="text-xs leading-relaxed text-muted">
                  คลิกป้ายทักษะเพื่อสลับ{" "}
                  <span className="font-semibold text-accent">ทักษะหลักที่ต้องมี</span>{" "}
                  กับ <span className="font-medium text-ink-2">ทักษะเสริม</span>
                </p>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    addSkill("hardSkills", hardInput);
                    setHardInput("");
                  }}
                  className="flex gap-2"
                >
                  <input
                    value={hardInput}
                    onChange={(e) => setHardInput(e.target.value)}
                    placeholder="พิมพ์เพิ่ม เช่น React, Docker, Figma"
                    className={`${inputCls} min-w-0 flex-1`}
                  />
                  <button
                    type="submit"
                    className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
                  >
                    <Plus className="size-3.5" aria-hidden /> เพิ่ม
                  </button>
                </form>

                <div className="flex flex-wrap gap-2">
                  {activeProfile.hardSkills.length === 0 && (
                    <span className="text-xs text-muted">
                      ยังไม่มีทักษะเฉพาะทาง — พิมพ์เพิ่มหรือเลือกจากรายการแนะนำด้านล่าง
                    </span>
                  )}
                  {activeProfile.hardSkills.map((skill) => {
                    const isMust = mustSet.has(skill.toLowerCase());
                    return (
                      <span
                        key={skill}
                        className={`inline-flex items-center gap-1 rounded-lg text-[13px] font-medium transition-colors ${
                          isMust
                            ? "bg-accent text-white"
                            : "border border-accent/25 bg-accent-soft text-accent"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => toggleMustHave(skill)}
                          title={
                            isMust
                              ? "คลิกเพื่อเปลี่ยนเป็นทักษะเสริม"
                              : "คลิกเพื่อตั้งเป็นทักษะหลักที่ต้องมี"
                          }
                          className="inline-flex cursor-pointer items-center gap-1.5 py-1.5 pl-2.5 pr-1 outline-none"
                        >
                          <Star
                            className={`size-3 ${isMust ? "fill-white text-white" : "text-accent/60"}`}
                            aria-hidden
                          />
                          {skill}
                        </button>
                        <button
                          type="button"
                          onClick={() => removeSkill("hardSkills", skill)}
                          aria-label={`ลบ ${skill}`}
                          className={`mr-1 cursor-pointer rounded p-1 ${
                            isMust ? "hover:bg-white/15" : "hover:bg-accent/15"
                          }`}
                        >
                          <X className="size-3.5" aria-hidden />
                        </button>
                      </span>
                    );
                  })}
                </div>

                {filteredHard.length > 0 && (
                  <div className="border-t border-line-soft pt-2.5">
                    <div className="mb-1.5 text-xs font-medium text-muted">
                      {hardInput.trim() ? "คำที่ตรงกัน" : "แนะนำยอดนิยม"}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {filteredHard.slice(0, 8).map((skill) => (
                        <button
                          key={skill}
                          type="button"
                          onClick={() => {
                            addSkill("hardSkills", skill);
                            setHardInput("");
                          }}
                          className="cursor-pointer rounded-md border border-line bg-page/60 px-2.5 py-1 text-xs text-ink-2 hover:border-accent hover:text-accent"
                        >
                          + {skill}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Soft Skills */}
              <div className={`${card} gap-3`}>
                <div className="flex items-baseline justify-between">
                  <h3 className="text-[15px] font-bold">ทักษะการทำงาน</h3>
                  <span className="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2 tabular-nums">
                    {activeProfile.softSkills.length} รายการ
                  </span>
                </div>

                <p className="text-xs leading-relaxed text-muted">
                  ตรวจจับทั้งคำสำคัญโดยตรงและบริบทการทำงานจริงในผลงานและโปรเจกต์
                </p>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    addSkill("softSkills", softInput);
                    setSoftInput("");
                  }}
                  className="flex gap-2"
                >
                  <input
                    value={softInput}
                    onChange={(e) => setSoftInput(e.target.value)}
                    placeholder="พิมพ์เพิ่ม เช่น การสื่อสาร, การทำงานเป็นทีม"
                    className={`${inputCls} min-w-0 flex-1`}
                  />
                  <button
                    type="submit"
                    className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-xl bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
                  >
                    <Plus className="size-3.5" aria-hidden /> เพิ่ม
                  </button>
                </form>

                <div className="flex flex-wrap gap-2">
                  {activeProfile.softSkills.length === 0 && (
                    <span className="text-xs text-muted">
                      ยังไม่มีทักษะการทำงาน — พิมพ์เพิ่มหรือเลือกจากรายการแนะนำด้านล่าง
                    </span>
                  )}
                  {activeProfile.softSkills.map((skill) => (
                    <span
                      key={skill}
                      className="inline-flex items-center gap-1 rounded-lg bg-ok-bg px-2.5 py-1.5 text-[13px] font-medium text-ok"
                    >
                      {skill}
                      <button
                        type="button"
                        onClick={() => removeSkill("softSkills", skill)}
                        aria-label={`ลบ ${skill}`}
                        className="cursor-pointer rounded p-0.5 hover:bg-ok/15"
                      >
                        <X className="size-3.5" aria-hidden />
                      </button>
                    </span>
                  ))}
                </div>

                {filteredSoft.length > 0 && (
                  <div className="border-t border-line-soft pt-2.5">
                    <div className="mb-1.5 text-xs font-medium text-muted">
                      {softInput.trim() ? "คำที่ตรงกัน" : "แนะนำยอดนิยม"}
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {filteredSoft.slice(0, 8).map((skill) => (
                        <button
                          key={skill}
                          type="button"
                          onClick={() => {
                            addSkill("softSkills", skill);
                            setSoftInput("");
                          }}
                          className="cursor-pointer rounded-md border border-line bg-page/60 px-2.5 py-1 text-xs text-ink-2 hover:border-ok hover:text-ok"
                        >
                          + {skill}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
