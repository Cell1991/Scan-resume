import Link from "next/link";

export function Navbar({ active }: { active: "scan" | "history" | "criteria" }) {
  const activeCls =
    "rounded-lg bg-accent-soft px-3.5 py-2.5 text-sm font-semibold text-accent";
  const idleCls =
    "rounded-lg px-3.5 py-2.5 text-sm text-[#4A4F5C] hover:bg-page";

  return (
    <header className="no-print border-b border-line bg-white">
      <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-4 px-8 py-3.5">
        <Link href="/" className="flex items-center gap-2.5">
          <svg
            viewBox="0 0 64 64"
            width={36}
            height={36}
            fill="none"
            className="size-9 shrink-0"
            aria-hidden
          >
            <defs>
              <linearGradient
                id="nav-atom-core"
                x1="25"
                y1="25"
                x2="39"
                y2="39"
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#3B66F5" />
                <stop offset="100%" stopColor="#1B38A3" />
              </linearGradient>
            </defs>

            <g transform="rotate(-16 32 32)">
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M4 32C4 25.37 16.54 20 32 20C47.46 20 60 25.37 60 32C60 38.63 47.46 44 32 44C16.54 44 4 38.63 4 32ZM7.2 30.8C7.2 25.55 18.3 21.4 32 21.4C45.7 21.4 56.8 25.55 56.8 30.8C56.8 36.05 45.7 40.2 32 40.2C18.3 40.2 7.2 36.05 7.2 30.8Z"
                fill="#0F172A"
              />
              <circle cx="51.5" cy="24.2" r="3.4" fill="#2347C8" />
            </g>

            <g transform="rotate(44 32 32)">
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M4 32C4 25.37 16.54 20 32 20C47.46 20 60 25.37 60 32C60 38.63 47.46 44 32 44C16.54 44 4 38.63 4 32ZM7.2 30.8C7.2 25.55 18.3 21.4 32 21.4C45.7 21.4 56.8 25.55 56.8 30.8C56.8 36.05 45.7 40.2 32 40.2C18.3 40.2 7.2 36.05 7.2 30.8Z"
                fill="#2347C8"
              />
              <circle cx="12.5" cy="24.2" r="3.4" fill="#0F172A" />
            </g>

            <g transform="rotate(104 32 32)">
              <path
                fillRule="evenodd"
                clipRule="evenodd"
                d="M4 32C4 25.37 16.54 20 32 20C47.46 20 60 25.37 60 32C60 38.63 47.46 44 32 44C16.54 44 4 38.63 4 32ZM7.2 30.8C7.2 25.55 18.3 21.4 32 21.4C45.7 21.4 56.8 25.55 56.8 30.8C56.8 36.05 45.7 40.2 32 40.2C18.3 40.2 7.2 36.05 7.2 30.8Z"
                fill="#0F172A"
              />
              <circle cx="51.5" cy="24.2" r="3.4" fill="#2347C8" />
            </g>

            <circle cx="32" cy="32" r="6.4" fill="url(#nav-atom-core)" />
          </svg>
          <span className="text-[17px] font-bold tracking-tight text-ink">
            คัดกรองเรซูเม่
          </span>
        </Link>
        <nav className="flex flex-wrap gap-1">
          <Link
            href="/"
            aria-current={active === "scan" ? "page" : undefined}
            className={active === "scan" ? activeCls : idleCls}
          >
            สแกนเรซูเม่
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
