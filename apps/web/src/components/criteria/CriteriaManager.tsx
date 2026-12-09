"use client";

import { useEffect, useState } from "react";
import { Check, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { getSkillsCatalog } from "@/lib/api";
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

export function CriteriaManager() {
  const [profiles, setProfiles] = useState<CriteriaProfile[]>(DEFAULT_PROFILES);
  const [activeId, setActiveId] = useState<string>(DEFAULT_PROFILES[0].id);
  const [newRoleName, setNewRoleName] = useState("");
  const [catalogHard, setCatalogHard] = useState<string[]>([]);
  const [catalogSoft, setCatalogSoft] = useState<string[]>([]);
  const [hardInput, setHardInput] = useState("");
  const [softInput, setSoftInput] = useState("");
  const [savedNotice, setSavedNotice] = useState(false);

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

  function renameActiveProfile(title: string) {
    const next = profiles.map((p) =>
      p.id === activeProfile.id ? { ...p, jobTitle: title } : p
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
    const next = profiles.map((p) =>
      p.id === activeProfile.id ? { ...p, [group]: [...p[group], cleaned] } : p
    );
    persistProfiles(next);
  }

  function removeSkill(group: "hardSkills" | "softSkills", skill: string) {
    const next = profiles.map((p) =>
      p.id === activeProfile.id
        ? { ...p, [group]: p[group].filter((s) => s !== skill) }
        : p
    );
    persistProfiles(next);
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
                className={`group flex items-center justify-between rounded-xl border px-3 py-2.5 transition-colors ${
                  active
                    ? "border-accent bg-accent-soft text-accent"
                    : "border-transparent bg-page/60 text-ink hover:border-line hover:bg-page"
                }`}
              >
                <button
                  type="button"
                  onClick={() => selectProfile(profile.id)}
                  className="min-w-0 flex-1 cursor-pointer text-left outline-none"
                >
                  <div className="truncate text-sm font-semibold">{profile.jobTitle}</div>
                  <div className={`text-[11px] ${active ? "text-accent/80" : "text-muted"}`}>
                    Hard {profile.hardSkills.length} · Soft {profile.softSkills.length}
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
        {/* Selected Role Header */}
        <div className={`${card} flex-row flex-wrap items-center justify-between gap-3 py-4`}>
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <label htmlFor="active-role-name" className="shrink-0 text-xs font-semibold text-muted">
              ชื่อตำแหน่ง:
            </label>
            <input
              id="active-role-name"
              value={activeProfile.jobTitle}
              onChange={(e) => renameActiveProfile(e.target.value)}
              className={`${inputCls} max-w-sm flex-1 font-semibold`}
            />
          </div>
          {savedNotice && (
            <span className="inline-flex items-center gap-1 rounded-full bg-ok-bg px-3 py-1 text-xs font-semibold text-ok">
              <Check className="size-3.5" aria-hidden /> บันทึกอัตโนมัติแล้ว
            </span>
          )}
        </div>

        {/* Hard & Soft Skill Cards */}
        <div className="grid gap-4 md:grid-cols-2">
          {/* Hard Skills */}
          <div className={`${card} gap-3`}>
            <div className="flex items-baseline justify-between">
              <h3 className="text-[15px] font-bold">Hard Skill (ทักษะเทคนิค)</h3>
              <span className="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2">
                {activeProfile.hardSkills.length} รายการ
              </span>
            </div>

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
                <span className="text-xs text-muted">ยังไม่มี Hard Skill — พิมพ์เพิ่มหรือเลือกด้านล่าง</span>
              )}
              {activeProfile.hardSkills.map((skill) => (
                <span
                  key={skill}
                  className="inline-flex items-center gap-1 rounded-lg bg-accent-soft px-2.5 py-1.5 text-[13px] font-medium text-accent"
                >
                  {skill}
                  <button
                    type="button"
                    onClick={() => removeSkill("hardSkills", skill)}
                    aria-label={`ลบ ${skill}`}
                    className="cursor-pointer rounded p-0.5 hover:bg-accent/15"
                  >
                    <X className="size-3.5" aria-hidden />
                  </button>
                </span>
              ))}
            </div>

            {filteredHard.length > 0 && (
              <div className="border-t border-line-soft pt-2.5">
                <div className="mb-1.5 text-[11px] font-medium text-muted">
                  {hardInput.trim() ? "คำที่ตรงกัน:" : "แนะนำยอดนิยม:"}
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
                      className="cursor-pointer rounded-md border border-line bg-page/60 px-2 py-1 text-xs text-ink-2 hover:border-accent hover:text-accent"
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
              <h3 className="text-[15px] font-bold">Soft Skill (ทักษะการทำงาน)</h3>
              <span className="rounded-full bg-page px-2.5 py-0.5 text-xs font-semibold text-ink-2">
                {activeProfile.softSkills.length} รายการ
              </span>
            </div>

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
                placeholder="พิมพ์เพิ่ม เช่น Leadership, Teamwork"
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
                <span className="text-xs text-muted">ยังไม่มี Soft Skill — พิมพ์เพิ่มหรือเลือกด้านล่าง</span>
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
                <div className="mb-1.5 text-[11px] font-medium text-muted">
                  {softInput.trim() ? "คำที่ตรงกัน:" : "แนะนำยอดนิยม:"}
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
                      className="cursor-pointer rounded-md border border-line bg-page/60 px-2 py-1 text-xs text-ink-2 hover:border-ok hover:text-ok"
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
