import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { CriteriaManager } from "@/components/criteria/CriteriaManager";

export const metadata: Metadata = {
  title: "ตั้งค่าเกณฑ์",
};

export default function CriteriaPage() {
  return (
    <>
      <Navbar active="criteria" />
      <main className="mx-auto box-border max-w-[1240px] px-6 pt-7 pb-10 sm:px-8">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-bold tracking-tight text-ink">ตั้งค่าเกณฑ์</h1>
          <Link
            href="/"
            className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-accent px-5 text-sm font-semibold text-white transition-colors hover:bg-accent-dark"
          >
            <ArrowLeft className="size-4" aria-hidden />
            กลับไปหน้าสแกน
          </Link>
        </div>
        <CriteriaManager />
      </main>
    </>
  );
}
