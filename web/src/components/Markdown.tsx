import type { ReactNode } from "react";

// A small Markdown renderer for lesson text: headings, paragraphs, lists, code blocks,
// **bold**, *italic* and `code`. It builds React elements, never raw HTML.

function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|_[^_\s][^_]*_|`[^`]+`)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let i = 0;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const tok = m[0];
    const k = `${key}-${i++}`;
    if (tok.startsWith("**")) out.push(<strong key={k}>{tok.slice(2, -2)}</strong>);
    else if (tok.startsWith("`"))
      out.push(
        <code key={k} className="rounded bg-line/60 px-1 text-[0.9em]">
          {tok.slice(1, -1)}
        </code>,
      );
    else out.push(<em key={k}>{tok.slice(1, -1)}</em>);
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

type Block =
  | { kind: "h"; level: number; text: string }
  | { kind: "p"; text: string }
  | { kind: "ul" | "ol"; items: string[] }
  | { kind: "code"; text: string };

export function parseBlocks(src: string): Block[] {
  const lines = src.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let para: string[] = [];
  const flush = () => {
    if (para.length) blocks.push({ kind: "p", text: para.join(" ") });
    para = [];
  };
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]!;
    const trimmed = line.trim();
    if (trimmed.startsWith("```")) {
      flush();
      const code: string[] = [];
      while (++i < lines.length && !lines[i]!.trim().startsWith("```")) code.push(lines[i]!);
      blocks.push({ kind: "code", text: code.join("\n") });
      continue;
    }
    const h = /^(#{1,6})\s+(.*)$/.exec(trimmed);
    if (h) {
      flush();
      blocks.push({ kind: "h", level: h[1]!.length, text: h[2]! });
      continue;
    }
    const ul = /^[-*+]\s+(.*)$/.exec(trimmed);
    const ol = /^\d+[.)]\s+(.*)$/.exec(trimmed);
    if (ul || ol) {
      flush();
      const kind = ul ? "ul" : "ol";
      const prev = blocks.at(-1);
      const text = (ul ?? ol)![1]!;
      if (prev && prev.kind === kind) prev.items.push(text);
      else blocks.push({ kind, items: [text] });
      continue;
    }
    if (!trimmed) {
      flush();
      continue;
    }
    const prev = blocks.at(-1);
    if (!para.length && prev && (prev.kind === "ul" || prev.kind === "ol") && /^\s/.test(line)) {
      prev.items[prev.items.length - 1] += ` ${trimmed}`; // a wrapped list item
      continue;
    }
    para.push(trimmed);
  }
  flush();
  return blocks;
}

export function Markdown({ source }: { source: string }) {
  return (
    <div className="space-y-3 leading-relaxed">
      {parseBlocks(source).map((b, i) => {
        const k = `b${i}`;
        switch (b.kind) {
          case "h":
            return b.level <= 2 ? (
              <h2 key={k} className="pt-1 text-lg font-semibold">
                {inline(b.text, k)}
              </h2>
            ) : (
              <h3 key={k} className="pt-1 font-semibold">
                {inline(b.text, k)}
              </h3>
            );
          case "p":
            return <p key={k}>{inline(b.text, k)}</p>;
          case "code":
            return (
              <pre key={k} className="overflow-x-auto rounded-xl bg-line/50 p-3 text-sm">
                <code>{b.text}</code>
              </pre>
            );
          default: {
            const Tag = b.kind;
            return (
              <Tag
                key={k}
                className={`space-y-1 pl-5 ${b.kind === "ul" ? "list-disc" : "list-decimal"}`}
              >
                {b.items.map((it, j) => (
                  <li key={j}>{inline(it, `${k}-${j}`)}</li>
                ))}
              </Tag>
            );
          }
        }
      })}
    </div>
  );
}
