import type { Metadata } from "next";
import { Navbar } from "@/components/Navbar";
import { ResumeScanner } from "@/components/scanner";

export const metadata: Metadata = {
  title: "สแกนเรซูเม่",
};

export default function HomePage() {
  return (
    <>
      <Navbar active="scan" />

      <main className="mx-auto box-border max-w-310 px-6 pt-7 pb-14 sm:px-8">
        <h1 className="mb-5 text-2xl font-bold tracking-tight text-ink">
          สแกนเรซูเม่
        </h1>
        <ResumeScanner />
      </main>
    </>
  );
}
