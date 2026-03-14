'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { Pool, CreatePoolRequest } from '@actuaryos/types';

export function usePoolsList() {
  return useQuery({
    queryKey: ['pools'],
    queryFn: () => api.get<{ pools: Pool[]; total: number }>('/pools'),
  });
}

export function usePool(id: string) {
  return useQuery({
    queryKey: ['pools', id],
    queryFn: () => api.get<Pool>(`/pools/${id}`),
    enabled: !!id,
  });
}

export function useCreatePool() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreatePoolRequest) =>
      api.post<Pool>('/pools', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pools'] });
    },
  });
}

export function useUpdatePoolStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch<Pool>(`/pools/${id}`, { status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pools'] });
    },
  });
}

export function useRecordDeposit() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      poolId,
      amount,
      currency,
    }: {
      poolId: string;
      amount: number;
      currency: string;
    }) => api.post(`/pools/${poolId}/deposits`, { amount, currency }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pools'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}

export function useReserveBalance(poolId: string) {
  return useQuery({
    queryKey: ['reserves', poolId],
    queryFn: () => api.get(`/pools/${poolId}/reserves`),
    enabled: !!poolId,
  });
}
