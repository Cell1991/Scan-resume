import Link from "next/link";

export function Navbar({ active }: { active: "scan" | "history" | "criteria" }) {
  const activeCls =
    "rounded-lg bg-accent-soft px-3.5 py-2.5 text-sm font-semibold text-accent";
  const idleCls =
    "rounded-lg px-3.5 py-2.5 text-sm text-[#4A4F5C] hover:bg-page";

  return (
    <header className="no-print border-b border-line bg-white">
      <div className="mx-auto flex max-w-[1640px] flex-wrap items-center justify-between gap-4 px-8 py-3.5">
        <Link href="/" className="flex items-center gap-2.5">
          <svg
            viewBox="0 0 64 64"
            width={38}
            height={38}
            fill="none"
            className="size-9.5 shrink-0"
            aria-hidden
          >
            <defs>
              <radialGradient id="nav-inet-dot" cx="35%" cy="30%" r="70%">
                <stop offset="0%" stopColor="#8EE43B" />
                <stop offset="55%" stopColor="#48B824" />
                <stop offset="100%" stopColor="#227E18" />
              </radialGradient>
              <linearGradient
                id="nav-iscan-beam"
                x1="28"
                y1="33"
                x2="58"
                y2="33"
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#48B824" stopOpacity="0.2" />
                <stop offset="50%" stopColor="#5FD02D" />
                <stop offset="100%" stopColor="#48B824" stopOpacity="0.2" />
              </linearGradient>
            </defs>

            {/* Outer INET ascending dot arc */}
            <ellipse cx="26.5" cy="55" rx="1.8" ry="1.15" transform="rotate(-14 26.5 55)" fill="url(#nav-inet-dot)" />
            <ellipse cx="20.5" cy="50.5" rx="2.05" ry="1.45" transform="rotate(-24 20.5 50.5)" fill="url(#nav-inet-dot)" />
            <ellipse cx="15.2" cy="44.2" rx="2.35" ry="1.85" transform="rotate(-30 15.2 44.2)" fill="url(#nav-inet-dot)" />
            <ellipse cx="11.8" cy="36.5" rx="2.65" ry="2.25" transform="rotate(-18 11.8 36.5)" fill="url(#nav-inet-dot)" />
            <ellipse cx="11.2" cy="28" rx="2.95" ry="2.65" transform="rotate(-6 11.2 28)" fill="url(#nav-inet-dot)" />
            <ellipse cx="13.8" cy="19.5" rx="3.25" ry="3.05" transform="rotate(10 13.8 19.5)" fill="url(#nav-inet-dot)" />

            {/* Inner INET ascending dot arc */}
            <ellipse cx="34.5" cy="57" rx="1.8" ry="1.15" transform="rotate(-10 34.5 57)" fill="url(#nav-inet-dot)" />
            <ellipse cx="29" cy="53" rx="2.1" ry="1.5" transform="rotate(-18 29 53)" fill="url(#nav-inet-dot)" />
            <ellipse cx="24" cy="47.2" rx="2.45" ry="1.95" transform="rotate(-22 24 47.2)" fill="url(#nav-inet-dot)" />
            <ellipse cx="20.8" cy="39.8" rx="2.8" ry="2.4" transform="rotate(-12 20.8 39.8)" fill="url(#nav-inet-dot)" />
            <ellipse cx="20" cy="31.5" rx="3.15" ry="2.85" transform="rotate(-2 20 31.5)" fill="url(#nav-inet-dot)" />
            <ellipse cx="21.8" cy="22.5" rx="3.5" ry="3.25" transform="rotate(10 21.8 22.5)" fill="url(#nav-inet-dot)" />
            <ellipse cx="26.5" cy="13.5" rx="3.9" ry="3.65" transform="rotate(20 26.5 13.5)" fill="url(#nav-inet-dot)" />

            {/* Scanner viewfinder + resume lines */}
            <path
              d="M36 21H33.5C31.84 21 30.5 22.34 30.5 24V27M50 21H52.5C54.16 21 55.5 22.34 55.5 24V27M36 45H33.5C31.84 45 30.5 43.66 30.5 42V39M50 45H52.5C54.16 45 55.5 43.66 55.5 42V39"
              stroke="#5A6068"
              strokeWidth="3"
              strokeLinecap="round"
            />
            <rect x="35" y="25.5" width="16" height="2.4" rx="1.2" fill="#5A6068" opacity="0.85" />
            <rect x="35" y="38.2" width="11.5" height="2.4" rx="1.2" fill="#5A6068" opacity="0.65" />
            <rect x="28.5" y="31.8" width="29" height="2.5" rx="1.25" fill="url(#nav-iscan-beam)" />
          </svg>
          <span className="flex items-baseline text-[22px] sm:text-[24px] font-bold tracking-[-0.02em]">
            <span className="text-[#38A822]">i</span>
            <span className="text-[#5A6068]">Scan</span>
          </span>
        </Link>
        <nav className="flex flex-wrap gap-1">
          <Link
            href="/"
            aria-current={active === "scan" ? "page" : undefined}
            className={active === "scan" ? activeCls : idleCls}
          >
            สแกน
          </Link>
          <Link
            href="/history"
            aria-current={active === "history" ? "page" : undefined}
            className={active === "history" ? activeCls : idleCls}
          >
            ประวัติ
          </Link>
          <Link
            href="/criteria"
            aria-current={active === "criteria" ? "page" : undefined}
            className={active === "criteria" ? activeCls : idleCls}
          >
            ตั้งค่าเกณฑ์
          </Link>
        </nav>
      </div>
    </header>
  );
}
