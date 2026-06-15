import type { Execution, JobDetail } from "@/lib/types";
import { ResultText } from "./StatusBadge";

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/40 px-4 py-3">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-lg font-semibold text-slate-100">{value}</div>
    </div>
  );
}

export function MetricsGrid({ job }: { job: JobDetail }) {
  const last = job.executions[job.executions.length - 1];
  const baseline = job.executions.find((e) => e.iteration === 0);
  const pct = (e?: Execution) =>
    e && e.tests_total ? Math.round(((e.tests_passed ?? 0) / e.tests_total) * 100) : null;

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      <Stat label="Retries" value={`${job.retry_count} / ${job.max_retries}`} />
      <Stat
        label="Pass rate"
        value={pct(last) != null ? `${pct(last)}%` : "—"}
      />
      <Stat label="Tokens" value={job.tokens_used.toLocaleString()} />
      <Stat label="Cost" value={`$${job.cost_usd.toFixed(4)}`} />
      <Stat
        label="Baseline"
        value={<ResultText result={baseline?.result ?? null} />}
      />
      <Stat label="Final" value={<ResultText result={last?.result ?? null} />} />
      <Stat label="Iterations" value={job.executions.length} />
      <Stat
        label="Model"
        value={
          <span className="text-sm">
            {job.model_provider}:{job.model_name}
          </span>
        }
      />
    </div>
  );
}

export function ExecutionTable({ executions }: { executions: Execution[] }) {
  if (executions.length === 0) {
    return <p className="text-sm text-slate-500">No test runs yet.</p>;
  }
  return (
    <table className="w-full text-left text-sm">
      <thead className="text-xs uppercase tracking-wide text-slate-500">
        <tr>
          <th className="py-2">#</th>
          <th>Phase</th>
          <th>Result</th>
          <th>Passed</th>
          <th>Failed</th>
          <th>Duration</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-800">
        {executions.map((e) => (
          <tr key={e.id}>
            <td className="py-2">{e.iteration}</td>
            <td className="text-slate-400">{e.phase}</td>
            <td>
              <ResultText result={e.result} />
            </td>
            <td className="text-emerald-400">{e.tests_passed ?? "—"}</td>
            <td className="text-rose-400">{e.tests_failed ?? "—"}</td>
            <td className="text-slate-400">
              {e.duration_ms != null ? `${(e.duration_ms / 1000).toFixed(1)}s` : "—"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
