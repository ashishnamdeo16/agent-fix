import type { JobStatus } from "@/lib/types";

const STYLES: Record<string, string> = {
  PENDING: "bg-slate-700/40 text-slate-300 ring-slate-600/40",
  QUEUED: "bg-sky-500/15 text-sky-300 ring-sky-500/30",
  RUNNING: "bg-amber-500/15 text-amber-300 ring-amber-500/30 animate-pulse",
  SUCCEEDED: "bg-emerald-500/15 text-emerald-300 ring-emerald-500/30",
  FAILED: "bg-rose-500/15 text-rose-300 ring-rose-500/30",
  EXHAUSTED: "bg-orange-500/15 text-orange-300 ring-orange-500/30",
  CANCELLED: "bg-slate-600/30 text-slate-400 ring-slate-600/40",
};

export function StatusBadge({ status }: { status: JobStatus | string | null }) {
  const key = status ?? "PENDING";
  const cls = STYLES[key] ?? STYLES.PENDING;
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}
    >
      {key}
    </span>
  );
}

const RESULT_STYLES: Record<string, string> = {
  PASS: "text-emerald-400",
  FAIL: "text-rose-400",
  ERROR: "text-orange-400",
  TIMEOUT: "text-amber-400",
};

export function ResultText({ result }: { result: string | null }) {
  if (!result) return <span className="text-slate-500">—</span>;
  return (
    <span className={RESULT_STYLES[result] ?? "text-slate-400"}>{result}</span>
  );
}
