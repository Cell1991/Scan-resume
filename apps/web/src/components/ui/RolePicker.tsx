"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Search, X } from "lucide-react";

export interface RoleOption {
  value: string;
  label: string;
  category: string;
}

const ITEM_HEIGHT = 40;
const VIEWPORT_HEIGHT = 388;
const OVERSCAN_PX = 200;

export function RolePicker({
  value,
  options,
  onChange,
  disabled = false,
  ariaLabel,
  size = "md",
  tone = "outline",
  selectedCard = false,
  placeholder = "เลือกตำแหน่ง…",
  categoryOrder,
  renderTrigger,
  className = "",
}: {
  value: string;
  options: RoleOption[];
  onChange: (value: string) => void;
  disabled?: boolean;
  ariaLabel?: string;
  size?: "sm" | "md";
  tone?: "outline" | "tonal";
  selectedCard?: boolean;
  placeholder?: string;
  categoryOrder?: readonly string[];
  renderTrigger?: (openPicker: () => void) => React.ReactNode;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeCategory, setActiveCategory] = useState("");
  const [scrollTop, setScrollTop] = useState(0);

  const searchInputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  const current = useMemo(
    () => options.find((o) => o.value === value) ?? options[0],
    [options, value]
  );

  // Ordered vertical category list with counts
  const categories = useMemo(() => {
    const counts = new Map<string, number>();
    for (const opt of options) {
      const cat = opt.category || "อื่นๆ";
      counts.set(cat, (counts.get(cat) ?? 0) + 1);
    }
    const ordered: { name: string; count: number }[] = [];
    if (categoryOrder) {
      for (const name of categoryOrder) {
        const count = counts.get(name);
        if (count) {
          ordered.push({ name, count });
          counts.delete(name);
        }
      }
    }
    for (const [name, count] of counts.entries()) {
      ordered.push({ name, count });
    }
    return ordered;
  }, [options, categoryOrder]);

  // Filter roles cleanly by category + search query
  const filteredOptions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const pool = activeCategory
      ? options.filter((o) => (o.category || "อื่นๆ") === activeCategory)
      : options;

    if (!q) return pool;

    const starts: RoleOption[] = [];
    const contains: RoleOption[] = [];
    const catHits: RoleOption[] = [];
    for (const opt of pool) {
      const low = opt.label.toLowerCase();
      if (low.startsWith(q)) {
        starts.push(opt);
      } else if (low.includes(q)) {
        contains.push(opt);
      } else if ((opt.category || "").toLowerCase().includes(q)) {
        catHits.push(opt);
      }
    }
    return [...starts, ...contains, ...catHits];
  }, [options, activeCategory, searchQuery]);

  const totalHeight = filteredOptions.length * ITEM_HEIGHT;

  const visibleSlice = useMemo(() => {
    const startIdx = Math.max(
      0,
      Math.floor((scrollTop - OVERSCAN_PX) / ITEM_HEIGHT)
    );
    const endIdx = Math.min(
      filteredOptions.length,
      Math.ceil((scrollTop + VIEWPORT_HEIGHT + OVERSCAN_PX) / ITEM_HEIGHT)
    );
    const items: { opt: RoleOption; idx: number; top: number }[] = [];
    for (let i = startIdx; i < endIdx; i++) {
      items.push({
        opt: filteredOptions[i],
        idx: i,
        top: i * ITEM_HEIGHT,
      });
    }
    return items;
  }, [filteredOptions, scrollTop]);

  // Open modal: default to the active role's category, focus search, scroll to active role
  useEffect(() => {
    if (!open) {
      setSearchQuery("");
      setActiveCategory("");
      setScrollTop(0);
      return;
    }
    if (current?.category) {
      setActiveCategory(current.category);
    }
    const frame = window.requestAnimationFrame(() => {
      searchInputRef.current?.focus();
    });
    return () => window.cancelAnimationFrame(frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Scroll to active role when opening or switching category
  useEffect(() => {
    if (!open || searchQuery.trim()) {
      if (listRef.current) listRef.current.scrollTop = 0;
      setScrollTop(0);
      return;
    }
    const idx = filteredOptions.findIndex((o) => o.value === value);
    const target = idx > 3 ? Math.max(0, idx * ITEM_HEIGHT - 120) : 0;
    if (listRef.current) {
      listRef.current.scrollTop = target;
    }
    setScrollTop(target);
  }, [open, activeCategory, searchQuery, filteredOptions, value]);

  // Escape key & body scroll lock while modal is open
  useEffect(() => {
    if (!open) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const triggerSize =
    size === "sm"
      ? "h-8 rounded-lg px-2.5 text-xs"
      : "h-10 rounded-xl px-3.5 text-sm";

  const triggerStyle =
    tone === "tonal"
      ? open
        ? "border-transparent bg-accent/12 text-accent-dark ring-1.5 ring-accent/30"
        : selectedCard
        ? "border-transparent bg-accent/[0.08] text-ink hover:bg-accent/[0.13]"
        : "border-transparent bg-black/[0.045] text-ink-2 hover:bg-black/[0.08] hover:text-ink"
      : open
      ? "border-accent bg-white text-ink ring-2 ring-accent/15"
      : "border-black/10 bg-white text-ink hover:border-black/20 hover:bg-[#FAFBFD]";

  return (
    <div className={`relative ${className}`}>
      {renderTrigger ? (
        renderTrigger(() => !disabled && setOpen(true))
      ) : (
        <button
          type="button"
          disabled={disabled}
          aria-label={ariaLabel}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => !disabled && setOpen(true)}
          className={`flex w-full cursor-pointer items-center justify-between gap-2 border text-left font-medium transition-all outline-none disabled:cursor-not-allowed disabled:opacity-50 ${triggerSize} ${triggerStyle}`}
        >
          <span className={`truncate ${current ? "" : "text-muted"}`}>
            {current?.label ?? placeholder}
          </span>
          <ChevronDown
            className={`size-3.5 shrink-0 text-muted transition-transform duration-150 ${
              open ? "rotate-180 text-accent" : ""
            }`}
            aria-hidden
          />
        </button>
      )}

      {open &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label={ariaLabel || "เลือกตำแหน่งงาน"}
            onClick={() => setOpen(false)}
            className="fixed inset-0 z-[100] flex items-center justify-center bg-ink/30 p-4 backdrop-blur-[2px]"
          >
            <div
              onClick={(e) => e.stopPropagation()}
              className="flex w-full max-w-[740px] flex-col overflow-hidden rounded-2xl border border-black/10 bg-white shadow-[0_24px_60px_rgba(15,23,42,0.20)]"
            >
              {/* TOP: Symmetric Full-Width Search Header */}
              <div className="flex items-center gap-2.5 border-b border-line-soft px-4 py-3">
                <Search className="size-4 shrink-0 text-muted" aria-hidden />
                <input
                  ref={searchInputRef}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && filteredOptions.length > 0) {
                      e.preventDefault();
                      onChange(filteredOptions[0].value);
                      setOpen(false);
                    }
                  }}
                  placeholder="ค้นหาตำแหน่งงาน หรือสายงาน…"
                  className="h-8 min-w-0 flex-1 bg-transparent text-sm text-ink outline-none placeholder:text-muted"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => {
                      setSearchQuery("");
                      searchInputRef.current?.focus();
                    }}
                    aria-label="ล้างคำค้นหา"
                    className="flex size-7 cursor-pointer items-center justify-center rounded-lg text-muted hover:bg-page hover:text-ink"
                  >
                    <X className="size-3.5" aria-hidden />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  aria-label="ปิดหน้าต่างเลือกตำแหน่ง"
                  className="flex size-8 cursor-pointer items-center justify-center rounded-lg border border-black/10 text-muted transition-colors hover:bg-page hover:text-ink"
                >
                  <X className="size-4" aria-hidden />
                </button>
              </div>

              {/* BODY: Symmetric Two-Pane Layout (Left Categories | Right Roles) */}
              <div className="grid grid-cols-1 sm:grid-cols-[235px_minmax(0,1fr)]">
                {/* LEFT PANE: All 9 Categories Vertical (Zero Horizontal Scroll) */}
                <div className="flex max-h-44 flex-col gap-0.5 overflow-y-auto border-b border-line-soft bg-page/45 p-2.5 sm:max-h-[404px] sm:border-r sm:border-b-0">
                  <button
                    type="button"
                    onClick={() => setActiveCategory("")}
                    className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                      activeCategory === ""
                        ? "bg-[#EDF2FF] font-semibold text-accent-dark"
                        : "font-medium text-ink-2 hover:bg-white/80 hover:text-ink"
                    }`}
                  >
                    <span className="truncate">ทั้งหมด</span>
                    <span
                      className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] tabular-nums ${
                        activeCategory === ""
                          ? "bg-accent/15 text-accent-dark"
                          : "text-muted"
                      }`}
                    >
                      {options.length}
                    </span>
                  </button>

                  {categories.map((cat) => {
                    const active = activeCategory === cat.name;
                    return (
                      <button
                        key={cat.name}
                        type="button"
                        onClick={() => setActiveCategory(cat.name)}
                        className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                          active
                            ? "bg-[#EDF2FF] font-semibold text-accent-dark"
                            : "font-medium text-ink-2 hover:bg-white/80 hover:text-ink"
                        }`}
                      >
                        <span className="truncate">{cat.name}</span>
                        <span
                          className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] tabular-nums ${
                            active
                              ? "bg-accent/15 text-accent-dark"
                              : "text-muted"
                          }`}
                        >
                          {cat.count}
                        </span>
                      </button>
                    );
                  })}
                </div>

                {/* RIGHT PANE: Virtualized Role List */}
                <div
                  ref={listRef}
                  role="listbox"
                  onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}
                  style={{ height: VIEWPORT_HEIGHT }}
                  className="overflow-y-auto p-2"
                >
                  {filteredOptions.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center gap-1.5 text-center">
                      <div className="text-sm font-medium text-ink-2">
                        ไม่พบตำแหน่งงานที่ค้นหา
                      </div>
                      {activeCategory && (
                        <button
                          type="button"
                          onClick={() => setActiveCategory("")}
                          className="cursor-pointer text-xs font-semibold text-accent hover:underline"
                        >
                          ค้นหาในทุกสายงาน
                        </button>
                      )}
                    </div>
                  ) : (
                    <div style={{ height: totalHeight, position: "relative" }}>
                      {visibleSlice.map(({ opt, top }) => {
                        const active = opt.value === value;
                        return (
                          <button
                            key={opt.value}
                            type="button"
                            role="option"
                            aria-selected={active}
                            title={opt.label}
                            style={{
                              position: "absolute",
                              top,
                              left: 0,
                              right: 0,
                              height: ITEM_HEIGHT,
                            }}
                            onClick={() => {
                              onChange(opt.value);
                              setOpen(false);
                            }}
                            className={`flex w-full cursor-pointer items-center justify-between gap-3 rounded-xl px-3 text-left text-[13px] transition-colors ${
                              active
                                ? "bg-accent-soft font-semibold text-accent"
                                : "font-medium text-ink hover:bg-page/80"
                            }`}
                          >
                            <span className="min-w-0 flex-1 truncate">
                              {opt.label}
                            </span>
                            <div className="flex shrink-0 items-center gap-2">
                              {(!activeCategory || searchQuery.trim()) && (
                                <span className="hidden rounded-md bg-page px-2 py-0.5 text-[11px] font-medium text-muted sm:inline-block">
                                  {opt.category}
                                </span>
                              )}
                              {active && (
                                <Check
                                  className="size-4 shrink-0 text-accent"
                                  aria-hidden
                                />
                              )}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
