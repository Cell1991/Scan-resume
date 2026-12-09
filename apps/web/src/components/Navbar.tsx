import Link from "next/link";
import { ScanLine } from "lucide-react";

export function Navbar({ active }: { active: "scan" | "history" | "criteria" }) {
  const activeCls = "rounded-lg bg-accent-soft px-3.5 py-2.5 text-sm font-semibold text-accent";
  const idleCls = "rounded-lg px-3.5 py-2.5 text-sm text-[#4A4F5C] hover:bg-page";

  return (
    <header className="no-print border-b border-line bg-white">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-4 px-8 py-3.5">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex size-[34px] items-center justify-center rounded-[9px] bg-ink">
            <ScanLine className="size-[18px] text-white" aria-hidden />
          </div>
          <span className="text-[17px] font-bold">Resume Scanner</span>
        </Link>
        <nav className="flex flex-wrap gap-1">
          <Link href="/" aria-current={active === "scan" ? "page" : undefined} className={active === "scan" ? activeCls : idleCls}>
            สแกนเรซูเม่
          </Link>
          <Link href="/history" aria-current={active === "history" ? "page" : undefined} className={active === "history" ? activeCls : idleCls}>
            ประวัติการสแกน
          </Link>
          <Link href="/criteria" aria-current={active === "criteria" ? "page" : undefined} className={active === "criteria" ? activeCls : idleCls}>
            ตั้งค่าเกณฑ์
          </Link>
        </nav>
      </div>
    </header>
  );
}
