'use client';

import { cn } from '@/lib/utils';

const STATUS_COLORS: Record<string, string> = {
  // Green
  active: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  approved: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  confirmed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  settled: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  completed: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  paid: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  triggered: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  approve: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  high: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',
  live: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/20',

  // Yellow
  pending: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  review: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  quoted: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  draft: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  executing: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  submitted: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  running: 'bg-amber-500/15 text-amber-400 border-amber-500/20',
  medium: 'bg-amber-500/15 text-amber-400 border-amber-500/20',

  // Red
  failed: 'bg-red-500/15 text-red-400 border-red-500/20',
  declined: 'bg-red-500/15 text-red-400 border-red-500/20',
  cancelled: 'bg-red-500/15 text-red-400 border-red-500/20',
  closed: 'bg-red-500/15 text-red-400 border-red-500/20',
  decline: 'bg-red-500/15 text-red-400 border-red-500/20',

  // Blue
  created: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  accepted: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  paused: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  not_triggered: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  low: 'bg-blue-500/15 text-blue-400 border-blue-500/20',
  mock: 'bg-blue-500/15 text-blue-400 border-blue-500/20',

  // Purple
  claimed: 'bg-purple-500/15 text-purple-400 border-purple-500/20',
  expired: 'bg-zinc-500/15 text-zinc-400 border-zinc-500/20',
};

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const colors =
    STATUS_COLORS[status.toLowerCase()] ??
    'bg-zinc-500/15 text-zinc-400 border-zinc-500/20';

  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium',
        colors,
        className,
      )}
    >
      {status.replace(/_/g, ' ')}
    </span>
  );
}
