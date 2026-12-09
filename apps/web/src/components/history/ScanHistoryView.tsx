"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Search, Trash2 } from "lucide-react";
import {
  deleteScanHistory,
  getScanHistoryDetail,
  listScanHistory,
} from "@/lib/api";
import { ScanResults } from "@/components/scanner/ScanResults";
import type { ScanHistoryDetail, ScanHistorySummary } from "@/types/scan";

const card = "flex flex-col rounded-[14px] border border-line bg-white p-4";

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

export function ScanHistoryView() {
  const [items, setItems] = useState<ScanHistorySummary[]>([]);
  const [query, setQuery] = useState("");
  const [loadingList, setLoadingList] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ScanHistoryDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const loadList = useCallback(async (search: string) => {
    setLoadingList(true);
    setListError(null);
    try {
      const rows = await listScanHistory(search);
      setItems(rows);
      setSelectedId((prev) => {
        if (prev && rows.some((r) => r.id === prev)) return prev;
        return rows[0]?.id ?? null;
      });
    } catch (err) {
      setListError(err instanceof Error ? err.message : "ไม่สามารถโหลดประวัติการสแกนได้");
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadList(query);
    }, 200);
    return () => window.clearTimeout(timer);
  }, [query, loadList]);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    getScanHistoryDetail(selectedId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        if (!cancelled) setDetail(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingDetail(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  async function handleDelete(id: string) {
    try {
      await deleteScanHistory(id);
      const next = items.filter((item) => item.id !== id);
      setItems(next);
      if (selectedId === id) {
        setSelectedId(next[0]?.id ?? null);
      }
    } catch (err) {
      setListError(err instanceof Error ? err.message : "ไม่สามารถลบรายการได้");
    }
  }

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[340px_minmax(0,1fr)]">
      {/* LEFT: Saved Candidates List */}
      <aside className={`${card} gap-3`}>
        <div className="relative">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted"
            aria-hidden
          />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="ค้นหาชื่อ, อีเมล, ตำแหน่ง..."
            className="box-border h-10 w-full rounded-lg border border-field bg-white pr-3 pl-9 text-sm outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
          />
        </div>

        {listError && (
          <p role="alert" className="text-xs text-bad">
            {listError}
          </p>
        )}

        {loadingList ? (
          <div className="py-10 text-center text-sm text-muted">กำลังโหลดประวัติ...</div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center gap-2 py-10 text-center">
            <div className="text-sm font-semibold text-ink">ยังไม่มีประวัติที่บันทึกไว้</div>
            <p className="text-xs text-muted">
              สแกนเรซูเม่แล้วกดปุ่ม &ldquo;บันทึกผู้สมัคร&rdquo; เพื่อเก็บผลไว้ดูย้อนหลัง
            </p>
            <Link
              href="/"
              className="mt-2 inline-flex h-10 shrink-0 items-center justify-center rounded-xl bg-accent px-5 text-sm font-semibold text-white transition-colors hover:bg-accent-dark"
            >
              ไปหน้าสแกนเรซูเม่
            </Link>
          </div>
        ) : (
          <div className="flex max-h-[68vh] flex-col gap-2 overflow-y-auto pr-0.5">
            {items.map((item) => {
              const selected = item.id === selectedId;
              const scoreCls =
                item.score >= 70
                  ? "bg-ok-bg text-ok"
                  : item.score >= 55
                  ? "bg-warn-bg text-warn"
                  : "bg-bad-bg text-bad";
              return (
                <div
                  key={item.id}
                  className={`group flex items-start justify-between gap-2 rounded-xl border p-3 transition-colors ${
                    selected
                      ? "border-accent bg-accent-soft/60"
                      : "border-line bg-page/40 hover:bg-page"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className="min-w-0 flex-1 cursor-pointer text-left outline-none"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-bold text-ink">
                        {item.candidate_name}
                      </span>
                      <span
                        className={`shrink-0 rounded-md px-2 py-0.5 text-xs font-bold ${scoreCls}`}
                      >
                        {item.score}
                      </span>
                    </div>
                    <div className="mt-0.5 truncate text-xs font-medium text-accent">
                      {item.job_title}
                    </div>
                    <div className="mt-1 truncate text-[11px] text-muted">
                      {item.filename} · {formatDate(item.created_at)}
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    aria-label={`ลบ ${item.candidate_name}`}
                    className="shrink-0 cursor-pointer rounded-md p-1.5 text-muted opacity-0 transition-opacity group-hover:opacity-100 hover:bg-black/5 hover:text-bad"
                  >
                    <Trash2 className="size-3.5" aria-hidden />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </aside>

      {/* RIGHT: Selected Scan Detail */}
      <section className="min-w-0">
        {loadingDetail ? (
          <div className={`${card} py-16 text-center text-sm text-muted`}>
            กำลังโหลดรายละเอียดรายงาน...
          </div>
        ) : detail ? (
          <ScanResults report={detail.report} readOnly />
        ) : (
          <div className={`${card} py-16 text-center text-sm text-muted`}>
            เลือกรายการด้านซ้ายเพื่อดูรายงานผลการสแกนแบบเต็ม
          </div>
        )}
      </section>
    </div>
  );
}
