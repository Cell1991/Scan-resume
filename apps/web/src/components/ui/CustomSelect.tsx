"use client";

import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown, Search, X } from "lucide-react";

export interface SelectOption {
  value: string;
  label: string;
  group?: string;
}

const HEADER_HEIGHT = 28;
const OPTION_HEIGHT = 36;
const VIEWPORT_MAX_HEIGHT = 288;
const OVERSCAN_PX = 180;

type VirtualRow =
  | { kind: "header"; key: string; label: string; count: number; y: number; h: number }
  | { kind: "option"; key: string; opt: SelectOption; y: number; h: number };

export function CustomSelect({
  value,
  options,
  onChange,
  disabled = false,
  ariaLabel,
  size = "md",
  tone = "outline",
  selectedCard = false,
  searchable,
  searchPlaceholder = "ค้นหาตำแหน่งหรือสายงาน…",
  placeholder = "",
  groupOrder,
  groupShortLabels,
  className = "",
}: {
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  disabled?: boolean;
  ariaLabel?: string;
  size?: "sm" | "md";
  tone?: "outline" | "tonal";
  selectedCard?: boolean;
  searchable?: boolean;
  searchPlaceholder?: string;
  placeholder?: string;
  groupOrder?: readonly string[];
  groupShortLabels?: Record<string, string>;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [activeGroup, setActiveGroup] = useState("");
  const [scrollTop, setScrollTop] = useState(0);
  const [menuPos, setMenuPos] = useState<{
    top: number;
    left: number;
    width: number;
    openUp: boolean;
  } | null>(null);

  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const isSearchable = searchable ?? options.length > 8;

  const availableGroups = useMemo(() => {
    const counts = new Map<string, number>();
    for (const opt of options) {
      if (!opt.group) continue;
      counts.set(opt.group, (counts.get(opt.group) ?? 0) + 1);
    }
    if (counts.size <= 1) return [] as { name: string; count: number }[];

    const ordered: { name: string; count: number }[] = [];
    if (groupOrder) {
      for (const name of groupOrder) {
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
  }, [options, groupOrder]);

  const hasGroups = availableGroups.length > 1;

  const { rows, totalHeight, selectedRowY } = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    let pool = activeGroup
      ? options.filter((o) => o.group === activeGroup)
      : options;

    if (q) {
      const starts: SelectOption[] = [];
      const contains: SelectOption[] = [];
      const groupHit: SelectOption[] = [];
      for (const opt of pool) {
        const low = opt.label.toLowerCase();
        if (low.startsWith(q)) {
          starts.push(opt);
        } else if (low.includes(q)) {
          contains.push(opt);
        } else if (opt.group && opt.group.toLowerCase().includes(q)) {
          groupHit.push(opt);
        }
      }
      pool = [...starts, ...contains, ...groupHit];
    }

    const built: VirtualRow[] = [];
    let y = 0;
    let foundSelectedY: number | null = null;

    if (hasGroups && !activeGroup && !q) {
      // Group cleanly in natural category order so HR can browse all 550+ roles effortlessly
      const buckets = new Map<string, SelectOption[]>();
      for (const opt of pool) {
        const g = opt.group || "อื่นๆ";
        const arr = buckets.get(g);
        if (arr) arr.push(opt);
        else buckets.set(g, [opt]);
      }
      const orderedNames = availableGroups.map((g) => g.name);
      for (const g of buckets.keys()) {
        if (!orderedNames.includes(g)) orderedNames.push(g);
      }
      for (const gName of orderedNames) {
        const items = buckets.get(gName);
        if (!items || items.length === 0) continue;
        built.push({
          kind: "header",
          key: `hdr:${gName}`,
          label: gName,
          count: items.length,
          y,
          h: HEADER_HEIGHT,
        });
        y += HEADER_HEIGHT;
        for (const opt of items) {
          if (opt.value === value && foundSelectedY === null) {
            foundSelectedY = y;
          }
          built.push({
            kind: "option",
            key: opt.value,
            opt,
            y,
            h: OPTION_HEIGHT,
          });
          y += OPTION_HEIGHT;
        }
      }
    } else {
      for (const opt of pool) {
        if (opt.value === value && foundSelectedY === null) {
          foundSelectedY = y;
        }
        built.push({
          kind: "option",
          key: opt.value,
          opt,
          y,
          h: OPTION_HEIGHT,
        });
        y += OPTION_HEIGHT;
      }
    }

    return { rows: built, totalHeight: y, selectedRowY: foundSelectedY };
  }, [options, searchQuery, activeGroup, hasGroups, availableGroups, value]);

  const visibleRows = useMemo(() => {
    const minY = Math.max(0, scrollTop - OVERSCAN_PX);
    const maxY = scrollTop + VIEWPORT_MAX_HEIGHT + OVERSCAN_PX;
    const out: VirtualRow[] = [];
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (r.y + r.h < minY) continue;
      if (r.y > maxY) break;
      out.push(r);
    }
    return out;
  }, [rows, scrollTop]);

  const updatePosition = (evt?: Event) => {
    if (evt && evt.target instanceof Node && menuRef.current?.contains(evt.target)) {
      return;
    }
    const btn = buttonRef.current;
    if (!btn) return;
    const rect = btn.getBoundingClientRect();
    const estimatedMenuHeight = isSearchable
      ? hasGroups
        ? 392
        : 344
      : Math.min(260, options.length * OPTION_HEIGHT + 16);
    const spaceBelow = window.innerHeight - rect.bottom;
    const openUp = spaceBelow < estimatedMenuHeight && rect.top > spaceBelow;
    const width = Math.min(Math.max(rect.width, 180), window.innerWidth - 24);
    const maxLeft = Math.max(12, window.innerWidth - width - 12);
    setMenuPos({
      top: openUp ? rect.top - 6 : rect.bottom + 6,
      left: Math.min(rect.left, maxLeft),
      width,
      openUp,
    });
  };

  useLayoutEffect(() => {
    if (!open) {
      setMenuPos(null);
      setSearchQuery("");
      setActiveGroup("");
      setScrollTop(0);
      return;
    }
    updatePosition();
    const onScroll = (e: Event) => updatePosition(e);
    const onResize = () => updatePosition();
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onResize);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, options.length, isSearchable, hasGroups]);

  // Focus search input and jump scroll straight to active option on open
  useEffect(() => {
    if (!open) return;
    const frame = window.requestAnimationFrame(() => {
      if (isSearchable) {
        searchInputRef.current?.focus();
      }
      if (listRef.current && selectedRowY !== null) {
        const target = Math.max(0, selectedRowY - 96);
        listRef.current.scrollTop = target;
        setScrollTop(target);
      }
    });
    return () => window.cancelAnimationFrame(frame);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Reset scroll to top when user searches or changes category filter
  useEffect(() => {
    if (!open) return;
    if (listRef.current) {
      listRef.current.scrollTop = 0;
    }
    setScrollTop(0);
  }, [searchQuery, activeGroup, open]);

  useEffect(() => {
    if (!open) return;
    function onPointerDown(e: MouseEvent) {
      const target = e.target as Node;
      if (
        rootRef.current?.contains(target) ||
        menuRef.current?.contains(target)
      ) {
        return;
      }
      setOpen(false);
    }
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const current = options.find((o) => o.value === value) ?? options[0];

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
    <div ref={rootRef} className={`relative ${className}`}>
      <button
        ref={buttonRef}
        type="button"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => !disabled && setOpen((v) => !v)}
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

      {open &&
        menuPos &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            ref={menuRef}
            style={{
              position: "fixed",
              top: menuPos.top,
              left: menuPos.left,
              width: menuPos.width,
              transform: menuPos.openUp ? "translateY(-100%)" : undefined,
            }}
            className="z-[90] flex flex-col overflow-hidden rounded-xl border border-black/10 bg-white shadow-[0_14px_34px_rgba(15,23,42,0.14)]"
          >
            {isSearchable && (
              <div className="flex flex-col gap-2 border-b border-line-soft p-2">
                <div className="relative flex items-center">
                  <Search
                    className="pointer-events-none absolute left-2.5 size-3.5 text-muted"
                    aria-hidden
                  />
                  <input
                    ref={searchInputRef}
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder={searchPlaceholder}
                    className="box-border h-8 w-full rounded-lg border border-black/10 bg-page/55 pr-7 pl-8 text-xs text-ink outline-none focus:border-accent focus:bg-white focus:ring-2 focus:ring-accent/15"
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery("");
                        searchInputRef.current?.focus();
                      }}
                      aria-label="ล้างคำค้นหา"
                      className="absolute right-1.5 flex size-5 cursor-pointer items-center justify-center rounded text-muted hover:bg-black/5 hover:text-ink"
                    >
                      <X className="size-3" aria-hidden />
                    </button>
                  )}
                </div>

                {hasGroups && (
                  <div className="flex items-center gap-1 overflow-x-auto pb-0.5">
                    <button
                      type="button"
                      onClick={() => setActiveGroup("")}
                      className={`shrink-0 cursor-pointer rounded-md px-2 py-1 text-[11px] font-semibold transition-colors ${
                        activeGroup === ""
                          ? "bg-accent text-white"
                          : "bg-page text-ink-2 hover:bg-line"
                      }`}
                    >
                      ทั้งหมด ({options.length})
                    </button>
                    {availableGroups.map((g) => {
                      const active = activeGroup === g.name;
                      const shortLabel = groupShortLabels?.[g.name] ?? g.name;
                      return (
                        <button
                          key={g.name}
                          type="button"
                          title={g.name}
                          onClick={() => setActiveGroup(active ? "" : g.name)}
                          className={`shrink-0 cursor-pointer rounded-md px-2 py-1 text-[11px] font-medium transition-colors tabular-nums ${
                            active
                              ? "bg-accent text-white"
                              : "bg-page text-ink-2 hover:bg-line"
                          }`}
                        >
                          {shortLabel} ({g.count})
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            <div
              ref={listRef}
              role="listbox"
              onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}
              style={{ maxHeight: VIEWPORT_MAX_HEIGHT }}
              className="overflow-y-auto p-1.5"
            >
              {rows.length === 0 ? (
                <div className="px-3 py-5 text-center text-xs text-muted">
                  ไม่พบตำแหน่งที่ค้นหา
                </div>
              ) : (
                <div style={{ height: totalHeight, position: "relative" }}>
                  {visibleRows.map((row) => {
                    if (row.kind === "header") {
                      return (
                        <div
                          key={row.key}
                          style={{
                            position: "absolute",
                            top: row.y,
                            left: 0,
                            right: 0,
                            height: row.h,
                          }}
                          className="flex items-center justify-between px-2.5 text-[11px] font-semibold text-muted"
                        >
                          <span className="truncate">{row.label}</span>
                          <span className="shrink-0 tabular-nums">{row.count}</span>
                        </div>
                      );
                    }

                    const active = row.opt.value === value;
                    return (
                      <button
                        key={row.key}
                        type="button"
                        role="option"
                        aria-selected={active}
                        title={row.opt.label}
                        style={{
                          position: "absolute",
                          top: row.y,
                          left: 0,
                          right: 0,
                          height: row.h,
                        }}
                        onClick={() => {
                          onChange(row.opt.value);
                          setOpen(false);
                        }}
                        className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 text-left text-xs transition-colors ${
                          active
                            ? "bg-accent-soft font-semibold text-accent"
                            : "font-medium text-ink-2 hover:bg-page hover:text-ink"
                        }`}
                      >
                        <span className="truncate">{row.opt.label}</span>
                        {active && (
                          <Check className="size-3.5 shrink-0 text-accent" aria-hidden />
                        )}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
