"use client";

import { useEffect } from "react";
import { Download, ExternalLink, FileText, X } from "lucide-react";

export function ResumePreviewModal({
  open,
  onClose,
  fileUrl,
  filename,
}: {
  open: boolean;
  onClose: () => void;
  fileUrl: string | null;
  filename: string;
}) {
  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open, onClose]);

  if (!open || !fileUrl) return null;

  const lower = filename.toLowerCase();
  const isPdf = lower.endsWith(".pdf");
  const isImage =
    lower.endsWith(".png") ||
    lower.endsWith(".jpg") ||
    lower.endsWith(".jpeg") ||
    lower.endsWith(".webp");

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`ตัวอย่างเอกสารต้นฉบับ ${filename}`}
      onClick={onClose}
      className="no-print fixed inset-0 z-50 flex items-center justify-center bg-ink/55 p-4 backdrop-blur-[2px] sm:p-6"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="flex h-[88vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-2xl"
      >
        {/* Clean Header Bar */}
        <div className="flex items-center justify-between gap-3 border-b border-line px-5 py-3.5">
          <div className="flex min-w-0 items-center gap-2.5">
            <FileText className="size-4.5 shrink-0 text-accent" aria-hidden />
            <h3 className="truncate text-sm font-semibold text-ink">
              {filename || "เอกสารต้นฉบับ"}
            </h3>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <a
              href={fileUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-field bg-white px-3 text-xs font-medium text-ink-2 transition-colors hover:bg-page"
            >
              <ExternalLink className="size-3.5" aria-hidden />
              เปิดแท็บใหม่
            </a>
            <button
              type="button"
              onClick={onClose}
              aria-label="ปิดหน้าต่างตัวอย่าง"
              className="flex size-8 cursor-pointer items-center justify-center rounded-lg text-muted transition-colors hover:bg-page hover:text-ink"
            >
              <X className="size-4.5" aria-hidden />
            </button>
          </div>
        </div>

        {/* Viewer Surface */}
        <div className="flex-1 overflow-auto bg-[#EEF0F4]">
          {isPdf ? (
            <iframe
              src={fileUrl}
              title={`ตัวอย่างไฟล์ ${filename}`}
              className="h-full w-full border-0 bg-white"
            />
          ) : isImage ? (
            <div className="flex min-h-full items-start justify-center p-4 sm:p-6">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={fileUrl}
                alt={`ตัวอย่างไฟล์ ${filename}`}
                className="max-h-none max-w-full rounded-lg bg-white shadow-sm"
              />
            </div>
          ) : (
            <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
              <FileText className="size-10 text-muted" aria-hidden />
              <div className="text-base font-semibold text-ink">{filename}</div>
              <p className="max-w-sm text-sm text-muted">
                เบราว์เซอร์ไม่สามารถแสดงตัวอย่างไฟล์เอกสารรูปแบบนี้โดยตรงได้ สามารถดาวน์โหลดเพื่อเปิดดูได้ทันที
              </p>
              <a
                href={fileUrl}
                download={filename}
                className="mt-1 inline-flex h-10 items-center gap-2 rounded-lg bg-accent px-4 text-sm font-semibold text-white hover:bg-accent-dark"
              >
                <Download className="size-4" aria-hidden />
                ดาวน์โหลดไฟล์ต้นฉบับ
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
