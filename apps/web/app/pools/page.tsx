'use client';

import Link from 'next/link';
import { usePoolsList } from '@/lib/hooks/use-pools';
import { StatusBadge } from '@/components/ui/status-badge';
import { formatCompact, formatDate } from '@/lib/utils';
import { Plus, Layers, Loader2 } from 'lucide-react';

const MOCK_POOLS = [
  {
    id: '00000000-0000-0000-0000-000000000001',
    name: 'Parametric Coverage Pool',
    slug: 'parametric-coverage',
    coverageType: 'flight_delay',
    currency: 'RLUSD',
    reserveTargetRatio: 2.0,
    reserveMinimum: 100000,
    maxExposure: 1000000,
    status: 'active',
    createdAt: new Date('2026-01-15'),
  },
  {
    id: '00000000-0000-0000-0000-000000000002',
    name: 'Weather Coverage Pool',
    slug: 'weather',
    coverageType: 'weather',
    currency: 'RLUSD',
    reserveTargetRatio: 2.5,
    reserveMinimum: 200000,
    maxExposure: 2000000,
    status: 'draft',
    createdAt: new Date('2026-02-01'),
  },
];

export default function PoolsPage() {
  const { data, isLoading } = usePoolsList();
  const pools = data?.pools?.length ? data.pools : MOCK_POOLS;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Layers className="h-5 w-5 text-primary" />
          <h2 className="text-lg font-semibold text-foreground">
            Insurance Pools
          </h2>
          <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-medium text-muted-foreground">
            {pools.length}
          </span>
        </div>
        <Link
          href="/pools/create"
          className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
        >
          <Plus className="h-4 w-4" />
          Create Pool
        </Link>
      </div>

      {isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      ) : (
        <div className="rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/50">
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Name
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Coverage Type
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Currency
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Reserve Min
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Max Exposure
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Target Ratio
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Created
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(pools as any[]).map((pool: any) => (
                <tr
                  key={pool.id}
                  className="cursor-pointer transition-colors hover:bg-muted/30"
                >
                  <td className="px-4 py-3">
                    <Link
                      href={`/pools/${pool.id}`}
                      className="font-medium text-foreground hover:text-primary"
                    >
                      {pool.name}
                    </Link>
                    <p className="font-mono text-xs text-muted-foreground">
                      {pool.slug}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={pool.coverageType} />
                  </td>
                  <td className="px-4 py-3 font-mono text-xs">
                    {pool.currency}
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {formatCompact(pool.reserveMinimum)}
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {formatCompact(pool.maxExposure)}
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {pool.reserveTargetRatio}x
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={pool.status} />
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {formatDate(pool.createdAt)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
