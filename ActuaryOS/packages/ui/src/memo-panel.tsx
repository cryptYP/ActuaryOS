import React from "react";
import { cn } from "./utils";

export interface MemoPanelProps {
  title?: string;
  content: string;
  isLoading?: boolean;
  className?: string;
}

function renderMarkdown(md: string): string {
  let html = md;

  // Headers
  html = html.replace(/^### (.+)$/gm, '<h3 class="text-sm font-semibold text-zinc-200 mt-4 mb-2">$1</h3>');
  html = html.replace(/^## (.+)$/gm, '<h2 class="text-base font-semibold text-zinc-100 mt-4 mb-2">$1</h2>');
  html = html.replace(/^# (.+)$/gm, '<h1 class="text-lg font-bold text-zinc-100 mt-4 mb-2">$1</h1>');

  // Bold and italic
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold text-zinc-100">$1</strong>');
  html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');

  // Inline code
  html = html.replace(
    /`([^`]+)`/g,
    '<code class="rounded bg-zinc-800 px-1.5 py-0.5 text-xs font-mono text-green-400">$1</code>'
  );

  // Unordered lists
  html = html.replace(
    /^- (.+)$/gm,
    '<li class="flex gap-2 text-sm text-zinc-300"><span class="text-zinc-600 shrink-0">-</span><span>$1</span></li>'
  );

  // Paragraphs: wrap bare lines
  html = html
    .split("\n")
    .map((line) => {
      const trimmed = line.trim();
      if (
        !trimmed ||
        trimmed.startsWith("<h") ||
        trimmed.startsWith("<li") ||
        trimmed.startsWith("<code") ||
        trimmed.startsWith("<strong")
      ) {
        return line;
      }
      if (!trimmed.startsWith("<")) {
        return `<p class="text-sm text-zinc-300 leading-relaxed">${trimmed}</p>`;
      }
      return line;
    })
    .join("\n");

  return html;
}

export function MemoPanel({
  title = "AI Analysis",
  content,
  isLoading = false,
  className,
}: MemoPanelProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-zinc-800 bg-zinc-900 border-l-2 border-l-green-500 overflow-hidden",
        className
      )}
    >
      {/* Header */}
      <div className="flex items-center gap-2 border-b border-zinc-800 px-4 py-3">
        <div className="h-2 w-2 rounded-full bg-green-500" />
        <h3 className="text-sm font-medium text-zinc-200">{title}</h3>
      </div>

      {/* Content */}
      <div className="p-4">
        {isLoading ? (
          <div className="space-y-3">
            {[...Array(4)].map((_, i) => (
              <div
                key={i}
                className={cn(
                  "h-4 rounded bg-zinc-800 animate-pulse",
                  i === 3 ? "w-2/3" : "w-full"
                )}
              />
            ))}
          </div>
        ) : (
          <div
            className="space-y-1"
            dangerouslySetInnerHTML={{ __html: renderMarkdown(content) }}
          />
        )}
      </div>
    </div>
  );
}
