"use client";

import Link from "next/link";

import type { Job } from "@/lib/types";
import { StatusBadge } from "./StatusBadge";

function shortRepo(job: Job): string {
  return job.repository_id.slice(0, 8);
}

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const s = Math.floor(diff / 1000);
  if (s < 60) return `${s}s ago`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

export function JobList({ jobs }: { jobs: Job[] }) {
  if (jobs.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No jobs yet. Submit a repository above to get started.
      </p>
    );
  }
  return (
    <ul className="divide-y divide-slate-800">
      {jobs.map((job) => (
        <li key={job.id}>
          <Link
            href={`/jobs/${job.id}`}
            className="flex items-center justify-between gap-4 px-1 py-3 transition-colors hover:bg-slate-800/30 rounded-md"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <StatusBadge status={job.status} />
                <span className="truncate font-mono text-sm text-slate-300">
                  {job.id.slice(0, 8)}
                </span>
                <span className="text-xs text-slate-500">
                  repo {shortRepo(job)}
                </span>
              </div>
              <div className="mt-1 text-xs text-slate-500">
                retries {job.retry_count}/{job.max_retries} · {job.tokens_used}{" "}
                tok · ${job.cost_usd.toFixed(4)}
              </div>
            </div>
            <div className="text-right text-xs text-slate-500">
              {timeAgo(job.created_at)}
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}
