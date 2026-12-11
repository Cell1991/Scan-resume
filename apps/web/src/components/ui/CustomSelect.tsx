"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Check, ChevronDown } from "lucide-react";

export interface SelectOption {
  value: string;
  label: string;
}

export function CustomSelect({
  value,
  options,
  onChange,
  disabled = false,
  ariaLabel,
  size = "md",
  tone = "outline",
  selectedCard = false,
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
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  const [menuPos, setMenuPos] = useState<{
    top: number;
    left: number;
    width: number;
    openUp: boolean;
  } | null>(null);

  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLUListElement>(null);

  const updatePosition = () => {
    const btn = buttonRef.current;
    if (!btn) return;
    const rect = btn.getBoundingClientRect();
    const estimatedMenuHeight = Math.min(240, options.length * 36 + 12);
    const spaceBelow = window.innerHeight - rect.bottom;
    const openUp = spaceBelow < estimatedMenuHeight && rect.top > spaceBelow;
    setMenuPos({
      top: openUp ? rect.top - 6 : rect.bottom + 6,
      left: rect.left,
      width: Math.max(rect.width, 190),
      openUp,
    });
  };

  useLayoutEffect(() => {
    if (!open) {
      setMenuPos(null);
      return;
    }
    updatePosition();
    window.addEventListener("scroll", updatePosition, true);
    window.addEventListener("resize", updatePosition);
    return () => {
      window.removeEventListener("scroll", updatePosition, true);
      window.removeEventListener("resize", updatePosition);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, options.length]);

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
        <span className="truncate">{current?.label ?? ""}</span>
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
          <ul
            ref={menuRef}
            role="listbox"
            style={{
              position: "fixed",
              top: menuPos.top,
              left: menuPos.left,
              width: menuPos.width,
              transform: menuPos.openUp ? "translateY(-100%)" : undefined,
            }}
            className="z-[90] max-h-60 overflow-y-auto rounded-xl border border-black/10 bg-white p-1.5 shadow-[0_14px_34px_rgba(15,23,42,0.14)]"
          >
            {options.map((opt) => {
              const active = opt.value === value;
              return (
                <li key={opt.value}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={active}
                    onClick={() => {
                      onChange(opt.value);
                      setOpen(false);
                    }}
                    className={`flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors ${
                      active
                        ? "bg-accent-soft font-semibold text-accent"
                        : "font-medium text-ink-2 hover:bg-page hover:text-ink"
                    }`}
                  >
                    <span className="truncate">{opt.label}</span>
                    {active && (
                      <Check className="size-3.5 shrink-0 text-accent" aria-hidden />
                    )}
                  </button>
                </li>
              );
            })}
          </ul>,
          document.body
        )}
    </div>
  );
}
