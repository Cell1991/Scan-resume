import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Scan-Resume | AI Resume Scanner & ATS Optimizer",
  description:
    "Analyze your resume against job descriptions, optimize ATS keywords, improve action verbs, and get HR-style feedback.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
