import type { Metadata } from "next";
import { Navbar } from "@/components/Navbar";
import { ScanHistoryView } from "@/components/history/ScanHistoryView";

export const metadata: Metadata = {
  title: "ประวัติ",
};

export default function HistoryPage() {
  return (
    <>
      <Navbar active="history" />
      <main className="mx-auto box-border max-w-310 px-6 pt-7 pb-14 sm:px-8">
        <h1 className="mb-5 text-2xl font-bold tracking-tight text-ink">
          ประวัติ
        </h1>
        <ScanHistoryView />
      </main>
    </>
  );
}
