'use client';

import { cn } from '@/lib/utils';

interface GaugeProps {
  value: number; // 0 to 1 scale (or larger)
  max?: number;
  size?: number;
  label?: string;
  className?: string;
}

export function Gauge({
  value,
  max = 3,
  size = 120,
  label,
  className,
}: GaugeProps) {
  const normalized = Math.min(value / max, 1);
  const angle = normalized * 240 - 120; // -120 to 120 degrees
  const radius = size / 2 - 10;
  const circumference = (2 * Math.PI * radius * 240) / 360;
  const filled = circumference * normalized;

  // Color zones
  let color: string;
  if (normalized < 0.33) {
    color = '#ef4444'; // Red
  } else if (normalized < 0.66) {
    color = '#f59e0b'; // Yellow
  } else {
    color = '#22c55e'; // Green
  }

  const center = size / 2;

  // Arc path helper
  function describeArc(
    cx: number,
    cy: number,
    r: number,
    startAngle: number,
    endAngle: number,
  ): string {
    const start = polarToCartesian(cx, cy, r, endAngle);
    const end = polarToCartesian(cx, cy, r, startAngle);
    const largeArc = endAngle - startAngle <= 180 ? '0' : '1';
    return `M ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 0 ${end.x} ${end.y}`;
  }

  function polarToCartesian(
    cx: number,
    cy: number,
    r: number,
    angleDeg: number,
  ) {
    const angleRad = ((angleDeg - 90) * Math.PI) / 180;
    return {
      x: cx + r * Math.cos(angleRad),
      y: cy + r * Math.sin(angleRad),
    };
  }

  const bgPath = describeArc(center, center, radius, -120 + 180, 120 + 180);
  const valuePath = describeArc(
    center,
    center,
    radius,
    -120 + 180,
    -120 + 180 + normalized * 240,
  );

  return (
    <div className={cn('flex flex-col items-center', className)}>
      <svg width={size} height={size * 0.75} viewBox={`0 0 ${size} ${size * 0.85}`}>
        {/* Background arc */}
        <path
          d={bgPath}
          fill="none"
          stroke="hsl(0 0% 14.9%)"
          strokeWidth={8}
          strokeLinecap="round"
        />
        {/* Value arc */}
        <path
          d={valuePath}
          fill="none"
          stroke={color}
          strokeWidth={8}
          strokeLinecap="round"
        />
        {/* Center text */}
        <text
          x={center}
          y={center + 5}
          textAnchor="middle"
          className="fill-foreground text-lg font-bold"
          fontSize={size * 0.18}
        >
          {value >= 999 ? 'MAX' : value.toFixed(2)}
        </text>
      </svg>
      {label && (
        <span className="mt-1 text-xs font-medium text-muted-foreground">
          {label}
        </span>
      )}
    </div>
  );
}
