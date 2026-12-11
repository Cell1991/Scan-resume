import type { Metadata } from "next";
import { Anuphan, Plus_Jakarta_Sans } from "next/font/google";
import { ScannerSessionProvider } from "@/lib/scannerSession";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-latin",
  display: "swap",
});

const anuphan = Anuphan({
  subsets: ["thai", "latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-thai",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "คัดกรองเรซูเม่",
    template: "%s · คัดกรองเรซูเม่",
  },
  description:
    "อัปโหลดเรซูเม่ทีละใบหรือหลายไฟล์พร้อมกัน เพื่อประเมินความเหมาะสม เทียบทักษะ และเตรียมคำถามสัมภาษณ์",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="th" className={`${plusJakarta.variable} ${anuphan.variable}`}>
      <body className="min-h-screen bg-page font-sans text-ink leading-[1.6] antialiased">
        <ScannerSessionProvider>{children}</ScannerSessionProvider>
      </body>
    </html>
  );
}
