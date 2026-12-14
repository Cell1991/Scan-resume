import { Navbar } from "@/components/Navbar";
import { ScanHistoryView } from "@/components/history/ScanHistoryView";

export default function HistoryPage() {
  return (
    <>
      <Navbar active="history" />
      <main className="mx-auto box-border max-w-[1640px] px-6 pt-7 pb-14 sm:px-8">
        <h1 className="no-print mb-5 text-2xl font-bold tracking-tight text-ink">
          ประวัติ
        </h1>
        <ScanHistoryView />
      </main>
    </>
  );
}
