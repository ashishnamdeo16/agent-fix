function lineClass(line: string): string {
  if (line.startsWith("+") && !line.startsWith("+++")) return "text-emerald-400";
  if (line.startsWith("-") && !line.startsWith("---")) return "text-rose-400";
  if (line.startsWith("@@")) return "text-sky-400";
  if (line.startsWith("diff ") || line.startsWith("index "))
    return "text-slate-500";
  return "text-slate-300";
}

export function DiffView({ diff }: { diff: string }) {
  if (!diff || !diff.trim()) {
    return <p className="text-sm text-slate-500">No diff produced.</p>;
  }
  const lines = diff.split("\n");
  return (
    <pre className="max-h-96 overflow-auto rounded-lg bg-slate-950 p-3 text-xs leading-relaxed">
      {lines.map((line, i) => (
        <div key={i} className={lineClass(line)}>
          {line || " "}
        </div>
      ))}
    </pre>
  );
}
