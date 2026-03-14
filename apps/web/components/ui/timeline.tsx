'use client';

import { cn } from '@/lib/utils';

interface TimelineEvent {
  id: string;
  label: string;
  timestamp: string;
  type?: string;
  detail?: string;
}

interface TimelineProps {
  events: TimelineEvent[];
  className?: string;
}

export function Timeline({ events, className }: TimelineProps) {
  return (
    <div className={cn('space-y-0', className)}>
      {events.map((event, i) => (
        <div key={event.id} className="relative flex gap-3 pb-4">
          {/* Vertical line */}
          {i < events.length - 1 && (
            <div className="absolute left-[7px] top-4 h-full w-px bg-border" />
          )}
          {/* Dot */}
          <div className="relative z-10 mt-1.5 h-[15px] w-[15px] flex-shrink-0 rounded-full border-2 border-primary/40 bg-card" />
          {/* Content */}
          <div className="min-w-0 flex-1 pt-0.5">
            <p className="text-sm font-medium text-foreground">{event.label}</p>
            {event.detail && (
              <p className="mt-0.5 text-xs text-muted-foreground">
                {event.detail}
              </p>
            )}
            <p className="mt-0.5 text-xs text-muted-foreground/60">
              {event.timestamp}
            </p>
          </div>
        </div>
      ))}
    </div>
  );
}
