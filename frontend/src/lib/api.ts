import type { JobDetail, JobListResponse } from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      message = body?.error?.message ?? message;
    } catch {
      /* ignore non-JSON error bodies */
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export function createJob(repoUrl: string, maxRetries?: number) {
  return request<{ id: string; status: string }>("/jobs", {
    method: "POST",
    body: JSON.stringify({ repo_url: repoUrl, max_retries: maxRetries ?? null }),
  });
}

export function listJobs(limit = 50, offset = 0) {
  return request<JobListResponse>(`/jobs?limit=${limit}&offset=${offset}`);
}

export function getJob(id: string) {
  return request<JobDetail>(`/jobs/${id}`);
}

export function jobEventsUrl(id: string) {
  return `${API_BASE}/jobs/${id}/events`;
}

export function getHealth() {
  return request<{
    status: string;
    env: string;
    db: boolean;
    queue_depth: number;
    default_model: string;
  }>("/health");
}
