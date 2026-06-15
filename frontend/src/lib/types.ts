// TypeScript mirrors of the backend Pydantic DTOs (see backend/app/schemas).

export type JobStatus =
  | "PENDING"
  | "QUEUED"
  | "RUNNING"
  | "SUCCEEDED"
  | "FAILED"
  | "EXHAUSTED"
  | "CANCELLED";

export type ExecutionResult = "PASS" | "FAIL" | "ERROR" | "TIMEOUT";

export interface Repository {
  id: string;
  url: string;
  host: string;
  owner: string | null;
  name: string | null;
  default_branch: string | null;
  language: string;
  size_mb: number | null;
  created_at: string;
  updated_at: string;
}

export interface Execution {
  id: string;
  job_id: string;
  iteration: number;
  phase: "BASELINE" | "RETRY";
  result: ExecutionResult | null;
  sandbox_id: string | null;
  tests_total: number | null;
  tests_passed: number | null;
  tests_failed: number | null;
  tests_skipped: number | null;
  duration_ms: number | null;
  created_at: string;
}

export interface AgentStep {
  id: string;
  job_id: string;
  execution_id: string | null;
  seq: number;
  type: string;
  role: string | null;
  status: "STARTED" | "SUCCEEDED" | "FAILED" | "SKIPPED";
  input_summary: string | null;
  output_summary: string | null;
  reasoning: string | null;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  duration_ms: number | null;
  error: string | null;
  created_at: string;
}

export interface Patch {
  id: string;
  job_id: string;
  execution_id: string | null;
  iteration: number;
  status: string;
  diff: string;
  files_changed: number | null;
  additions: number | null;
  deletions: number | null;
  rationale: string | null;
  critic_verdict: string | null;
  critic_score: number | null;
  created_at: string;
}

export interface Job {
  id: string;
  repository_id: string;
  status: JobStatus;
  commit_sha: string | null;
  max_retries: number;
  retry_count: number;
  model_provider: string | null;
  model_name: string | null;
  token_budget: number | null;
  cost_budget_usd: number | null;
  tokens_used: number;
  cost_usd: number;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface JobDetail extends Job {
  report_md: string | null;
  diff: string | null;
  pr_summary: string | null;
  repository: Repository | null;
  executions: Execution[];
  steps: AgentStep[];
  patches: Patch[];
}

export interface JobListResponse {
  items: Job[];
  total: number;
  limit: number;
  offset: number;
}

// SSE envelope (backend/app/schemas/events.py).
export type JobEventType =
  | "job.status"
  | "job.progress"
  | "step.started"
  | "step.finished"
  | "execution.created"
  | "execution.result"
  | "patch.proposed"
  | "patch.applied"
  | "log"
  | "metric"
  | "report"
  | "error"
  | "heartbeat";

export interface JobEvent {
  type: JobEventType;
  job_id: string;
  data: Record<string, unknown>;
  ts: string;
}

export const TERMINAL_STATUSES: JobStatus[] = [
  "SUCCEEDED",
  "FAILED",
  "EXHAUSTED",
  "CANCELLED",
];
