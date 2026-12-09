"use client";

import { useRef, useState } from "react";
import { ScanLine, Upload, X } from "lucide-react";
import { formatFileMeta, scanResume } from "@/lib/api";
import type { ScanReport } from "@/types/scan";
import { ScanResults } from "./ScanResults";

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPTED = [".pdf", ".docx"];

type Stage =
  | { kind: "idle" }
  | { kind: "scanning"; step: string; progress: number }
  | { kind: "done"; report: ScanReport }
  | { kind: "error"; message: string };

const card = "flex flex-col rounded-[14px] border border-line bg-white p-5";
const fieldLabel = "text-[13px] font-medium text-ink-2";
const field =
  "box-border rounded-lg border border-field px-3 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/20";

export function ResumeScanner() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [jobTitle, setJobTitle] = useState("");
  const [jd, setJd] = useState("");
  const [stage, setStage] = useState<Stage>({ kind: "idle" });

  const scanning = stage.kind === "scanning";

  function pickFile(f: File | undefined) {
    if (!f) return;
    const ok = ACCEPTED.some((ext) => f.name.toLowerCase().endsWith(ext));
    if (!ok) return setFileError("รองรับเฉพาะไฟล์ PDF หรือ DOCX");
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
    const hasJob = Boolean(jobTitle.trim() || jd.trim());
    setStage({ kind: "scanning", step: "อัปโหลดและแกะข้อความจากไฟล์", progress: 35 });

    try {
      if (hasJob) {
        setStage({ kind: "scanning", step: "วิเคราะห์โครงสร้าง ATS และเทียบทักษะกับตำแหน่งงาน", progress: 70 });
      }
      const report = await scanResume(file, jobTitle, jd);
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
          <h2 className="text-base font-semibold">1. ไฟล์เรซูเม่</h2>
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
            className={`relative flex cursor-pointer flex-col items-center gap-2 rounded-xl border-[1.5px] border-dashed px-4 py-[26px] text-center transition-colors focus-within:ring-2 focus-within:ring-accent/30 ${
              dragging ? "border-accent bg-accent-soft" : "border-[#B9C3E6] bg-[#F7F9FF]"
            }`}
          >
            <Upload className="size-[30px] text-accent" strokeWidth={1.8} aria-hidden />
            <span className="text-[15px] font-semibold">ลากไฟล์มาวาง หรือคลิกเพื่อเลือก</span>
            <span className="text-[13px] text-muted">PDF หรือ DOCX · ไม่เกิน 10 MB</span>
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
            <div className="flex items-center gap-3 rounded-[10px] border border-line px-3 py-2.5">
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
                <X className="size-[18px] text-muted" aria-hidden />
              </button>
            </div>
          )}
        </div>

        <div className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">
            2. ตำแหน่งงานที่สมัคร{" "}
            <span className="text-[13px] font-normal text-muted">(ไม่บังคับ)</span>
          </h2>
          <label htmlFor="job-title" className={fieldLabel}>
            ชื่อตำแหน่ง
          </label>
          <input
            id="job-title"
            value={jobTitle}
            onChange={(e) => setJobTitle(e.target.value)}
            placeholder="เช่น Frontend Developer"
            className={`${field} h-11`}
          />
          <label htmlFor="jd" className={fieldLabel}>
            รายละเอียดงาน (Job Description)
          </label>
          <textarea
            id="jd"
            rows={5}
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            placeholder="วางรายละเอียดงานจากประกาศรับสมัคร"
            className={`${field} resize-y py-2.5 leading-relaxed`}
          />
        </div>

        <button
          type="button"
          onClick={scan}
          disabled={scanning}
          className="flex h-[52px] cursor-pointer items-center justify-center gap-2.5 rounded-xl bg-accent text-base font-semibold text-white transition-colors hover:bg-accent-dark disabled:cursor-wait disabled:opacity-80"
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
            body="เลือกไฟล์เรซูเม่ ใส่ตำแหน่งงานถ้ามี แล้วกด “สแกนเรซูเม่”"
          />
        )}
        {stage.kind === "scanning" && (
          <div className="flex flex-col items-center gap-3.5 rounded-[14px] border border-line bg-white px-6 py-14 text-center">
            <div
              role="progressbar"
              aria-valuenow={stage.progress}
              aria-valuemin={0}
              aria-valuemax={100}
              className="h-2 w-full max-w-[360px] overflow-hidden rounded-full bg-track"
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
        {stage.kind === "done" && <ScanResults report={stage.report} />}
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
  const isPdf = name.toLowerCase().endsWith(".pdf");
  return (
    <div
      className={`flex size-9 shrink-0 items-center justify-center rounded-lg text-[11px] font-bold ${
        isPdf ? "bg-bad-bg text-bad" : "bg-accent-soft text-accent"
      }`}
    >
      {isPdf ? "PDF" : "DOCX"}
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
