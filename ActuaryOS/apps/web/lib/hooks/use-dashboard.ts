'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { DashboardSummary } from '@actuaryos/types';

export function useDashboardSummary(poolId?: string) {
  const qs = poolId ? `?poolId=${poolId}` : '';
  return useQuery({
    queryKey: ['dashboard', poolId],
    queryFn: () => api.get<DashboardSummary>(`/dashboard/summary${qs}`),
    refetchInterval: 30_000,
  });
}
