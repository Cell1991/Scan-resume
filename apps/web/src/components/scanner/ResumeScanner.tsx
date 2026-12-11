"use client";

import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, ScanLine, Upload, X } from "lucide-react";
import { formatFileMeta, scanResume } from "@/lib/api";
import {
  DEFAULT_PROFILES,
  loadActiveCriteria,
  saveActiveProfileId,
  type CriteriaProfile,
} from "@/lib/criteriaStorage";
import { criteriaToJobDescription } from "@/lib/mockCriteria";
import type { ScanReport } from "@/types/scan";
import { ScanResults } from "./ScanResults";

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPTED = [".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp"];

type Stage =
  | { kind: "idle" }
  | { kind: "scanning"; step: string; progress: number }
  | { kind: "done"; report: ScanReport }
  | { kind: "error"; message: string };

const card = "flex flex-col rounded-[14px] border border-line bg-white p-5";

export function ResumeScanner() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [profiles, setProfiles] = useState<CriteriaProfile[]>(DEFAULT_PROFILES);
  const [activeId, setActiveId] = useState<string>(DEFAULT_PROFILES[0].id);
  const [stage, setStage] = useState<Stage>({ kind: "idle" });
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    const loaded = loadActiveCriteria();
    setProfiles(loaded.profiles);
    setActiveId(loaded.activeProfile.id);
  }, []);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const lower = file.name.toLowerCase();
    const isImage =
      lower.endsWith(".png") ||
      lower.endsWith(".jpg") ||
      lower.endsWith(".jpeg") ||
      lower.endsWith(".webp");
    if (!isImage) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const criteria = profiles.find((p) => p.id === activeId) ?? profiles[0];

  const scanning = stage.kind === "scanning";

  function pickFile(f: File | undefined) {
    if (!f) return;
    const ok = ACCEPTED.some((ext) => f.name.toLowerCase().endsWith(ext));
    if (!ok) return setFileError("รองรับเฉพาะไฟล์ PDF, DOCX หรือรูปภาพ");
    if (f.size > MAX_BYTES) return setFileError("ไฟล์ใหญ่เกิน 10 MB");
    setFileError(null);
    setFile(f);
    setStage({ kind: "idle" });
  }

  function removeFile() {
    setFile(null);
    setStage({ kind: "idle" });
    if (inputRef.current) inputRef.current.value = "";
  }

  async function scan() {
    if (!file) {
      setFileError("กรุณาเลือกไฟล์เรซูเม่ก่อน");
      return;
    }
    const isImage = previewUrl !== null;
    setStage({
      kind: "scanning",
      step: isImage
        ? "วิเคราะห์ภาพด้วย Neural OCR → อ่านข้อความทุกตัวอักษร → ตรวจตามเกณฑ์"
        : "อ่านข้อความ → ดึงทักษะ → ตรวจตามเกณฑ์",
      progress: 62,
    });

    try {
      const report = await scanResume(
        file,
        criteria.jobTitle,
        criteriaToJobDescription(criteria),
        criteria.hardSkills,
        criteria.softSkills
      );
      setStage({ kind: "done", report });
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "เกิดข้อผิดพลาดระหว่างเชื่อมต่อเซิร์ฟเวอร์หลังบ้าน";
      setStage({ kind: "error", message });
    }
  }

  return (
    <div className="flex flex-wrap items-start gap-6">
      {/* LEFT: input */}
      <section className="no-print flex min-w-0 flex-[1_1_340px] flex-col gap-4">
        <div className={`${card} gap-3.5`}>
          <h2 className="text-base font-semibold">ไฟล์เรซูเม่</h2>
          <label
            htmlFor="resume-file"
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              pickFile(e.dataTransfer.files[0]);
            }}
            className={`relative flex cursor-pointer flex-col items-center gap-2 rounded-xl border-[1.5px] border-dashed px-4 py-6.5 text-center transition-colors focus-within:ring-2 focus-within:ring-accent/30 ${
              dragging ? "border-accent bg-accent-soft" : "border-[#B9C3E6] bg-[#F7F9FF]"
            }`}
          >
            <Upload className="size-7.5 text-accent" strokeWidth={1.8} aria-hidden />
            <span className="text-[15px] font-semibold">ลากไฟล์มาวาง หรือคลิกเพื่อเลือก</span>
            <span className="text-[13px] text-muted">PDF, DOCX หรือรูปภาพ · ไม่เกิน 10 MB</span>
            <input
              ref={inputRef}
              id="resume-file"
              type="file"
              accept={ACCEPTED.join(",")}
              onChange={(e) => pickFile(e.target.files?.[0])}
              className="absolute size-px opacity-0"
            />
          </label>
          {fileError && (
            <p role="alert" className="text-[13px] text-bad">
              {fileError}
            </p>
          )}
          {file && (
            <div className="flex flex-col gap-2.5 rounded-[10px] border border-line p-3">
              <div className="flex items-center gap-3">
                <FileBadge name={file.name} />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-semibold">{file.name}</div>
                  <div className="text-xs text-muted">
                    {formatFileMeta(file)}
                    {stage.kind === "done" && " · สแกนแล้ว"}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={removeFile}
                  disabled={scanning}
                  aria-label="ลบไฟล์"
                  className="flex size-11 cursor-pointer items-center justify-center rounded-lg hover:bg-page disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <X className="size-4.5 text-muted" aria-hidden />
                </button>
              </div>
              {previewUrl && (
                <div className="overflow-hidden rounded-lg border border-line-soft bg-page">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={previewUrl}
                    alt={`ตัวอย่างภาพ ${file.name}`}
                    className="max-h-64 w-full object-contain"
                  />
                </div>
              )}
            </div>
          )}
        </div>

        {/* Active Criteria Custom Dropdown */}
        <div className={`${card} gap-2.5`}>
          <span className="text-sm font-semibold text-ink-2">เกณฑ์ที่ใช้สแกนปัจจุบัน</span>
          <CriteriaDropdown
            profiles={profiles}
            activeProfile={criteria}
            onSelect={(id) => {
              setActiveId(id);
              saveActiveProfileId(id);
            }}
          />
        </div>

        <button
          type="button"
          onClick={scan}
          disabled={scanning}
          className="flex h-13 cursor-pointer items-center justify-center gap-2.5 rounded-xl bg-accent text-base font-semibold text-white transition-colors hover:bg-accent-dark disabled:cursor-wait disabled:opacity-80"
        >
          <ScanLine className="size-5" aria-hidden />
          {scanning ? "กำลังสแกน…" : "สแกนเรซูเม่"}
        </button>
        <p className="text-center text-xs text-muted">
          ไฟล์ของคุณใช้เพื่อวิเคราะห์เท่านั้น ระบบไม่บันทึกไฟล์ไว้
        </p>
      </section>

      {/* RIGHT: results */}
      <section
        aria-live="polite"
        className="flex min-w-0 flex-[999_1_560px] flex-col gap-4"
      >
        {stage.kind === "idle" && (
          <Placeholder
            title="ผลการสแกนจะแสดงที่นี่"
            body="เลือกไฟล์เรซูเม่ แล้วกด “สแกนเรซูเม่”"
          />
        )}
        {stage.kind === "scanning" && (
          <div className="flex flex-col items-center gap-3.5 rounded-[14px] border border-line bg-white px-6 py-14 text-center">
            <div
              role="progressbar"
              aria-valuenow={stage.progress}
              aria-valuemin={0}
              aria-valuemax={100}
              className="h-2 w-full max-w-90 overflow-hidden rounded-full bg-track"
            >
              <div
                className="h-full rounded-full bg-accent transition-[width] duration-500"
                style={{ width: `${stage.progress}%` }}
              />
            </div>
            <div className="text-[17px] font-semibold">กำลังสแกนเรซูเม่…</div>
            <div className="text-sm text-muted">{stage.step}</div>
          </div>
        )}
        {stage.kind === "done" && (
          <ScanResults
            key={`${file?.name}-${criteria.id}-${stage.report.score}`}
            report={stage.report}
            filename={file?.name ?? ""}
            jobTitle={criteria.jobTitle}
          />
        )}
        {stage.kind === "error" && (
          <Placeholder
            tone="error"
            title="ไม่สามารถสแกนเรซูเม่ได้"
            body={stage.message}
          />
        )}
      </section>
    </div>
  );
}

