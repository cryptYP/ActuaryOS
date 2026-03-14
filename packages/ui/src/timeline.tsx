import React from "react";
import { cn } from "./utils";

export interface TimelineEvent {
  id: string;
  title: string;
  description?: string;
  timestamp: string;
  status?: string;
  type?: string;
}

export interface TimelineProps {
  events: TimelineEvent[];
  className?: string;
}

const typeColors: Record<string, string> = {
  success: "bg-green-500",
  error: "bg-red-500",
  warning: "bg-yellow-500",
  info: "bg-blue-500",
  payment: "bg-green-500",
  risk: "bg-red-500",
  review: "bg-yellow-500",
  creation: "bg-blue-500",
  update: "bg-zinc-400",
};

export function Timeline({ events, className }: TimelineProps) {
  return (
    <div className={cn("relative space-y-0", className)}>
      {events.map((event, index) => {
        const dotColor =
          typeColors[event.type ?? ""] ?? typeColors[event.status ?? ""] ?? "bg-zinc-500";
        const isLast = index === events.length - 1;

        return (
          <div key={event.id} className="relative flex gap-4 pb-6">
            {/* Line + Dot */}
            <div className="flex flex-col items-center">
              <div
                className={cn(
                  "h-3 w-3 rounded-full ring-2 ring-zinc-900 shrink-0 mt-1",
                  dotColor
                )}
              />
              {!isLast && (
                <div className="w-px flex-1 bg-zinc-700" />
              )}
            </div>

            {/* Content */}
            <div className="flex flex-1 items-start justify-between min-w-0 gap-4">
              <div className="min-w-0">
                <p className="text-sm font-medium text-zinc-200">
                  {event.title}
                </p>
                {event.description && (
                  <p className="mt-1 text-sm text-zinc-500 leading-relaxed">
                    {event.description}
                  </p>
                )}
              </div>
              <time className="shrink-0 text-xs font-mono text-zinc-500 mt-0.5">
                {event.timestamp}
              </time>
            </div>
          </div>
        );
      })}
    </div>
  );
}
