import React from "react";
import { cn } from "./utils";

export interface CardProps {
  children: React.ReactNode;
  className?: string;
  title?: string;
  description?: string;
}

export function Card({ children, className, title, description }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-zinc-800 bg-zinc-900 p-6",
        className
      )}
    >
      {title && (
        <div className="mb-4">
          <h3 className="text-base font-semibold text-zinc-100">{title}</h3>
          {description && (
            <p className="mt-1 text-sm text-zinc-400">{description}</p>
          )}
        </div>
      )}
      {children}
    </div>
  );
}