function FileBadge({ name }: { name: string }) {
  const lower = name.toLowerCase();
  const isPdf = lower.endsWith(".pdf");
  const isDocx = lower.endsWith(".docx");
  return (
    <div
      className={`flex size-9 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold ${
        isPdf ? "bg-bad-bg text-bad" : isDocx ? "bg-accent-soft text-accent" : "bg-ok-bg text-ok"
      }`}
    >
      {isPdf ? "PDF" : isDocx ? "DOCX" : "IMG"}
    </div>
  );
}

function Placeholder({
  title,
  body,
  tone,
}: {
  title: string;
  body: string;
  tone?: "error";
}) {
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className={`flex flex-col items-center gap-2 rounded-[14px] border px-6 py-14 text-center ${
        tone === "error" ? "border-bad/30 bg-bad-bg" : "border-line bg-white"
      }`}
    >
      <div className={`text-[17px] font-semibold ${tone === "error" ? "text-bad" : ""}`}>
        {title}
      </div>
      <div className="text-sm text-muted">{body}</div>
    </div>
  );
}

function CriteriaDropdown({
  profiles,
  activeProfile,
  onSelect,
}: {
  profiles: CriteriaProfile[];
  activeProfile: CriteriaProfile;
  onSelect: (id: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    function handleEsc(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, []);

  return (
    <div ref={boxRef} className="relative">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((prev) => !prev)}
        className={`flex h-11 w-full cursor-pointer items-center justify-between gap-2.5 rounded-xl border bg-white px-3.5 text-left transition-all outline-none ${
          open
            ? "border-accent ring-2 ring-accent/20"
            : "border-field hover:border-accent/60 hover:bg-[#FAFBFF]"
        }`}
      >
        <span className="truncate text-sm font-semibold text-ink">
          {activeProfile.jobTitle}
        </span>
        <ChevronDown
          className={`size-4 shrink-0 text-muted transition-transform duration-200 ${
            open ? "rotate-180 text-accent" : ""
          }`}
          aria-hidden
        />
      </button>

      {open && (
        <ul
          role="listbox"
          aria-label="เลือกตำแหน่งงาน"
          className="absolute right-0 left-0 z-30 mt-1.5 flex max-h-64 flex-col gap-0.5 overflow-y-auto rounded-xl border border-line bg-white p-1.5 shadow-[0_12px_32px_rgba(15,23,42,0.12)]"
        >
          {profiles.map((p) => {
            const selected = p.id === activeProfile.id;
            return (
              <li key={p.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={selected}
                  onClick={() => {
                    onSelect(p.id);
                    setOpen(false);
                  }}
                  className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors ${
                    selected
                      ? "bg-accent-soft font-semibold text-accent"
                      : "text-ink hover:bg-page"
                  }`}
                >
                  <span className="truncate">{p.jobTitle}</span>
                  {selected && <Check className="size-4 shrink-0 text-accent" aria-hidden />}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
