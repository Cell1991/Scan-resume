import { Navbar } from "@/components/Navbar";
import { ResumeScanner } from "@/components/scanner";

export default function HomePage() {
  return (
    <>
      <Navbar active="scan" />

      <main className="mx-auto box-border max-w-[1640px] px-6 pt-7 pb-14 sm:px-8">
        <h1 className="no-print mb-5 text-2xl font-bold tracking-tight text-ink">
          สแกนเอกสารประวัติผู้สมัครงาน
        </h1>
        <ResumeScanner />
      </main>
    </>
  );
}
