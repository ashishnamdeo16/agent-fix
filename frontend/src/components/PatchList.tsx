import type { Patch } from "@/lib/types";
import { DiffView } from "./DiffView";

const PATCH_STATUS: Record<string, string> = {
  PROPOSED: "text-sky-300",
  APPLIED: "text-emerald-300",
  REJECTED_BY_CRITIC: "text-rose-300",
  FAILED: "text-rose-400",
  REVERTED: "text-slate-400",
};

export function PatchList({ patches }: { patches: Patch[] }) {
  if (patches.length === 0) {
    return <p className="text-sm text-slate-500">No patches generated yet.</p>;
  }
  return (
    <div className="space-y-4">
      {patches.map((p) => (
        <details
          key={p.id}
          className="rounded-lg border border-slate-800 bg-slate-900/40"
          open={p.status === "APPLIED"}
        >
          <summary className="flex cursor-pointer items-center justify-between px-3 py-2 text-sm">
            <span className="flex items-center gap-2">
              <span className={`font-medium ${PATCH_STATUS[p.status] ?? "text-slate-300"}`}>
                {p.status}
              </span>
              <span className="text-xs text-slate-500">iteration {p.iteration}</span>
            </span>
            <span className="text-xs text-slate-500">
              {p.files_changed ?? 0} files · +{p.additions ?? 0} −{p.deletions ?? 0}
              {p.critic_score != null && ` · critic ${p.critic_score.toFixed(2)}`}
            </span>
          </summary>
          <div className="space-y-2 px-3 pb-3">
            {p.rationale && (
              <p className="text-xs text-slate-400">{p.rationale}</p>
            )}
            {p.critic_verdict && (
              <p className="text-xs italic text-slate-500">
                Critic: {p.critic_verdict}
              </p>
            )}
            <DiffView diff={p.diff} />
          </div>
        </details>
      ))}
    </div>
  );
}
