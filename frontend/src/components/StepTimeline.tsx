import type { AgentStep } from "@/lib/types";

const STATUS_DOT: Record<string, string> = {
  STARTED: "bg-amber-400",
  SUCCEEDED: "bg-emerald-400",
  FAILED: "bg-rose-400",
  SKIPPED: "bg-slate-500",
};

const TYPE_LABEL: Record<string, string> = {
  INTAKE: "Repository Intake",
  ANALYSIS: "Repository Analysis",
  ENV_DETECT: "Environment Detection",
  DEPS_INSTALL: "Dependency Install",
  BASELINE_TEST: "Baseline Test Run",
  FAILURE_EXTRACT: "Failure Extraction",
  ROOT_CAUSE: "Root Cause Analysis",
  FIX_PLAN: "Fix Planning",
  PATCH_GEN: "Patch Generation",
  PATCH_VALIDATE: "Patch Validation",
  RETEST: "Retest",
  RETRY_PLAN: "Retry Planning",
  REPORT: "Report",
};

export function StepTimeline({ steps }: { steps: AgentStep[] }) {
  if (steps.length === 0) {
    return <p className="text-sm text-slate-500">Waiting for the agent to start…</p>;
  }
  return (
    <ol className="space-y-3">
      {steps.map((step) => (
        <li key={step.id} className="relative pl-6">
          <span
            className={`absolute left-0 top-1.5 h-2.5 w-2.5 rounded-full ${
              STATUS_DOT[step.status] ?? "bg-slate-500"
            }`}
          />
          <div className="flex items-center gap-2">
            <span className="text-sm font-medium text-slate-200">
              {TYPE_LABEL[step.type] ?? step.type}
            </span>
            {step.role && (
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-slate-400">
                {step.role}
              </span>
            )}
            {(step.tokens_in > 0 || step.tokens_out > 0) && (
              <span className="text-[10px] text-slate-500">
                {step.tokens_in + step.tokens_out} tok · ${step.cost_usd.toFixed(4)}
              </span>
            )}
          </div>
          {step.output_summary && (
            <p className="mt-0.5 text-xs text-slate-400">{step.output_summary}</p>
          )}
          {step.reasoning && (
            <p className="mt-1 text-xs italic text-slate-500">{step.reasoning}</p>
          )}
          {step.error && (
            <p className="mt-1 text-xs text-rose-400">{step.error}</p>
          )}
        </li>
      ))}
    </ol>
  );
}
