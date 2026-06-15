"use client";

import { useEffect, useRef } from "react";

import type { LogLine } from "@/hooks/useJobStream";

const KIND_COLOR: Record<string, string> = {
  log: "text-slate-300",
  progress: "text-sky-300",
  error: "text-rose-400",
};

export function LogViewer({ logs }: { logs: LogLine[] }) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  return (
    <div className="h-72 overflow-auto rounded-lg bg-slate-950 p-3 font-mono text-xs">
      {logs.length === 0 ? (
        <p className="text-slate-600">No activity yet…</p>
      ) : (
        logs.map((line, i) => (
          <div key={i} className={`whitespace-pre-wrap ${KIND_COLOR[line.kind]}`}>
            <span className="mr-2 text-slate-600">
              {new Date(line.ts).toLocaleTimeString()}
            </span>
            {line.text}
          </div>
        ))
      )}
      <div ref={endRef} />
    </div>
  );
}
