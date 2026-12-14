"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Search, X } from "lucide-react";

export interface RoleOption {
  value: string;
  label: string;
  category: string;
}

const ITEM_HEIGHT = 38;
const VIEWPORT_HEIGHT = 340;
const OVERSCAN_PX = 180;
const PANEL_MAX_WIDTH = 680;
const PANEL_EST_HEIGHT = 408;
const EXIT_DURATION_MS = 130;

interface AnchorCoords {
  isMobile: boolean;
  top: number;
  left: number;
  width: number;
  origin: string;
}

function computeAnchoredPosition(rect: DOMRect): AnchorCoords {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  if (vw < 640) {
    return {
      isMobile: true,
      top: 0,
      left: 0,
      width: vw,
      origin: "50% 100%",
    };
  }

  const width = Math.min(PANEL_MAX_WIDTH, vw - 32);
  const margin = 16;

  // Prefer aligning left edge with trigger; clamp cleanly inside viewport
  let left = rect.left;
  if (left + width > vw - margin) {
    left = Math.max(margin, vw - width - margin);
  }
  if (left < margin) {
    left = margin;
  }

  // Prefer opening below trigger; flip above if bottom overflows and top has room
  const spaceBelow = vh - rect.bottom - margin;
  const spaceAbove = rect.top - margin;
  let top: number;
  let originY = "top";

  if (spaceBelow >= PANEL_EST_HEIGHT || spaceBelow >= spaceAbove) {
    top = Math.min(rect.bottom + 8, vh - PANEL_EST_HEIGHT - margin);
    top = Math.max(margin, top);
    originY = rect.bottom + 8 <= vh - PANEL_EST_HEIGHT - margin ? "top" : "center";
  } else {
    top = Math.max(margin, rect.top - PANEL_EST_HEIGHT - 8);
    originY = "bottom";
  }

  const triggerCenterX = rect.left + rect.width / 2 - left;
  const clampedOriginX = Math.max(24, Math.min(width - 24, triggerCenterX));

  return {
    isMobile: false,
    top: top + window.scrollY,
    left: left + window.scrollX,
    width,
    origin: `${Math.round(clampedOriginX)}px ${originY}`,
  };
}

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
  const [mounted, setMounted] = useState(false);
  const [shown, setShown] = useState(false);
  const [coords, setCoords] = useState<AnchorCoords | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeCategory, setActiveCategory] = useState("");
  const [highlightedIndex, setHighlightedIndex] = useState(-1);
  const [scrollTop, setScrollTop] = useState(0);

  const wrapperRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const closeTimerRef = useRef<number | null>(null);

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

  const updatePosition = useCallback(() => {
    const el = wrapperRef.current;
    if (!el) return;
    setCoords(computeAnchoredPosition(el.getBoundingClientRect()));
  }, []);

  const openPicker = useCallback(() => {
    if (disabled) return;
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
    updatePosition();
    setMounted(true);
    setOpen(true);
  }, [disabled, updatePosition]);

  const closePicker = useCallback(() => {
    setOpen(false);
    setShown(false);
    if (closeTimerRef.current) {
      window.clearTimeout(closeTimerRef.current);
    }
    closeTimerRef.current = window.setTimeout(() => {
      setMounted(false);
      setSearchQuery("");
      setActiveCategory("");
      setHighlightedIndex(-1);
      setScrollTop(0);
    }, EXIT_DURATION_MS);
  }, []);

  useEffect(() => {
    return () => {
      if (closeTimerRef.current) {
        window.clearTimeout(closeTimerRef.current);
      }
    };
  }, []);

  // Coordinate enter animation on next animation frame + focus search
  useEffect(() => {
    if (!open) return;
    if (current?.category) {
      setActiveCategory(current.category);
    }
    let raf2 = 0;
    const raf1 = window.requestAnimationFrame(() => {
      setShown(true);
      raf2 = window.requestAnimationFrame(() => {
        searchInputRef.current?.focus({ preventScroll: true });
      });
    });
    return () => {
      window.cancelAnimationFrame(raf1);
      if (raf2) window.cancelAnimationFrame(raf2);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Keep popover anchored on viewport resize; close if an inner scroll container moves the trigger
  useEffect(() => {
    if (!mounted) return;
    function onAnyScroll(e: Event) {
      const target = e.target;
      if (target instanceof Node && panelRef.current?.contains(target)) {
        return;
      }
      if (target === document || target === document.documentElement || target === document.body) {
        return;
      }
      // An inner container (such as the candidate sidebar list) scrolled away from the anchor
      if (open) closePicker();
    }
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", onAnyScroll, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", onAnyScroll, true);
    };
  }, [mounted, open, updatePosition, closePicker]);

  // Scroll to active role when opening or switching category
  useEffect(() => {
    if (!open) return;
    if (searchQuery.trim()) {
      setHighlightedIndex(filteredOptions.length > 0 ? 0 : -1);
      if (listRef.current) listRef.current.scrollTop = 0;
      setScrollTop(0);
      return;
    }
    const idx = filteredOptions.findIndex((o) => o.value === value);
    setHighlightedIndex(idx);
    const target = idx > 3 ? Math.max(0, idx * ITEM_HEIGHT - 114) : 0;
    if (listRef.current) {
      listRef.current.scrollTop = target;
    }
    setScrollTop(target);
  }, [open, activeCategory, searchQuery, filteredOptions, value]);

  // Escape key listener while open
  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        closePicker();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, closePicker]);

  function ensureIndexVisible(idx: number) {
    const el = listRef.current;
    if (!el || idx < 0) return;
    const itemTop = idx * ITEM_HEIGHT;
    const itemBottom = itemTop + ITEM_HEIGHT;
    if (itemTop < el.scrollTop) {
      el.scrollTop = itemTop;
      setScrollTop(itemTop);
    } else if (itemBottom > el.scrollTop + VIEWPORT_HEIGHT) {
      const next = itemBottom - VIEWPORT_HEIGHT;
      el.scrollTop = next;
      setScrollTop(next);
    }
  }

  function handleSearchKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (filteredOptions.length === 0) return;
      const next = Math.min(filteredOptions.length - 1, highlightedIndex + 1);
      setHighlightedIndex(next);
      ensureIndexVisible(next);
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      if (filteredOptions.length === 0) return;
      const next = Math.max(0, highlightedIndex - 1);
      setHighlightedIndex(next);
      ensureIndexVisible(next);
      return;
    }
    if (e.key === "Enter" && filteredOptions.length > 0) {
      e.preventDefault();
      const target =
        highlightedIndex >= 0 && highlightedIndex < filteredOptions.length
          ? filteredOptions[highlightedIndex]
          : filteredOptions[0];
      onChange(target.value);
      closePicker();
    }
  }

  const triggerSize =
    size === "sm"
      ? "h-8 rounded-lg px-2.5 text-xs"
      : "h-10 rounded-xl px-3.5 text-sm";

  const triggerStyle =
    tone === "tonal"
      ? open
        ? "border-transparent bg-accent/14 text-accent-dark ring-1.5 ring-accent/35"
        : selectedCard
        ? "border-transparent bg-accent/[0.08] text-ink hover:bg-accent/[0.13]"
        : "border-transparent bg-black/[0.045] text-ink-2 hover:bg-black/[0.08] hover:text-ink"
      : open
      ? "border-accent bg-white text-ink ring-2 ring-accent/15"
      : "border-black/10 bg-white text-ink hover:border-black/20 hover:bg-[#FAFBFD]";

  return (
    <div ref={wrapperRef} className={`relative ${className}`}>
      {renderTrigger ? (
        renderTrigger(openPicker)
      ) : (
        <button
          type="button"
          disabled={disabled}
          aria-label={ariaLabel}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={openPicker}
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

      {mounted &&
        coords &&
        typeof document !== "undefined" &&
        createPortal(
          <>
            <div
              aria-hidden
              onClick={closePicker}
              className={`fixed inset-0 z-[99] transition-colors ${
                shown
                  ? coords.isMobile
                    ? "bg-ink/25 duration-200 ease-out"
                    : "bg-transparent duration-150 ease-out"
                  : "bg-transparent duration-150 ease-in"
              }`}
            />
            <div
              ref={panelRef}
              role="dialog"
              aria-modal="true"
              aria-label={ariaLabel || "เลือกตำแหน่งงาน"}
              onClick={(e) => e.stopPropagation()}
              style={
                coords.isMobile
                  ? {
                      position: "fixed",
                      left: 12,
                      right: 12,
                      bottom: 12,
                      zIndex: 100,
                      transformOrigin: "50% 100%",
                    }
                  : {
                      position: "absolute",
                      top: coords.top,
                      left: coords.left,
                      width: coords.width,
                      zIndex: 100,
                      transformOrigin: coords.origin,
                    }
              }
              className={`flex flex-col overflow-hidden rounded-2xl bg-white shadow-[0_18px_48px_-12px_rgba(15,23,42,0.18),0_4px_16px_-4px_rgba(15,23,42,0.08),0_0_0_1px_rgba(15,23,42,0.07)] transition-all will-change-transform ${
                shown
                  ? "translate-y-0 scale-100 opacity-100 duration-200 ease-[cubic-bezier(0.16,1,0.3,1)]"
                  : coords.isMobile
                  ? "translate-y-3 scale-[0.98] opacity-0 duration-150 ease-in"
                  : "-translate-y-1 scale-[0.97] opacity-0 duration-150 ease-in"
              }`}
            >
              {/* TOP: Search Bar */}
              <div className="flex items-center gap-2.5 border-b border-line-soft px-3.5 py-2.5">
                <Search className="size-4 shrink-0 text-muted" aria-hidden />
                <input
                  ref={searchInputRef}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={handleSearchKeyDown}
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
                    className="flex size-7 cursor-pointer items-center justify-center rounded-lg text-muted transition-colors hover:bg-page hover:text-ink"
                  >
                    <X className="size-3.5" aria-hidden />
                  </button>
                )}
                <button
                  type="button"
                  onClick={closePicker}
                  aria-label="ปิดหน้าต่างเลือกตำแหน่ง"
                  className="flex size-7 cursor-pointer items-center justify-center rounded-lg text-muted transition-colors hover:bg-page hover:text-ink"
                >
                  <X className="size-4" aria-hidden />
                </button>
              </div>

              {/* BODY: Anchored Two-Pane Layout */}
              <div className="grid grid-cols-1 sm:grid-cols-[224px_minmax(0,1fr)]">
                {/* LEFT PANE: Categories */}
                <div className="flex max-h-40 flex-col gap-0.5 overflow-y-auto border-b border-line-soft bg-page/45 p-2 sm:max-h-[356px] sm:border-r sm:border-b-0">
                  <button
                    type="button"
                    onClick={() => setActiveCategory("")}
                    className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors ${
                      activeCategory === ""
                        ? "bg-[#EDF2FF] font-semibold text-accent-dark"
                        : "font-medium text-ink-2 hover:bg-white/85 hover:text-ink"
                    }`}
                  >
                    <span className="truncate">ทั้งหมด</span>
                    <span
                      className={`shrink-0 rounded-full px-1.5 py-0.5 text-[11px] tabular-nums ${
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
                        className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors ${
                          active
                            ? "bg-[#EDF2FF] font-semibold text-accent-dark"
                            : "font-medium text-ink-2 hover:bg-white/85 hover:text-ink"
                        }`}
                      >
                        <span className="truncate">{cat.name}</span>
                        <span
                          className={`shrink-0 rounded-full px-1.5 py-0.5 text-[11px] tabular-nums ${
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
                  className="overflow-y-auto p-1.5"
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
                      {visibleSlice.map(({ opt, idx, top }) => {
                        const active = opt.value === value;
                        const kbHighlight = idx === highlightedIndex;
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
                            onMouseEnter={() => setHighlightedIndex(idx)}
                            onClick={() => {
                              onChange(opt.value);
                              closePicker();
                            }}
                            className={`flex w-full cursor-pointer items-center justify-between gap-2.5 rounded-lg px-2.5 text-left text-[13px] transition-colors ${
                              active
                                ? "bg-accent-soft font-semibold text-accent"
                                : kbHighlight
                                ? "bg-page font-medium text-ink"
                                : "font-medium text-ink hover:bg-page/75"
                            }`}
                          >
                            <span className="min-w-0 flex-1 truncate">
                              {opt.label}
                            </span>
                            <div className="flex shrink-0 items-center gap-2">
                              {(!activeCategory || searchQuery.trim()) && (
                                <span className="hidden rounded-md bg-page px-1.5 py-0.5 text-[11px] font-medium text-muted sm:inline-block">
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
          </>,
          document.body
        )}
    </div>
  );
}
