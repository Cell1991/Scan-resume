import { Navbar } from "@/components/Navbar";
import { ScanHistoryView } from "@/components/history/ScanHistoryView";

export default function HistoryPage() {
  return (
    <>
      <Navbar active="history" />
      <main className="mx-auto box-border max-w-310 px-8 pt-6 pb-14">
        <div className="mb-5">
          <h1 className="text-2xl leading-tight font-bold">ประวัติการสแกน</h1>
          <p className="mt-1 text-sm text-[#565B67]">
            ดูผลสแกนผู้สมัครที่บันทึกไว้ ค้นหาตามชื่อหรือตำแหน่ง และเปิดดูรายงานย้อนหลังได้ทันที
          </p>
        </div>
        <ScanHistoryView />
      </main>
    </>
  );
}
