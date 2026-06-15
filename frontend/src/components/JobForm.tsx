"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { createJob } from "@/lib/api";

export function JobForm({ onCreated }: { onCreated?: () => void }) {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [maxRetries, setMaxRetries] = useState<string>("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await createJob(
        url.trim(),
        maxRetries ? Number(maxRetries) : undefined,
      );
      onCreated?.();
      router.push(`/jobs/${res.id}`);
    } catch (err) {
      setError(String(err instanceof Error ? err.message : err));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <div className="flex flex-col gap-3 sm:flex-row">
        <input
          type="url"
          required
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://github.com/owner/repo"
          className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm outline-none placeholder:text-slate-500 focus:border-emerald-500/60 focus:ring-1 focus:ring-emerald-500/40"
        />
        <input
          type="number"
          min={0}
          max={20}
          value={maxRetries}
          onChange={(e) => setMaxRetries(e.target.value)}
          placeholder="retries"
          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm outline-none placeholder:text-slate-500 focus:border-emerald-500/60 sm:w-28"
        />
        <button
          type="submit"
          disabled={submitting || !url.trim()}
          className="rounded-lg bg-emerald-500 px-5 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? "Starting…" : "Fix it"}
        </button>
      </div>
      {error && <p className="text-sm text-rose-400">{error}</p>}
      <p className="text-xs text-slate-500">
        Paste a public GitHub repo with failing tests. The agent clones it in a
        sandbox, diagnoses failures, generates and validates a patch, and retests
        until green or the retry limit is hit.
      </p>
    </form>
  );
}
