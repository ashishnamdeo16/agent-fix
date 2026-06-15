"use client";

import { useCallback, useEffect, useState } from "react";

import { Card } from "@/components/Card";
import { JobForm } from "@/components/JobForm";
import { JobList } from "@/components/JobList";
import { getHealth, listJobs } from "@/lib/api";
import type { Job } from "@/lib/types";

export default function HomePage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [health, setHealth] = useState<string>("");
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const res = await listJobs();
      setJobs(res.items);
      setError(null);
    } catch (e) {
      setError(String(e instanceof Error ? e.message : e));
    }
  }, []);

  useEffect(() => {
    refresh();
    getHealth()
      .then((h) => setHealth(`${h.status} · ${h.default_model}`))
      .catch(() => setHealth("API unreachable"));
    const id = setInterval(refresh, 4000);
    return () => clearInterval(id);
  }, [refresh]);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Fix failing tests, autonomously
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Point the agent at a repository. It clones in a sandbox, finds failing
          tests, reasons about them, patches, and retests until green.
        </p>
        {health && (
          <p className="mt-2 text-xs text-slate-500">API: {health}</p>
        )}
      </div>

      <Card title="New job">
        <JobForm onCreated={refresh} />
      </Card>

      <Card
        title="Recent jobs"
        right={
          <button
            onClick={refresh}
            className="text-xs text-slate-400 hover:text-slate-200"
          >
            Refresh
          </button>
        }
      >
        {error ? (
          <p className="text-sm text-rose-400">{error}</p>
        ) : (
          <JobList jobs={jobs} />
        )}
      </Card>
    </div>
  );
}
