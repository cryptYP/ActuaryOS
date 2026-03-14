'use client';

import { use } from 'react';
import { usePool, useUpdatePoolStatus, useRecordDeposit } from '@/lib/hooks/use-pools';
import { usePoliciesList } from '@/lib/hooks/use-policies';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { Gauge } from '@/components/ui/gauge';
import { formatCompact, formatCurrency, formatDate } from '@/lib/utils';
import {
  Layers,
  Shield,
  Loader2,
  DollarSign,
  Activity,
  Lock,
  ArrowRight,
} from 'lucide-react';
import { useState } from 'react';

export default function PoolDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data: pool, isLoading } = usePool(id);
  const { data: policiesData } = usePoliciesList({ poolId: id });
  const updateStatus = useUpdatePoolStatus();
  const recordDeposit = useRecordDeposit();

  const [depositAmount, setDepositAmount] = useState(10000);

  if (isLoading || !pool) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  const policies = policiesData?.policies ?? [];

  const handleStatusChange = async (status: string) => {
    await updateStatus.mutateAsync({ id, status });
  };

  const handleDeposit = async () => {
    await recordDeposit.mutateAsync({
      poolId: id,
      amount: depositAmount,
      currency: pool.currency ?? 'RLUSD',
    });
  };

  return (
    <div className="space-y-6">
      {/* Pool header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-primary/10 p-2">
            <Layers className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">
              {pool.name}
            </h2>
            <p className="font-mono text-xs text-muted-foreground">
              {pool.slug} &middot; {pool.coverageType}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={pool.status} />
          {pool.status === 'draft' && (
            <button
              onClick={() => handleStatusChange('active')}
              disabled={updateStatus.isPending}
              className="flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:bg-primary/90"
            >
              Activate <ArrowRight className="h-3 w-3" />
            </button>
          )}
          {pool.status === 'active' && (
            <button
              onClick={() => handleStatusChange('paused')}
              disabled={updateStatus.isPending}
              className="rounded-md border border-amber-500/30 px-3 py-1.5 text-xs font-medium text-amber-400 hover:bg-amber-500/10"
            >
              Pause
            </button>
          )}
        </div>
      </div>

      {/* Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Reserve Minimum"
          value={formatCompact(pool.reserveMinimum)}
          icon={<Shield className="h-5 w-5" />}
        />
        <MetricCard
          title="Max Exposure"
          value={formatCompact(pool.maxExposure)}
          icon={<Activity className="h-5 w-5" />}
        />
        <MetricCard
          title="Target Ratio"
          value={`${pool.reserveTargetRatio}x`}
          icon={<Lock className="h-5 w-5" />}
        />
        <MetricCard
          title="Active Policies"
          value={String(policies.filter((p: any) => p.status === 'active').length)}
          icon={<DollarSign className="h-5 w-5" />}
        />
      </div>

      {/* Deposit + Policies */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Deposit section */}
        <div className="rounded-lg border border-border bg-card p-4">
          <h3 className="mb-4 text-sm font-semibold text-foreground">
            Record Deposit
          </h3>
          <div className="space-y-3">
            <input
              type="number"
              value={depositAmount}
              onChange={(e) => setDepositAmount(Number(e.target.value))}
              min={100}
              step={1000}
              className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
            />
            <button
              onClick={handleDeposit}
              disabled={recordDeposit.isPending}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
            >
              {recordDeposit.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>
                  <DollarSign className="h-4 w-4" />
                  Deposit {formatCurrency(depositAmount)}
                </>
              )}
            </button>
          </div>
          <Gauge
            value={pool.reserveTargetRatio}
            max={5}
            label="Reserve Ratio Target"
            className="mt-6"
          />
        </div>

        {/* Policies in this pool */}
        <div className="lg:col-span-2 rounded-lg border border-border bg-card">
          <div className="border-b border-border px-5 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              Policies ({policies.length})
            </h3>
          </div>
          <div className="divide-y divide-border">
            {policies.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-muted-foreground">
                No policies issued yet
              </div>
            ) : (
              (policies as any[]).slice(0, 10).map((policy: any) => (
                <div
                  key={policy.id}
                  className="flex items-center justify-between px-5 py-3"
                >
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      {policy.eventId ?? policy.riskCategory}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {policy.region} &middot; {policy.exposureType} &middot;{' '}
                      {policy.effectiveDate}
                    </p>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm text-foreground">
                      {formatCurrency(policy.payoutAmount)}
                    </span>
                    <StatusBadge status={policy.status} />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
