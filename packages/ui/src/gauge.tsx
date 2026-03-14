import React from "react";

export interface GaugeProps {
  value: number;
  label: string;
  size?: number;
}

export function Gauge({ value, label, size = 120 }: GaugeProps) {
  const clampedValue = Math.max(0, Math.min(3, value));
  const center = size / 2;
  const radius = size * 0.38;
  const strokeWidth = size * 0.08;
  const arcRadius = radius;

  // Arc spans from 225deg (bottom-left) to -45deg (bottom-right) = 270deg sweep
  const startAngle = 225;
  const totalSweep = 270;

  function polarToCartesian(angle: number) {
    const rad = ((angle - 90) * Math.PI) / 180;
    return {
      x: center + arcRadius * Math.cos(rad),
      y: center + arcRadius * Math.sin(rad),
    };
  }

  function describeArc(start: number, end: number) {
    const startPoint = polarToCartesian(start);
    const endPoint = polarToCartesian(end);
    const sweep = start - end;
    const largeArc = Math.abs(sweep) > 180 ? 1 : 0;
    return `M ${startPoint.x} ${startPoint.y} A ${arcRadius} ${arcRadius} 0 ${largeArc} 0 ${endPoint.x} ${endPoint.y}`;
  }

  // Zone boundaries in value-space (0-3)
  const zones = [
    { max: 1.0, color: "#ef4444" },   // red
    { max: 1.5, color: "#eab308" },   // yellow
    { max: 3.0, color: "#22c55e" },   // green
  ];

  // Convert value (0-3) to angle
  function valueToAngle(v: number) {
    return startAngle - (v / 3) * totalSweep;
  }

  // Needle angle
  const needleAngle = valueToAngle(clampedValue);
  const needleTip = polarToCartesian(needleAngle);
  const needleLength = arcRadius - strokeWidth;
  const needleInner = {
    x: center + (needleLength * 0.15) * Math.cos(((needleAngle - 90) * Math.PI) / 180 + Math.PI),
    y: center + (needleLength * 0.15) * Math.sin(((needleAngle - 90) * Math.PI) / 180 + Math.PI),
  };

  // Color for current value
  let valueColor = "#22c55e";
  if (clampedValue < 1.0) valueColor = "#ef4444";
  else if (clampedValue < 1.5) valueColor = "#eab308";

  // Build zone arcs
  const zoneArcs: { path: string; color: string }[] = [];
  let prevBoundary = 0;
  for (const zone of zones) {
    const from = prevBoundary;
    const to = zone.max;
    const fromAngle = valueToAngle(from);
    const toAngle = valueToAngle(to);
    zoneArcs.push({ path: describeArc(fromAngle, toAngle), color: zone.color });
    prevBoundary = to;
  }

  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
      {/* Background track */}
      <path
        d={describeArc(startAngle, startAngle - totalSweep)}
        fill="none"
        stroke="#27272a"
        strokeWidth={strokeWidth}
        strokeLinecap="round"
      />

      {/* Zone arcs */}
      {zoneArcs.map((arc, i) => (
        <path
          key={i}
          d={arc.path}
          fill="none"
          stroke={arc.color}
          strokeWidth={strokeWidth}
          strokeLinecap="butt"
          opacity={0.3}
        />
      ))}

      {/* Active arc up to value */}
      {clampedValue > 0 && (
        <path
          d={describeArc(startAngle, needleAngle)}
          fill="none"
          stroke={valueColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
        />
      )}

      {/* Needle */}
      <line
        x1={center}
        y1={center}
        x2={needleTip.x}
        y2={needleTip.y}
        stroke={valueColor}
        strokeWidth={2}
        strokeLinecap="round"
      />

      {/* Center dot */}
      <circle cx={center} cy={center} r={size * 0.04} fill={valueColor} />

      {/* Value text */}
      <text
        x={center}
        y={center + size * 0.2}
        textAnchor="middle"
        fill="#f4f4f5"
        fontSize={size * 0.16}
        fontFamily="ui-monospace, monospace"
        fontWeight="600"
      >
        {clampedValue.toFixed(2)}
      </text>

      {/* Label */}
      <text
        x={center}
        y={center + size * 0.32}
        textAnchor="middle"
        fill="#71717a"
        fontSize={size * 0.09}
        fontFamily="system-ui, sans-serif"
      >
        {label}
      </text>
    </svg>
  );
}
