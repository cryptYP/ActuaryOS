'use client';

import { useDashboardSummary } from '@/lib/hooks/use-dashboard';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { formatCompact, formatPercent, formatDateTime } from '@/lib/utils';
import {
  Shield,
  Activity,
  TrendingDown,
  FileCheck,
  Loader2,
} from 'lucide-react';
import {
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';

// Placeholder visualization data - these require a dedicated history endpoint that doesn't exist yet.
// Replace with real time-series data when a /api/dashboard/history or similar endpoint is available.
const reserveChartData = [
  { month: 'Sep', reserves: 420000 },
  { month: 'Oct', reserves: 480000 },
  { month: 'Nov', reserves: 510000 },
  { month: 'Dec', reserves: 475000 },
  { month: 'Jan', reserves: 530000 },
  { month: 'Feb', reserves: 580000 },
  { month: 'Mar', reserves: 620000 },
];

const claimsChartData = [
  { month: 'Sep', paid: 12000, pending: 3000 },
  { month: 'Oct', paid: 18000, pending: 5000 },
  { month: 'Nov', paid: 8000, pending: 2000 },
  { month: 'Dec', paid: 25000, pending: 8000 },
  { month: 'Jan', paid: 15000, pending: 4000 },
  { month: 'Feb', paid: 22000, pending: 6000 },
  { month: 'Mar', paid: 10000, pending: 3000 },
];

export default function DashboardPage() {
  const { data: summary, isLoading } = useDashboardSummary();

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  const totalReserves = summary?.reserves?.availableAmount ?? 0;
  const solvencyBuffer = summary?.solvency?.buffer ?? 0;
  const lossRatio = summary?.claims?.lossRatio ?? 0;
  const activePolicies = summary?.policies?.activeCount ?? 0;
  const recentEvents = summary?.recentEvents ?? [];

  return (
    <div className="space-y-6">
      {/* Metric cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Total Reserves"
          value={formatCompact(totalReserves)}
          change={4.2}
          changeLabel="vs last month"
          icon={<Shield className="h-5 w-5" />}
        />
        <MetricCard
          title="Solvency Buffer"
          value={`${solvencyBuffer.toFixed(2)}x`}
          change={0.3}
          changeLabel="vs last month"
          icon={<Activity className="h-5 w-5" />}
        />
        <MetricCard
          title="Loss Ratio"
          value={formatPercent(lossRatio)}
          change={-2.1}
          changeLabel="vs last month"
          icon={<TrendingDown className="h-5 w-5" />}
        />
        <MetricCard
          title="Active Policies"
          value={String(activePolicies)}
          change={8.5}
          changeLabel="vs last month"
          icon={<FileCheck className="h-5 w-5" />}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Reserve history */}
        <div className="rounded-lg border border-border bg-card p-5">
          <h3 className="mb-4 text-sm font-semibold text-foreground">
            Reserves Over Time
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={reserveChartData}>
              <defs>
                <linearGradient id="reserveGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14.9%)" />
              <XAxis
                dataKey="month"
                tick={{ fill: 'hsl(0 0% 63.9%)', fontSize: 12 }}
                axisLine={{ stroke: 'hsl(0 0% 14.9%)' }}
              />
              <YAxis
                tick={{ fill: 'hsl(0 0% 63.9%)', fontSize: 12 }}
                axisLine={{ stroke: 'hsl(0 0% 14.9%)' }}
                tickFormatter={(v: number) => `$${(v / 1000).toFixed(0)}K`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'hsl(0 0% 6%)',
                  border: '1px solid hsl(0 0% 14.9%)',
                  borderRadius: 8,
                  color: 'hsl(0 0% 98%)',
                }}
              />
              <Area
                type="monotone"
                dataKey="reserves"
                stroke="#22c55e"
                strokeWidth={2}
                fill="url(#reserveGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Claims paid */}
        <div className="rounded-lg border border-border bg-card p-5">
          <h3 className="mb-4 text-sm font-semibold text-foreground">
            Claims Paid
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={claimsChartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(0 0% 14.9%)" />
              <XAxis
                dataKey="month"
                tick={{ fill: 'hsl(0 0% 63.9%)', fontSize: 12 }}
                axisLine={{ stroke: 'hsl(0 0% 14.9%)' }}
              />
              <YAxis
                tick={{ fill: 'hsl(0 0% 63.9%)', fontSize: 12 }}
                axisLine={{ stroke: 'hsl(0 0% 14.9%)' }}
                tickFormatter={(v: number) => `$${(v / 1000).toFixed(0)}K`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'hsl(0 0% 6%)',
                  border: '1px solid hsl(0 0% 14.9%)',
                  borderRadius: 8,
                  color: 'hsl(0 0% 98%)',
                }}
              />
              <Bar dataKey="paid" fill="#22c55e" radius={[4, 4, 0, 0]} />
              <Bar dataKey="pending" fill="#f59e0b" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bottom section: policies table + recent events */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Active Policies Summary */}
        <div className="rounded-lg border border-border bg-card">
          <div className="border-b border-border px-5 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              Active Policies
            </h3>
          </div>
          <div className="flex h-32 items-center justify-center px-5">
            <p className="text-sm text-muted-foreground">
              {activePolicies > 0
                ? `${activePolicies} active policies. Visit the Pools page for details.`
                : 'Connect to a pool to see active policies.'}
            </p>
          </div>
        </div>

        {/* Recent Events */}
        <div className="rounded-lg border border-border bg-card">
          <div className="border-b border-border px-5 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              Recent Events
            </h3>
          </div>
          <div className="divide-y divide-border">
            {recentEvents.length === 0 ? (
              <div className="flex h-32 items-center justify-center px-5">
                <p className="text-sm text-muted-foreground">
                  No recent events.
                </p>
              </div>
            ) : (
              recentEvents.slice(0, 6).map((event: any) => (
                <div
                  key={event.id}
                  className="flex items-center justify-between px-5 py-3"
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
