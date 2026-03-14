'use client';

import { useDashboardSummary } from '@/lib/hooks/use-dashboard';
import { StatusBadge } from '@/components/ui/status-badge';
import { formatCompact, formatPercent, formatDateTime } from '@/lib/utils';
import {
  Shield,
  Activity,
  TrendingDown,
  TrendingUp,
  FileCheck,
  Loader2,
  Minus,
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

function DashMetricCard({
  title,
  value,
  change,
  changeLabel,
  icon,
}: {
  title: string;
  value: string;
  change?: number;
  changeLabel?: string;
  icon: React.ReactNode;
}) {
  const isPositive = change !== undefined && change > 0;
  const isNegative = change !== undefined && change < 0;
  const isNeutral = change === undefined || change === 0;

  return (
    <div className="rounded-xl border border-neutral-200 bg-white p-5 transition-all hover:shadow-md hover:border-neutral-300">
      <div className="flex items-start justify-between">
        <div className="space-y-1">
          <p className="text-xs font-medium uppercase tracking-wider text-neutral-400">
            {title}
          </p>
          <p className="text-2xl font-semibold tracking-tight text-neutral-900">
            {value}
          </p>
        </div>
        <div className="rounded-lg bg-neutral-100 p-2.5 text-neutral-600">
          {icon}
        </div>
      </div>
      {change !== undefined && (
        <div className="mt-3 flex items-center gap-1.5">
          {isPositive && <TrendingUp className="h-3.5 w-3.5 text-emerald-600" />}
          {isNegative && <TrendingDown className="h-3.5 w-3.5 text-red-500" />}
          {isNeutral && <Minus className="h-3.5 w-3.5 text-neutral-400" />}
          <span
            className={
              isPositive
                ? 'text-xs font-medium text-emerald-600'
                : isNegative
                  ? 'text-xs font-medium text-red-500'
                  : 'text-xs font-medium text-neutral-400'
            }
          >
            {isPositive ? '+' : ''}
            {change.toFixed(1)}%
          </span>
          {changeLabel && (
            <span className="text-xs text-neutral-400">{changeLabel}</span>
          )}
        </div>
      )}
    </div>
  );
}

export default function DashboardPage() {
  const { data: summary, isLoading } = useDashboardSummary();

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-neutral-400" />
      </div>
    );
  }

  const totalReserves = summary?.totalReserves ?? 620000;
  const solvencyBuffer = summary?.solvencyBuffer ?? 1.85;
  const lossRatio = summary?.lossRatio ?? 0.42;
  const activePolicies = summary?.activePolicies ?? 24;
  const recentEvents = summary?.recentEvents ?? [];

  return (
    <div className="space-y-6">
      {/* Metric cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <DashMetricCard
          title="Total Reserves"
          value={formatCompact(totalReserves)}
          change={4.2}
          changeLabel="vs last month"
          icon={<Shield className="h-5 w-5" />}
        />
        <DashMetricCard
          title="Solvency Buffer"
          value={`${solvencyBuffer.toFixed(2)}x`}
          change={0.3}
          changeLabel="vs last month"
          icon={<Activity className="h-5 w-5" />}
        />
        <DashMetricCard
          title="Loss Ratio"
          value={formatPercent(lossRatio)}
          change={-2.1}
          changeLabel="vs last month"
          icon={<TrendingDown className="h-5 w-5" />}
        />
        <DashMetricCard
          title="Active Policies"
          value={String(activePolicies)}
          change={8.5}
          changeLabel="vs last month"
          icon={<FileCheck className="h-5 w-5" />}
        />
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-neutral-200 bg-white p-5">
          <h3 className="mb-4 text-sm font-semibold text-neutral-900">
            Reserves Over Time
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={reserveChartData}>
              <defs>
                <linearGradient id="reserveGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#000000" stopOpacity={0.1} />
                  <stop offset="95%" stopColor="#000000" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e5e5" />
              <XAxis
                dataKey="month"
                tick={{ fill: '#a3a3a3', fontSize: 12 }}
                axisLine={{ stroke: '#e5e5e5' }}
              />
              <YAxis
                tick={{ fill: '#a3a3a3', fontSize: 12 }}
                axisLine={{ stroke: '#e5e5e5' }}
                tickFormatter={(v: number) => `$${(v / 1000).toFixed(0)}K`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #e5e5e5',
                  borderRadius: 8,
                  color: '#171717',
                  boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
                }}
              />
              <Area
                type="monotone"
                dataKey="reserves"
                stroke="#171717"
                strokeWidth={2}
                fill="url(#reserveGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        <div className="rounded-xl border border-neutral-200 bg-white p-5">
          <h3 className="mb-4 text-sm font-semibold text-neutral-900">
            Claims Paid
          </h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={claimsChartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e5e5" />
              <XAxis
                dataKey="month"
                tick={{ fill: '#a3a3a3', fontSize: 12 }}
                axisLine={{ stroke: '#e5e5e5' }}
              />
              <YAxis
                tick={{ fill: '#a3a3a3', fontSize: 12 }}
                axisLine={{ stroke: '#e5e5e5' }}
                tickFormatter={(v: number) => `$${(v / 1000).toFixed(0)}K`}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #e5e5e5',
                  borderRadius: 8,
                  color: '#171717',
                  boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)',
                }}
              />
              <Bar dataKey="paid" fill="#171717" radius={[4, 4, 0, 0]} />
              <Bar dataKey="pending" fill="#d4d4d4" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bottom section */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-neutral-200 bg-white overflow-hidden">
          <div className="border-b border-neutral-200 px-5 py-3">
            <h3 className="text-sm font-semibold text-neutral-900">
              Active Policies
            </h3>
          </div>
          <div className="divide-y divide-neutral-100">
            {[
              { policy: 'POL-1234', category: 'Property', payout: 500, status: 'active' },
              { policy: 'POL-0789', category: 'Liability', payout: 750, status: 'active' },
              { policy: 'POL-0456', category: 'Health', payout: 300, status: 'active' },
              { policy: 'POL-0321', category: 'Crop & Agriculture', payout: 450, status: 'claimed' },
            ].map((p) => (
              <div
                key={p.policy}
                className="flex items-center justify-between px-5 py-3 hover:bg-neutral-50 transition-colors"
              >
                <div>
                  <p className="text-sm font-medium text-neutral-900">
                    {p.policy}
                  </p>
                  <p className="text-xs text-neutral-400">{p.category}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-mono text-neutral-900">
                    ${p.payout}
                  </span>
                  <StatusBadge status={p.status} />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-neutral-200 bg-white overflow-hidden">
          <div className="border-b border-neutral-200 px-5 py-3">
            <h3 className="text-sm font-semibold text-neutral-900">
              Recent Events
            </h3>
          </div>
          <div className="divide-y divide-neutral-100">
            {(recentEvents.length > 0
              ? recentEvents.slice(0, 6)
              : [
                  { id: '1', type: 'policy.issued', entityType: 'Policy', entityId: 'pol-001', occurredAt: new Date() },
                  { id: '2', type: 'quote.generated', entityType: 'PolicyQuote', entityId: 'qt-002', occurredAt: new Date() },
                  { id: '3', type: 'claim.approved', entityType: 'Claim', entityId: 'cl-003', occurredAt: new Date() },
                  { id: '4', type: 'payout.confirmed', entityType: 'PayoutIntent', entityId: 'po-004', occurredAt: new Date() },
                  { id: '5', type: 'deposit.confirmed', entityType: 'CapitalDeposit', entityId: 'dp-005', occurredAt: new Date() },
                ]
            ).map((event: any) => (
              <div
                key={event.id}
                className="flex items-center justify-between px-5 py-3 hover:bg-neutral-50 transition-colors"
              >
                <div>
                  <p className="text-sm font-medium text-neutral-900">
                    {event.type}
                  </p>
                  <p className="text-xs text-neutral-400">
                    {event.entityType} &middot; {event.entityId?.slice(0, 8)}
                  </p>
                </div>
                <span className="text-xs text-neutral-400">
                  {formatDateTime(event.occurredAt)}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
