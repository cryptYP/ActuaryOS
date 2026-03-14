'use client';

import { cn } from '@/lib/utils';
import { Bot } from 'lucide-react';

interface MemoPanelProps {
  content: string;
  title?: string;
  className?: string;
}

export function MemoPanel({
  content,
  title = 'AI Analysis',
  className,
}: MemoPanelProps) {
  return (
    <div
      className={cn(
        'rounded-lg border border-primary/20 bg-card',
        className,
      )}
    >
      <div className="flex items-center gap-2 border-b border-primary/20 px-4 py-3">
        <Bot className="h-4 w-4 text-primary" />
        <span className="text-sm font-medium text-primary">{title}</span>
      </div>
      <div className="p-4">
        <div
          className="prose prose-sm prose-invert max-w-none prose-headings:text-foreground prose-p:text-muted-foreground prose-strong:text-foreground prose-li:text-muted-foreground prose-code:text-primary"
          dangerouslySetInnerHTML={{
            __html: renderMarkdown(content),
          }}
        />
      </div>
    </div>
  );
}

function renderMarkdown(md: string): string {
  return md
    .replace(/^### (.*$)/gm, '<h3 class="text-sm font-semibold mt-3 mb-1">$1</h3>')
    .replace(/^## (.*$)/gm, '<h2 class="text-base font-semibold mt-4 mb-2">$1</h2>')
    .replace(/^# (.*$)/gm, '<h1 class="text-lg font-bold mt-4 mb-2">$1</h1>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/`(.*?)`/g, '<code class="rounded bg-muted px-1 py-0.5 text-xs">$1</code>')
    .replace(/^- (.*$)/gm, '<li class="ml-4 list-disc">$1</li>')
    .replace(/\n\n/g, '</p><p class="my-2">')
    .replace(/\n/g, '<br/>');
}
