'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

export function useDashboardSummary(poolId?: string) {
  const qs = poolId ? `?poolId=${poolId}` : '';
  return useQuery({
    queryKey: ['dashboard', poolId],
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    queryFn: () => api.get<any>(`/dashboard/summary${qs}`),
    refetchInterval: 30_000,
  });
}
