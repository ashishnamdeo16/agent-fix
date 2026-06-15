"use client";

import { useEffect, useRef, useState } from "react";

import { getJob, jobEventsUrl } from "@/lib/api";
import type { JobDetail, JobEvent, JobEventType, JobStatus } from "@/lib/types";
import { TERMINAL_STATUSES } from "@/lib/types";

export interface LogLine {
  ts: string;
  text: string;
  kind: "log" | "progress" | "error";
}

export interface StreamState {
  detail: JobDetail | null;
  status: JobStatus | null;
  logs: LogLine[];
  connected: boolean;
  error: string | null;
}

const EVENT_TYPES: JobEventType[] = [
  "job.status",
  "job.progress",
  "step.started",
  "step.finished",
  "execution.created",
  "execution.result",
  "patch.proposed",
  "patch.applied",
  "log",
  "metric",
  "report",
  "error",
];

/**
 * Subscribes to a job's SSE stream. Loads the full detail once, then applies
 * live events and refetches detail when steps/patches/executions or the report
 * change so persisted fields (report_md, diff, pr_summary) stay accurate.
 */
export function useJobStream(jobId: string): StreamState {
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [status, setStatus] = useState<JobStatus | null>(null);
  const [logs, setLogs] = useState<LogLine[]>([]);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const refetchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let cancelled = false;

    const refetchDetail = () => {
      if (refetchTimer.current) clearTimeout(refetchTimer.current);
      refetchTimer.current = setTimeout(async () => {
        try {
          const d = await getJob(jobId);
          if (!cancelled) {
            setDetail(d);
            setStatus(d.status);
          }
        } catch {
          /* transient; stream will trigger another refetch */
        }
      }, 150);
    };

    getJob(jobId)
      .then((d) => {
        if (cancelled) return;
        setDetail(d);
        setStatus(d.status);
      })
      .catch((e) => !cancelled && setError(String(e)));

    const es = new EventSource(jobEventsUrl(jobId));
    es.onopen = () => !cancelled && setConnected(true);
    es.onerror = () => !cancelled && setConnected(false);

    const handle = (raw: MessageEvent) => {
      let evt: JobEvent;
      try {
        evt = JSON.parse(raw.data) as JobEvent;
      } catch {
        return;
      }
      const d = evt.data ?? {};
      switch (evt.type) {
        case "job.status":
          setStatus((d.status as JobStatus) ?? null);
          if (TERMINAL_STATUSES.includes(d.status as JobStatus)) refetchDetail();
          break;
        case "job.progress":
          appendLog(setLogs, evt.ts, String(d.message ?? ""), "progress");
          break;
        case "log":
          appendLog(setLogs, evt.ts, String(d.message ?? ""), "log");
          break;
        case "error":
          appendLog(setLogs, evt.ts, String(d.message ?? "error"), "error");
          setError(String(d.message ?? "error"));
          break;
        case "step.finished":
        case "execution.result":
        case "patch.applied":
        case "patch.proposed":
        case "report":
          refetchDetail();
          break;
        default:
          break;
      }
    };

    EVENT_TYPES.forEach((t) => es.addEventListener(t, handle as EventListener));

    return () => {
      cancelled = true;
      if (refetchTimer.current) clearTimeout(refetchTimer.current);
      es.close();
    };
  }, [jobId]);

  return { detail, status, logs, connected, error };
}

function appendLog(
  setLogs: React.Dispatch<React.SetStateAction<LogLine[]>>,
  ts: string,
  text: string,
  kind: LogLine["kind"],
) {
  if (!text) return;
  setLogs((prev) => [...prev.slice(-400), { ts, text, kind }]);
}
