import React from "react";
import { cn } from "./utils";

export interface TerminalPanelProps {
  title: string;
  children: React.ReactNode;
  showCursor?: boolean;
  className?: string;
}

export function TerminalPanel({
  title,
  children,
  showCursor = false,
  className,
}: TerminalPanelProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-green-500/10 bg-black overflow-hidden font-mono",
        className
      )}
    >
      {/* Header bar */}
      <div className="flex items-center justify-between border-b border-green-500/10 px-4 py-2">
        <div className="flex items-center gap-2">
          <div className="h-2.5 w-2.5 rounded-full bg-red-500/60" />
          <div className="h-2.5 w-2.5 rounded-full bg-yellow-500/60" />
          <div className="h-2.5 w-2.5 rounded-full bg-green-500/60" />
          <span className="ml-2 text-xs text-zinc-500">{title}</span>
        </div>
        <span className="text-[10px] font-semibold uppercase tracking-widest text-green-500/40">
          TERMINAL
        </span>
      </div>

      {/* Body */}
      <div className="p-4 text-sm text-green-400 leading-relaxed">
        {children}
        {showCursor && (
          <span className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-green-500" />
        )}
      </div>
    </div>
  );
}
