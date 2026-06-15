// Minimal, dependency-free Markdown rendering for the report.
// Supports headings, bold, inline code, fenced code blocks, and lists — enough
// for the agent's generated report without pulling in a full markdown library.

import { DiffView } from "./DiffView";

function inline(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={i} className="font-semibold text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={i} className="rounded bg-slate-800 px-1 py-0.5 text-xs text-emerald-300">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={i}>{part}</span>;
  });
}

export function Markdown({ source }: { source: string }) {
  const blocks: React.ReactNode[] = [];
  const lines = source.split("\n");
  let i = 0;
  let key = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (line.startsWith("```")) {
      const lang = line.slice(3).trim();
      const code: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        code.push(lines[i]);
        i++;
      }
      i++; // closing fence
      const body = code.join("\n");
      blocks.push(
        lang === "diff" ? (
          <DiffView key={key++} diff={body} />
        ) : (
          <pre
            key={key++}
            className="overflow-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-300"
          >
            {body}
          </pre>
        ),
      );
      continue;
    }

    if (line.startsWith("# ")) {
      blocks.push(
        <h1 key={key++} className="text-xl font-bold text-slate-100">
          {inline(line.slice(2))}
        </h1>,
      );
    } else if (line.startsWith("## ")) {
      blocks.push(
        <h2 key={key++} className="mt-3 text-base font-semibold text-slate-200">
          {inline(line.slice(3))}
        </h2>,
      );
    } else if (/^\d+\.\s/.test(line) || line.startsWith("- ")) {
      const items: string[] = [];
      while (
        i < lines.length &&
        (/^\d+\.\s/.test(lines[i]) || lines[i].startsWith("- "))
      ) {
        items.push(lines[i].replace(/^(\d+\.\s|-\s)/, ""));
        i++;
      }
      blocks.push(
        <ul key={key++} className="list-disc space-y-1 pl-5 text-sm text-slate-300">
          {items.map((it, j) => (
            <li key={j}>{inline(it)}</li>
          ))}
        </ul>,
      );
      continue;
    } else if (line.trim() === "") {
      // skip blank lines
    } else {
      blocks.push(
        <p key={key++} className="text-sm text-slate-300">
          {inline(line)}
        </p>,
      );
    }
    i++;
  }

  return <div className="space-y-2">{blocks}</div>;
}
