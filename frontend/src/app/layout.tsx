import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "AutoFix Agent",
  description:
    "Autonomous software-engineering agent: clone, detect failing tests, fix, retest, report.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <header className="border-b border-slate-800 bg-slate-950/80 backdrop-blur sticky top-0 z-10">
          <div className="mx-auto max-w-6xl px-6 py-4 flex items-center justify-between">
            <Link href="/" className="flex items-center gap-2">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-emerald-500/15 text-emerald-400 font-bold">
                ⚡
              </span>
              <span className="text-lg font-semibold tracking-tight">
                AutoFix Agent
              </span>
            </Link>
            <nav className="text-sm text-slate-400">
              <a
                href="https://github.com"
                className="hover:text-slate-200 transition-colors"
              >
                Autonomous test-fixing agent
              </a>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
