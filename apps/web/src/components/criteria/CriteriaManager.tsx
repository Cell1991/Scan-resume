"use client";

import { useEffect, useState } from "react";
import { Check, Link2, Plus, RotateCcw, Star, Trash2, X } from "lucide-react";
import { extractJdFromUrl, getSkillsCatalog } from "@/lib/api";
import {
  DEFAULT_PROFILES,
  loadActiveProfileId,
  loadProfiles,
  resetAllProfiles,
  saveActiveProfileId,
  saveProfiles,
  type CriteriaProfile,
} from "@/lib/criteriaStorage";

const card = "flex flex-col rounded-[14px] border border-line bg-white p-5";
const inputCls =
  "box-border h-10 rounded-lg border border-field bg-white px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/20";

const EXP_OPTIONS = [
  { label: "ไม่จำกัด", value: 0 },
  { label: "1+ ปี", value: 1 },
  { label: "2+ ปี", value: 2 },
  { label: "3+ ปี", value: 3 },
  { label: "5+ ปี", value: 5 },
];

export function CriteriaManager() {
  const [profiles, setProfiles] = useState<CriteriaProfile[]>(DEFAULT_PROFILES);
  const [activeId, setActiveId] = useState<string>(DEFAULT_PROFILES[0].id);
  const [newRoleName, setNewRoleName] = useState("");
  const [catalogHard, setCatalogHard] = useState<string[]>([]);
  const [catalogSoft, setCatalogSoft] = useState<string[]>([]);
  const [hardInput, setHardInput] = useState("");
  const [softInput, setSoftInput] = useState("");
  const [savedNotice, setSavedNotice] = useState(false);

  // Collapsible JD URL importer (keeps primary screen calm until needed)
  const [showJdImport, setShowJdImport] = useState(false);
  const [jdUrl, setJdUrl] = useState("");
  const [jdLoading, setJdLoading] = useState(false);
  const [jdError, setJdError] = useState<string | null>(null);

  useEffect(() => {
    const loaded = loadProfiles();
    setProfiles(loaded);
    setActiveId(loadActiveProfileId(loaded));

    getSkillsCatalog()
      .then((cat) => {
        setCatalogHard(cat.hard_skills);
        setCatalogSoft(cat.soft_skills);
      })
      .catch(() => {
        // Autocomplete suggestions are optional
      });
  }, []);

  const activeProfile = profiles.find((p) => p.id === activeId) ?? profiles[0];
  const mustSet = new Set(activeProfile.mustHaveSkills.map((s) => s.toLowerCase()));

  function flashSaved() {
    setSavedNotice(true);
    window.setTimeout(() => setSavedNotice(false), 1800);
  }

  function persistProfiles(next: CriteriaProfile[], nextActiveId = activeId) {
    setProfiles(next);
    setActiveId(nextActiveId);
    saveProfiles(next);
    saveActiveProfileId(nextActiveId);
    flashSaved();
  }

  function selectProfile(id: string) {
    setActiveId(id);
    saveActiveProfileId(id);
  }

  function addProfile() {
    const title = newRoleName.trim();
    if (!title) return;
    const id = `${title.toLowerCase().replace(/[^a-z0-9ก-๙]+/g, "-")}-${Date.now().toString(36)}`;
    const created: CriteriaProfile = {
      id,
      jobTitle: title,
      hardSkills: [],
      softSkills: [],
      mustHaveSkills: [],
      minExperienceYears: 0,
    };
    setNewRoleName("");
    persistProfiles([...profiles, created], id);
  }

  function removeProfile(id: string) {
    if (profiles.length <= 1) return;
    const next = profiles.filter((p) => p.id !== id);
    const nextActiveId = id === activeId ? next[0].id : activeId;
    persistProfiles(next, nextActiveId);
  }

  function updateActive(patch: Partial<CriteriaProfile>) {
    const next = profiles.map((p) =>
      p.id === activeProfile.id ? { ...p, ...patch } : p
    );
    persistProfiles(next);
  }

  function addSkill(group: "hardSkills" | "softSkills", value: string) {
    const cleaned = value.trim();
    if (!cleaned) return;
    const exists = activeProfile[group].some(
      (s) => s.toLowerCase() === cleaned.toLowerCase()
    );
    if (exists) return;
    if (group === "hardSkills") {
      // Newly added hard skills default to Must-Have if fewer than 4 Must-Haves exist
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
    const isMust = mustSet.has(skill.toLowerCase());
    const nextMust = isMust
      ? activeProfile.mustHaveSkills.filter((s) => s.toLowerCase() !== skill.toLowerCase())
      : [...activeProfile.mustHaveSkills, skill];
    updateActive({ mustHaveSkills: nextMust });
  }

  async function handleImportJd() {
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
    (s) => !activeProfile.hardSkills.some((c) => c.toLowerCase() === s.toLowerCase())
  );
  const filteredHard = hardInput.trim()
    ? unusedHard.filter((s) => s.toLowerCase().includes(hardInput.trim().toLowerCase()))
    : unusedHard;

  const unusedSoft = catalogSoft.filter(
    (s) => !activeProfile.softSkills.some((c) => c.toLowerCase() === s.toLowerCase())
  );
  const filteredSoft = softInput.trim()
    ? unusedSoft.filter((s) => s.toLowerCase().includes(softInput.trim().toLowerCase()))
    : unusedSoft;

  const mustCount = activeProfile.hardSkills.filter((s) => mustSet.has(s.toLowerCase())).length;

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[300px_minmax(0,1fr)]">
      {/* LEFT: Job Positions List */}
      <aside className={`${card} gap-3.5`}>
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[15px] font-bold">ตำแหน่งงาน ({profiles.length})</h2>
          <button
            type="button"
            onClick={() => {
              const reset = resetAllProfiles();
              setProfiles(reset.profiles);
              setActiveId(reset.activeProfile.id);
              flashSaved();
            }}
            className="inline-flex cursor-pointer items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-muted hover:bg-page hover:text-ink"
          >
            <RotateCcw className="size-3" aria-hidden /> รีเซ็ต
          </button>
        </div>

        <div className="flex flex-col gap-1.5">
          {profiles.map((profile) => {
            const active = profile.id === activeProfile.id;
            return (
              <div
                key={profile.id}
                className={`group flex items-center justify-between rounded-xl px-3 py-2.5 transition-all ${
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
                  <div className="truncate text-sm font-semibold">{profile.jobTitle}</div>
                  <div className={`text-xs tabular-nums ${active ? "text-accent/80" : "text-muted"}`}>
                    ต้องมี {profile.mustHaveSkills.length} · รวม {profile.hardSkills.length + profile.softSkills.length} ทักษะ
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
          })}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            addProfile();
          }}
          className="flex gap-2 border-t border-line-soft pt-3"
        >
          <input
            value={newRoleName}
            onChange={(e) => setNewRoleName(e.target.value)}
            placeholder="เพิ่มตำแหน่งใหม่..."
            className={`${inputCls} min-w-0 flex-1`}
          />
          <button
            type="submit"
            aria-label="เพิ่มตำแหน่ง"
            className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-lg bg-ink px-3 text-xs font-semibold text-white hover:bg-ink-2"
          >
            <Plus className="size-4" aria-hidden /> เพิ่ม
          </button>
        </form>
      </aside>

      {/* RIGHT: Active Position Editor */}
      <section className="flex flex-col gap-4">
        {/* Selected Role Header + Experience Filter + Optional JD URL Import */}
        <div className={`${card} gap-3.5 py-4`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <label htmlFor="active-role-name" className="shrink-0 text-sm font-medium text-muted">
                ชื่อตำแหน่ง
              </label>
              <input
                id="active-role-name"
                value={activeProfile.jobTitle}
                onChange={(e) => updateActive({ jobTitle: e.target.value })}
                className={`${inputCls} max-w-sm flex-1 font-semibold`}
              />
            </div>
            <div className="flex items-center gap-2">
              {savedNotice && (
                <span className="inline-flex items-center gap-1 rounded-full bg-ok-bg px-3 py-1 text-xs font-semibold text-ok">
                  <Check className="size-3.5" aria-hidden /> บันทึกแล้ว
                </span>
              )}
              <button
                type="button"
                onClick={() => {
                  setShowJdImport((prev) => !prev);
                  setJdError(null);
                }}
                className="inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-lg border border-field bg-white px-3 text-xs font-semibold text-ink-2 transition-colors hover:bg-page"
              >
                <Link2 className="size-3.5 text-accent" aria-hidden />
                ดึงทักษะจากลิงก์งาน
              </button>
            </div>
          </div>

          {/* Minimum Experience quick pills */}
          <div className="flex flex-wrap items-center gap-2 border-t border-line-soft pt-3">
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

          {/* Collapsible JD URL Import Bar */}
          {showJdImport && (
            <div className="flex flex-col gap-2 rounded-xl border border-line bg-page/70 p-3">
              <div className="flex flex-wrap gap-2">
                <input
                  value={jdUrl}
                  onChange={(e) => setJdUrl(e.target.value)}
                  placeholder="วางลิงก์ประกาศรับสมัครงาน (https://...)"
                  className={`${inputCls} min-w-60 flex-1`}
                />
                <button
                  type="button"
                  disabled={jdLoading || !jdUrl.trim()}
                  onClick={handleImportJd}
                  className="inline-flex h-10 cursor-pointer items-center gap-1.5 rounded-lg bg-accent px-4 text-xs font-semibold text-white hover:bg-accent-dark disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {jdLoading ? "กำลังดึงข้อมูล..." : "ดึงทักษะอัตโนมัติ"}
                </button>
              </div>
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
                className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-lg bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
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
                className="inline-flex h-10 shrink-0 cursor-pointer items-center gap-1 rounded-lg bg-accent px-3.5 text-xs font-semibold text-white hover:bg-accent-dark"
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
      </section>
    </div>
  );
}
