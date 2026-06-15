"use client";

import Link from "next/link";
import { useParams } from "next/navigation";

import { Card } from "@/components/Card";
import { CopyBlock } from "@/components/CopyBlock";
import { DiffView } from "@/components/DiffView";
import { LogViewer } from "@/components/LogViewer";
import { Markdown } from "@/components/Markdown";
import { ExecutionTable, MetricsGrid } from "@/components/Metrics";
import { PatchList } from "@/components/PatchList";
import { StatusBadge } from "@/components/StatusBadge";
import { StepTimeline } from "@/components/StepTimeline";
import { useJobStream } from "@/hooks/useJobStream";

export default function JobDetailPage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;
  const { detail, status, logs, connected, error } = useJobStream(jobId);

  const repo = detail?.repository;
  const repoLabel = repo
    ? `${repo.owner}/${repo.name}`
    : detail?.repository_id?.slice(0, 8) ?? jobId.slice(0, 8);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/" className="text-xs text-slate-500 hover:text-slate-300">
            ← back to dashboard
          </Link>
          <h1 className="mt-1 flex items-center gap-3 text-xl font-bold">
            {repoLabel}
            <StatusBadge status={status ?? detail?.status ?? null} />
          </h1>
          <p className="font-mono text-xs text-slate-500">{jobId}</p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span
            className={`inline-flex h-2 w-2 rounded-full ${
              connected ? "bg-emerald-400" : "bg-slate-600"
            }`}
          />
          <span className="text-slate-500">
            {connected ? "live" : "disconnected"}
          </span>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2 text-sm text-rose-300">
          {error}
        </div>
      )}

      {detail && <MetricsGrid job={detail} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <Card title="Agent reasoning">
            <StepTimeline steps={detail?.steps ?? []} />
          </Card>
          <Card title="Live activity">
            <LogViewer logs={logs} />
          </Card>
        </div>

        <div className="space-y-6">
          <Card title="Test runs">
            <ExecutionTable executions={detail?.executions ?? []} />
          </Card>
          <Card title="Generated patches">
            <PatchList patches={detail?.patches ?? []} />
          </Card>
        </div>
      </div>

      {detail?.diff && (
        <Card
          title="Final diff"
          right={<CopyBlock text={detail.diff} label="Copy diff" />}
        >
          <DiffView diff={detail.diff} />
        </Card>
      )}

      {detail?.pr_summary && (
        <Card
          title="Pull request summary"
          right={<CopyBlock text={detail.pr_summary} label="Copy PR" />}
        >
          <Markdown source={detail.pr_summary} />
        </Card>
      )}

      {detail?.report_md && (
        <Card title="Reasoning report">
          <Markdown source={detail.report_md} />
        </Card>
      )}
    </div>
  );
}
