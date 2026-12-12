"use client";

import React from "react";

interface MarkdownRendererProps {
  content: string;
  onSelectCampaign?: (campaignId: string) => void;
}

const CAMPAIGN_ID_RE = /^G\d{3}-C\d{3}$/;

/**
 * Split a Markdown table row on unescaped `|` while preserving `\|` inside cells.
 */
function splitTableRow(line: string): string[] {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  const cells: string[] = [];
  let cur = "";
  for (let i = 0; i < trimmed.length; i++) {
    if (trimmed[i] === "\\" && trimmed[i + 1] === "|") {
      cur += "|";
      i++;
    } else if (trimmed[i] === "|") {
      cells.push(cur.trim());
      cur = "";
    } else {
      cur += trimmed[i];
    }
  }
  cells.push(cur.trim());
  return cells;
}

function isTableSeparator(line: string): boolean {
  const t = line.trim();
  if (!t.includes("|") || !t.includes("-")) return false;
  return /^\|?(\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?$/.test(t);
}

/**
 * Pure-React inline Markdown parser (zero dangerouslySetInnerHTML / zero XSS risk).
 * Supports **bold**, *italic*, `code` (clickable campaign IDs), and clean escaped pipe rendering.
 */
function renderInline(
  text: string,
  onSelectCampaign?: (campaignId: string) => void
): React.ReactNode[] {
  const clean = text.replace(/\\\|/g, "|");
  const tokenRe = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  const nodes: React.ReactNode[] = [];
  let lastIdx = 0;
  let match: RegExpExecArray | null;
  let keyIdx = 0;

  while ((match = tokenRe.exec(clean)) !== null) {
    if (match.index > lastIdx) {
      nodes.push(clean.slice(lastIdx, match.index));
    }
    const tok = match[0];
    if (tok.startsWith("**") && tok.endsWith("**")) {
      const inner = tok.slice(2, -2);
      nodes.push(
        <strong key={`b-${keyIdx++}`} className="font-semibold">
          {renderInline(inner, onSelectCampaign)}
        </strong>
      );
    } else if (tok.startsWith("`") && tok.endsWith("`")) {
      const code = tok.slice(1, -1);
      if (onSelectCampaign && CAMPAIGN_ID_RE.test(code)) {
        nodes.push(
          <button
            key={`cid-${keyIdx++}`}
            type="button"
            onClick={() => onSelectCampaign(code)}
            className="px-1.5 py-0.5 mx-0.5 rounded bg-blue-600/15 text-blue-600 dark:text-blue-400 font-mono text-[0.82em] font-semibold hover:bg-blue-600/25 cursor-pointer"
          >
            {code}
          </button>
        );
      } else {
        nodes.push(
          <code
            key={`c-${keyIdx++}`}
            className="px-1.5 py-0.5 rounded font-mono text-[0.84em]"
            style={{ backgroundColor: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}
          >
            {code}
          </code>
        );
      }
    } else if (tok.startsWith("*") && tok.endsWith("*")) {
      nodes.push(
        <em key={`i-${keyIdx++}`} className="italic">
          {tok.slice(1, -1)}
        </em>
      );
    }
    lastIdx = match.index + tok.length;
  }

  if (lastIdx < clean.length) {
    nodes.push(clean.slice(lastIdx));
  }
  return nodes;
}

/**
 * Pure-React Block & GFM Table Markdown Renderer (zero dangerouslySetInnerHTML).
 * Renders headings, paragraphs, bullet/ordered lists, horizontal rules, and accessible
 * semantic responsive tables (.table-wrapper > table.mi-table).
 */
export function MarkdownRenderer({ content, onSelectCampaign }: MarkdownRendererProps) {
  const lines = (content || "").replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;
  let blockKey = 0;

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push(
        <hr key={`hr-${blockKey++}`} className="my-3" style={{ borderColor: "var(--border-subtle)" }} />
      );
      i++;
      continue;
    }

    // Headings (# .. ####)
    const hMatch = /^(#{1,4})\s+(.+)$/.exec(trimmed);
    if (hMatch) {
      const level = hMatch[1].length;
      const title = hMatch[2];
      const cls =
        level === 1
          ? "text-lg font-bold mt-3 mb-1.5"
          : level === 2
          ? "text-base font-bold mt-3 mb-1.5"
          : level === 3
          ? "text-[0.95rem] font-bold mt-3 mb-1"
          : "text-sm font-semibold mt-2.5 mb-1";
      blocks.push(
        <div key={`h-${blockKey++}`} className={cls} role="heading" aria-level={Math.min(6, level + 1)}>
          {renderInline(title, onSelectCampaign)}
        </div>
      );
      i++;
      continue;
    }

    // GFM Markdown Table
    if (trimmed.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headers = splitTableRow(trimmed);
      i += 2; // Skip header + separator
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().includes("|") && !lines[i].trim().startsWith("#")) {
        rows.push(splitTableRow(lines[i]));
        i++;
      }
      blocks.push(
        <div
          key={`tbl-${blockKey++}`}
          tabIndex={0}
          role="region"
          aria-label="Analytical data table"
          className="table-wrapper my-3"
        >
          <table className="mi-table">
            <thead>
              <tr>
                {headers.map((h, hi) => (
                  <th key={hi} scope="col">
                    {renderInline(h, onSelectCampaign)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, ri) => (
                <tr key={ri}>
                  {headers.map((h, ci) =>
                    ci === 0 ? (
                      <th key={ci} scope="row">
                        {renderInline(row[ci] || "", onSelectCampaign)}
                      </th>
                    ) : (
                      <td key={ci} data-label={h}>
                        {renderInline(row[ci] || "", onSelectCampaign)}
                      </td>
                    )
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Fenced code block (``` ... ```)
    if (trimmed.startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      if (i < lines.length && lines[i].trim().startsWith("```")) {
        i++;
      }
      blocks.push(
        <pre
          key={`pre-${blockKey++}`}
          className="my-2 p-3 rounded-lg overflow-x-auto text-xs font-mono leading-relaxed"
          style={{ backgroundColor: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}
        >
          <code>{codeLines.join("\n")}</code>
        </pre>
      );
      continue;
    }

    // Blockquote (> ...)
    if (trimmed.startsWith(">")) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
        i++;
      }
      blocks.push(
        <blockquote
          key={`bq-${blockKey++}`}
          className="my-2 pl-3 py-1 border-l-2 italic text-xs leading-relaxed"
          style={{ borderColor: "var(--accent)", color: "var(--text-muted)" }}
        >
          {renderInline(quoteLines.join(" "), onSelectCampaign)}
        </blockquote>
      );
      continue;
    }

    // Unordered or Ordered List (with proper nested sub-bullet attachment so <ol> numbering stays consecutive)
    if (/^([*\-•]|\d+\.)\s+/.test(trimmed)) {
      const isOrdered = /^\d+\.\s+/.test(trimmed);
      interface ListEntry {
        text: string;
        subItems: string[];
      }
      const entries: ListEntry[] = [];
      while (i < lines.length && /^(\s*)([*\-•]|\d+\.)\s+/.test(lines[i])) {
        const line = lines[i];
        const indent = line.length - line.trimStart().length;
        const itemText = line.trim().replace(/^([*\-•]|\d+\.)\s+/, "");
        if (indent >= 2 && entries.length > 0) {
          entries[entries.length - 1].subItems.push(itemText);
        } else {
          entries.push({ text: itemText, subItems: [] });
        }
        i++;
      }
      const renderedItems = entries.map((entry, idx) => (
        <li key={`li-${idx}`} className="leading-relaxed">
          {renderInline(entry.text, onSelectCampaign)}
          {entry.subItems.length > 0 && (
            <ul className="list-disc pl-5 mt-1 space-y-0.5">
              {entry.subItems.map((sub, si) => (
                <li key={`sub-${idx}-${si}`} className="leading-relaxed">
                  {renderInline(sub, onSelectCampaign)}
                </li>
              ))}
            </ul>
          )}
        </li>
      ));
      blocks.push(
        isOrdered ? (
          <ol key={`ol-${blockKey++}`} className="list-decimal pl-5 my-2 space-y-1.5">
            {renderedItems}
          </ol>
        ) : (
          <ul key={`ul-${blockKey++}`} className="list-disc pl-5 my-2 space-y-1">
            {renderedItems}
          </ul>
        )
      );
      continue;
    }

    // Standard Paragraph (group consecutive non-special lines)
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,4}\s+|[-*_]{3,}$|([*\-•]|\d+\.)\s+|```|>)/.test(lines[i].trim()) &&
      !(lines[i].trim().includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
    ) {
      paraLines.push(lines[i].trim());
      i++;
    }
    if (paraLines.length > 0) {
      blocks.push(
        <p key={`p-${blockKey++}`} className="my-1.5 leading-relaxed">
          {renderInline(paraLines.join(" "), onSelectCampaign)}
        </p>
      );
    }
  }

  return <div className="space-y-0.5 text-sm break-words">{blocks}</div>;
}
