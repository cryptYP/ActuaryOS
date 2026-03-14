import React from "react";
import { cn } from "./utils";

export interface MetricCardProps {
  title: string;
  value: string | number;
  change?: number;
  subtitle?: string;
  icon?: React.ReactElement;
  className?: string;
}

export function MetricCard({
  title,
  value,
  change,
  subtitle,
  icon,
  className,
}: MetricCardProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-zinc-800 bg-zinc-900 p-6",
        className
      )}
    >
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <p className="text-sm font-medium text-zinc-400">{title}</p>
          <p className="text-2xl font-semibold font-mono text-zinc-100">
            {value}
          </p>
        </div>
        {icon && (
          <div className="flex h-10 w-10 items-center justify-center rounded-md bg-zinc-800 text-zinc-400">
            {icon}
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center gap-2">
        {change !== undefined && (
          <span
            className={cn(
              "inline-flex items-center gap-1 text-sm font-medium font-mono",
              change >= 0 ? "text-green-500" : "text-red-500"
            )}
          >
            {change >= 0 ? (
              <svg
                width="12"
                height="12"
                viewBox="0 0 12 12"
                fill="none"
                className="inline"
              >
                <path
                  d="M6 2L10 7H2L6 2Z"
                  fill="currentColor"
                />
              </svg>
            ) : (
              <svg
                width="12"
                height="12"
                viewBox="0 0 12 12"
                fill="none"
                className="inline"
              >
                <path
                  d="M6 10L2 5H10L6 10Z"
                  fill="currentColor"
                />
              </svg>
            )}
            {change >= 0 ? "+" : ""}
            {change.toFixed(2)}%
          </span>
        )}
        {subtitle && (
          <span className="text-sm text-zinc-500">{subtitle}</span>
        )}
      </div>
    </div>
  );
}
