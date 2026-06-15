# AutoFix Agent — Frontend

Next.js (App Router) + TypeScript + Tailwind CSS dashboard for the AutoFix Agent.

## Features

- **Repository URL input** with optional retry override (`JobForm`).
- **Job list** with live status, retries, tokens, and cost.
- **Job detail** that subscribes to the backend SSE stream and shows:
  - current agent **status** (live badge + connection indicator)
  - **agent reasoning** — step-by-step timeline (intake → … → report)
  - **live activity** log feed
  - **test runs** table (baseline + retries, pass/fail counts, durations)
  - **generated patches** with colorized diffs and critic verdicts
  - **success metrics** (pass rate, retries, tokens, cost, model)
  - final **diff**, **PR summary**, and the **reasoning report**

## Run locally

```bash
cd frontend
cp .env.local.example .env.local      # NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
npm install
npm run dev                           # http://localhost:3000
```

The backend must be running (`uvicorn app.main:app` in `../backend`). CORS is
open in local mode.

## Stack

- Next.js 15 (App Router, React 19)
- TypeScript (strict)
- Tailwind CSS v4 (`@tailwindcss/postcss`, zero-config content detection)
- Native `EventSource` for SSE; no extra data libraries

## Structure

```
src/
  app/
    layout.tsx          # shell + header
    page.tsx            # dashboard (form + job list)
    jobs/[id]/page.tsx  # live job detail
    globals.css
  components/            # Card, JobForm, JobList, StatusBadge, StepTimeline,
                         # LogViewer, DiffView, PatchList, Metrics, Markdown, ...
  hooks/useJobStream.ts  # SSE subscription + detail refetch
  lib/{api.ts,types.ts}  # API client + DTO types
```
