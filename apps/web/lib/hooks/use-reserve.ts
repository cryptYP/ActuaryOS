'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

export function useReserveBalance(poolId: string) {
  return useQuery({
    queryKey: ['reserves', poolId],
    queryFn: () => api.get<any>(`/pools/${poolId}/reserves`),
    enabled: !!poolId,
  });
}

interface ReserveQuoteInput {
  poolId: string;
  action: string;
  notional: number;
}

export function useReserveQuote() {
  return useMutation({
    mutationFn: (input: ReserveQuoteInput) =>
      api.post<Record<string, unknown>>('/reserve/quote', input),
  });
}

export function useReserveRebalance() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { rebalanceIntentId: string; confirm: boolean }) =>
      api.post('/reserve/rebalance', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reserves'] });
      queryClient.invalidateQueries({ queryKey: ['executions'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}

export function useExecutionsList() {
  return useQuery({
    queryKey: ['executions'],
    queryFn: () => api.get<{ executions: unknown[]; total: number }>('/reserve/executions'),
  });
}
