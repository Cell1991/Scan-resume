import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { CriteriaManager } from "@/components/criteria/CriteriaManager";

export default function CriteriaPage() {
  return (
    <>
      <Navbar active="criteria" />
      <main className="mx-auto box-border max-w-[1240px] px-8 pt-5 pb-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl leading-tight font-bold">ตั้งค่าเกณฑ์</h1>
            <p className="mt-0.5 text-sm text-[#565B67]">
              กำหนดตำแหน่งงานและเพิ่ม/ลบ Hard Skill และ Soft Skill ที่ต้องการใช้ตรวจเรซูเม่
            </p>
          </div>
          <Link
            href="/"
            className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-accent px-5 text-sm font-semibold text-white hover:bg-accent-dark"
          >
            <ArrowLeft className="size-4" aria-hidden />
            บันทึกและกลับไปหน้าสแกนเรซูเม่
          </Link>
        </div>
        <CriteriaManager />
      </main>
    </>
  );
}
