import { Check } from "lucide-react";
import type { ScanReport, TipLevel } from "@/lib/mock-scan";

const card = "flex flex-col rounded-[14px] border border-line bg-white p-5";

const TIP_STYLE: Record<TipLevel, { label: string; cls: string }> = {
  important: { label: "สำคัญ", cls: "bg-bad-bg text-bad" },
  fix: { label: "ควรแก้", cls: "bg-warn-bg text-warn" },
  suggest: { label: "แนะนำ", cls: "bg-accent-soft text-accent" },
};

function verdict(score: number): string {
  if (score >= 85) return "เหมาะกับตำแหน่งมาก";
  if (score >= 70) return "เหมาะกับตำแหน่งระดับดี";
  if (score >= 55) return "พอใช้ ยังปรับได้อีก";
  return "ยังต้องปรับปรุง";
}

const RADIUS = 54;
const CIRC = 2 * Math.PI * RADIUS;

export function ScanResults({ report }: { report: ScanReport }) {
  const { score, atsPassed, metrics, info, matched, missing, tips } = report;

  return (
    <div className="flex flex-col gap-4">
      {/* score */}
      <div className="flex flex-wrap items-center gap-7 rounded-[14px] border border-line bg-white p-6">
        <div className="relative size-[132px] shrink-0">
          <svg
            width="132"
            height="132"
            viewBox="0 0 132 132"
            role="img"
            aria-label={`คะแนนรวม ${score} จาก 100`}
          >
            <circle cx="66" cy="66" r={RADIUS} fill="none" stroke="var(--color-track)" strokeWidth="12" />
            <circle
              cx="66"
              cy="66"
              r={RADIUS}
              fill="none"
              stroke="var(--color-accent)"
              strokeWidth="12"
              strokeLinecap="round"
              strokeDasharray={CIRC}
              strokeDashoffset={CIRC * (1 - score / 100)}
              transform="rotate(-90 66 66)"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[34px] leading-none font-bold">{score}</span>
            <span className="text-xs text-muted">จาก 100</span>
          </div>
        </div>
        <div className="flex min-w-0 flex-[1_1_280px] flex-col gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-lg font-bold">{verdict(score)}</span>
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                atsPassed ? "bg-ok-bg text-ok" : "bg-warn-bg text-warn"
              }`}
            >
              {atsPassed ? "ผ่านเกณฑ์ ATS" : "ยังไม่ผ่านเกณฑ์ ATS"}
            </span>
          </div>
          {metrics.map((m) => (
            <div
              key={m.label}
              className="grid grid-cols-[140px_minmax(0,1fr)_40px] items-center gap-3 text-[13px]"
            >
              <span className="text-ink-2">{m.label}</span>
              <div className="h-2 overflow-hidden rounded-full bg-track">
                <div className="h-full rounded-full bg-ink" style={{ width: `${m.value}%` }} />
              </div>
              <span className="text-right font-semibold">{m.value}</span>
            </div>
          ))}
        </div>
      </div>

      {/* extracted + skills */}
      <div className="grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-4">
        <div className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">ข้อมูลที่ดึงได้</h2>
          <dl className="grid grid-cols-[110px_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm">
            {info.map((row) => (
              <div key={row.label} className="contents">
                <dt className="text-muted">{row.label}</dt>
                <dd className="font-medium break-words">{row.value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className={`${card} gap-3`}>
          <h2 className="text-base font-semibold">ทักษะเทียบกับตำแหน่งงาน</h2>
          {matched === null || missing === null ? (
            <p className="text-sm text-muted">
              ใส่ชื่อตำแหน่งหรือรายละเอียดงานด้านซ้าย เพื่อเทียบทักษะกับงานที่สมัคร
            </p>
          ) : (
            <>
              <div className="text-[13px] font-medium text-ink-2">ตรงกับงาน ({matched.length})</div>
              <div className="flex flex-wrap gap-2">
                {matched.length === 0 && <span className="text-[13px] text-muted">ยังไม่พบ</span>}
                {matched.map((s) => (
                  <span
                    key={s}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-ok-bg px-2.5 py-1.5 text-[13px] font-medium text-ok"
                  >
                    <Check className="size-3" strokeWidth={3} aria-hidden />
                    {s}
                  </span>
                ))}
              </div>
              <div className="text-[13px] font-medium text-ink-2">ยังขาด ({missing.length})</div>
              <div className="flex flex-wrap gap-2">
                {missing.length === 0 && <span className="text-[13px] text-muted">ครบตามที่ JD ระบุ</span>}
                {missing.map((s) => (
                  <span
                    key={s}
                    className="rounded-lg border border-dashed border-warn-line bg-warn-bg px-2.5 py-1.5 text-[13px] font-medium text-warn"
                  >
                    + {s}
                  </span>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {/* suggestions */}
      <div className={`${card} gap-1`}>
        <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">คำแนะนำเพื่อปรับปรุง</h2>
          <span className="text-[13px] text-muted">{tips.length} รายการ</span>
        </div>
        {tips.length === 0 && (
          <p className="border-t border-line-soft py-3 text-sm text-muted">ไม่มีจุดที่ต้องแก้ เยี่ยมมาก</p>
        )}
        {tips.map((t, i) => (
          <div key={i} className="flex gap-3.5 border-t border-line-soft py-3">
            <span
              className={`h-fit shrink-0 rounded-md px-2 py-[3px] text-[11px] font-bold ${TIP_STYLE[t.level].cls}`}
            >
              {TIP_STYLE[t.level].label}
            </span>
            <div className="flex flex-col gap-0.5">
              <span className="text-sm font-semibold">{t.title}</span>
              <span className="text-[13px] leading-relaxed text-[#565B67]">{t.body}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="no-print flex flex-wrap justify-end gap-3">
        <button
          type="button"
          onClick={() => window.print()}
          className="h-11 cursor-pointer rounded-[10px] border border-field bg-white px-[18px] text-sm font-medium hover:bg-page"
        >
          ดาวน์โหลดรายงาน PDF
        </button>
      </div>
    </div>
  );
}
