import { ScanLine } from "lucide-react";
import { ResumeScanner } from "@/components/scanner";

export default function HomePage() {
  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-4 px-8 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex size-[34px] items-center justify-center rounded-[9px] bg-ink">
              <ScanLine className="size-[18px] text-white" aria-hidden />
            </div>
            <span className="text-[17px] font-bold">Resume Scanner</span>
          </div>
          <nav className="flex flex-wrap gap-1">
            <a
              href="/"
              aria-current="page"
              className="rounded-lg bg-accent-soft px-3.5 py-2.5 text-sm font-semibold text-accent"
            >
              สแกนเรซูเม่
            </a>
            <a href="#" className="rounded-lg px-3.5 py-2.5 text-sm text-[#4A4F5C] hover:bg-page">
              ประวัติการสแกน
            </a>
            <a href="#" className="rounded-lg px-3.5 py-2.5 text-sm text-[#4A4F5C] hover:bg-page">
              ตั้งค่าเกณฑ์
            </a>
          </nav>
        </div>
      </header>

      <main className="mx-auto box-border max-w-[1240px] px-8 pt-8 pb-14">
        <div className="mb-6">
          <h1 className="mb-1.5 text-[30px] leading-[1.3] font-bold">
            สแกนเรซูเม่
          </h1>
          <p className="text-[15px] text-[#565B67]">
            อัปโหลดเรซูเม่ ระบบจะตรวจตามเกณฑ์ที่ตั้งไว้ ดึงข้อมูล ให้คะแนน
            และแนะนำจุดที่ควรแก้
          </p>
        </div>
        <ResumeScanner />
      </main>
    </>
  );
}
