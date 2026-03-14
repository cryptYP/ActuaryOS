'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { ReserveAccount, ReserveQuote, ReserveQuoteRequest } from '@actuaryos/types';

export function useReserveBalance(poolId: string) {
  return useQuery({
    queryKey: ['reserves', poolId],
    queryFn: () => api.get<ReserveAccount>(`/pools/${poolId}/reserves`),
    enabled: !!poolId,
  });
}

export function useReserveQuote() {
  return useMutation({
    mutationFn: (input: ReserveQuoteRequest) =>
      api.post<ReserveQuote>('/reserve/quote', input),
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
