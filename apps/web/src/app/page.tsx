import { Navbar } from "@/components/Navbar";
import { ResumeScanner } from "@/components/scanner";

export default function HomePage() {
  return (
    <>
      <Navbar active="scan" />

      <main className="mx-auto box-border max-w-310 px-8 pt-8 pb-14">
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
