import React from "react";
import { cn } from "./utils";

export type BadgeVariant = "success" | "warning" | "danger" | "info" | "neutral";

export interface StatusBadgeProps {
  status: string;
  variant?: BadgeVariant;
  className?: string;
}

const autoVariantMap: Record<string, BadgeVariant> = {
  active: "success",
  approved: "success",
  confirmed: "success",
  completed: "success",
  pending: "warning",
  review: "warning",
  quoted: "warning",
  failed: "danger",
  declined: "danger",
  cancelled: "danger",
  created: "info",
  draft: "info",
};

const variantStyles: Record<BadgeVariant, string> = {
  success: "bg-green-500/10 text-green-400 border-green-500/20",
  warning: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  danger: "bg-red-500/10 text-red-400 border-red-500/20",
  info: "bg-blue-500/10 text-blue-400 border-blue-500/20",
  neutral: "bg-zinc-500/10 text-zinc-400 border-zinc-500/20",
};

export function StatusBadge({ status, variant, className }: StatusBadgeProps) {
  const resolvedVariant =
    variant ?? autoVariantMap[status.toLowerCase()] ?? "neutral";

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize",
        variantStyles[resolvedVariant],
        className
      )}
    >
      {status}
    </span>
  );
}
