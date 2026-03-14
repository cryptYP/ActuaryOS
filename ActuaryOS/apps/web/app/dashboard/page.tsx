'use client';

import { useDashboardSummary } from '@/lib/hooks/use-dashboard';
import { usePoliciesList } from '@/lib/hooks/use-policies';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { Gauge } from '@/components/ui/gauge';
import { formatCompact, formatPercent, formatDateTime } from '@/lib/utils';
import {
  Shield,
  Activity,
  TrendingDown,
  FileCheck,
  Loader2,
  DollarSign,
  Landmark,
  ArrowRight,
} from 'lucide-react';

export default function DashboardPage() {
  const { data: summary, isLoading } = useDashboardSummary();
  const { data: policiesData } = usePoliciesList();

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  const totalReserves = summary?.totalReserves ?? 0;
  const totalLiabilities = summary?.totalLiabilities ?? 0;
  const solvencyBuffer = summary?.solvencyBuffer ?? 0;
  const lossRatio = summary?.lossRatio ?? 0;
  const activePolicies = summary?.activePolicies ?? 0;
  const totalClaimsPaid = summary?.totalClaimsPaid ?? 0;
  const totalPremiumEarned = summary?.totalPremiumEarned ?? 0;
  const recentEvents = summary?.recentEvents ?? [];
  const netPosition = totalReserves - totalLiabilities;

  return (
    <div className="space-y-6">
      {/* Metric cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Total Reserves"
          value={formatCompact(totalReserves)}
          icon={<Shield className="h-5 w-5" />}
        />
        <MetricCard
          title="Solvency Buffer"
          value={`${solvencyBuffer.toFixed(2)}x`}
          icon={<Activity className="h-5 w-5" />}
        />
        <MetricCard
          title="Loss Ratio"
          value={formatPercent(lossRatio)}
          icon={<TrendingDown className="h-5 w-5" />}
        />
        <MetricCard
          title="Active Policies"
          value={String(activePolicies)}
          icon={<FileCheck className="h-5 w-5" />}
        />
      </div>

      {/* Reserve health bar */}
      <div className="rounded-lg border border-border bg-card p-5">
        <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-foreground">
          <Landmark className="h-4 w-4 text-primary" />
          Reserve Health
        </h3>
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <span className="w-24 text-xs text-muted-foreground">Reserves</span>
            <div className="flex-1">
              <div className="h-6 rounded-md bg-muted overflow-hidden">
                <div
                  className="h-full rounded-md bg-emerald-500/80 transition-all"
                  style={{ width: `${Math.min(100, totalLiabilities > 0 ? (totalReserves / (totalReserves + totalLiabilities)) * 100 : 100)}%` }}
                />
              </div>
            </div>
            <span className="w-20 text-right font-mono text-sm font-semibold text-foreground">
              {formatCompact(totalReserves)}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <span className="w-24 text-xs text-muted-foreground">Liabilities</span>
            <div className="flex-1">
              <div className="h-6 rounded-md bg-muted overflow-hidden">
                <div
                  className="h-full rounded-md bg-amber-500/80 transition-all"
                  style={{ width: `${Math.min(100, totalReserves > 0 ? (totalLiabilities / (totalReserves + totalLiabilities)) * 100 : 0)}%` }}
                />
              </div>
            </div>
            <span className="w-20 text-right font-mono text-sm font-semibold text-foreground">
              {formatCompact(totalLiabilities)}
            </span>
          </div>
          <div className="flex items-center justify-between border-t border-border/50 pt-3">
            <span className="text-sm font-medium text-foreground">Net Position</span>
            <span className={`font-mono text-sm font-bold ${netPosition >= 0 ? 'text-emerald-500' : 'text-red-500'}`}>
              {netPosition >= 0 ? '+' : ''}{formatCompact(netPosition)}
            </span>
          </div>
        </div>
      </div>

      {/* Middle row: Gauge + Claims & Premiums */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Solvency gauge */}
        <div className="rounded-lg border border-border bg-card p-5 flex flex-col items-center justify-center">
          <Gauge
            value={solvencyBuffer}
            max={5}
            label="Solvency Buffer"
            size={140}
          />
          <div className="mt-3 text-center">
            <p className={`text-sm font-semibold ${
              solvencyBuffer >= 2 ? 'text-emerald-500' : solvencyBuffer >= 1.2 ? 'text-amber-500' : 'text-red-500'
            }`}>
              {solvencyBuffer >= 2 ? 'Healthy' : solvencyBuffer >= 1.2 ? 'Watch' : 'Critical'}
            </p>
            <p className="mt-0.5 text-xs text-muted-foreground">
              {solvencyBuffer.toFixed(2)}x coverage ratio
            </p>
          </div>
        </div>

        {/* Claims & Premiums */}
        <div className="rounded-lg border border-border bg-card p-5 lg:col-span-2">
          <h3 className="mb-4 text-sm font-semibold text-foreground">
            Claims & Premiums
          </h3>
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-md bg-muted/50 p-4">
              <div className="flex items-center gap-2 mb-2">
                <DollarSign className="h-4 w-4 text-muted-foreground" />
                <span className="text-xs text-muted-foreground">Total Claims Paid</span>
              </div>
              <p className="text-xl font-bold font-mono text-foreground">
                {formatCompact(totalClaimsPaid)}
              </p>
            </div>
            <div className="rounded-md bg-muted/50 p-4">
              <div className="flex items-center gap-2 mb-2">
                <Landmark className="h-4 w-4 text-muted-foreground" />
                <span className="text-xs text-muted-foreground">Premium Earned</span>
              </div>
              <p className="text-xl font-bold font-mono text-foreground">
                {formatCompact(totalPremiumEarned)}
              </p>
            </div>
          </div>
          <div className="mt-4 border-t border-border/50 pt-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs text-muted-foreground">Loss Ratio</span>
              <span className={`font-mono text-sm font-bold ${
                lossRatio <= 0.6 ? 'text-emerald-500' : lossRatio <= 0.85 ? 'text-amber-500' : 'text-red-500'
              }`}>
                {formatPercent(lossRatio)}
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-muted overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  lossRatio <= 0.6 ? 'bg-emerald-500' : lossRatio <= 0.85 ? 'bg-amber-500' : 'bg-red-500'
                }`}
                style={{ width: `${Math.min(100, lossRatio * 100)}%` }}
              />
            </div>
          </div>
        </div>
      </div>

      {/* Bottom section */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-border bg-card overflow-hidden">
          <div className="border-b border-border px-5 py-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-foreground">
              Active Policies
            </h3>
            <span className="text-xs text-muted-foreground">
              {(policiesData?.policies ?? []).length} total
            </span>
          </div>
          <div className="divide-y divide-border/50">
            {(policiesData?.policies ?? []).length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-muted-foreground">
                No active policies
              </div>
            ) : (
              (policiesData?.policies ?? []).slice(0, 5).map((p: any) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between px-5 py-3 hover:bg-muted/30 transition-colors"
                >
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      {p.flightNumber ?? p.id.slice(0, 8)}
                    </p>
                    <p className="text-xs text-muted-foreground">{p.airline}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-mono text-foreground">
                      ${Number(p.payoutAmount).toLocaleString()}
                    </span>
                    <StatusBadge status={p.status} />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card overflow-hidden">
          <div className="border-b border-border px-5 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              Recent Events
            </h3>
          </div>
          <div className="divide-y divide-border/50">
            {recentEvents.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-muted-foreground">
                No events yet
              </div>
            ) : (
              recentEvents.slice(0, 6).map((event: any) => (
                <div
                  key={event.id}
                  className="flex items-center justify-between px-5 py-3 hover:bg-muted/30 transition-colors"
                >
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      {event.type}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {event.entityType} &middot; {event.entityId?.slice(0, 8)}
                    </p>
                  </div>
                  <span className="text-xs text-muted-foreground">
                    {formatDateTime(event.occurredAt)}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
