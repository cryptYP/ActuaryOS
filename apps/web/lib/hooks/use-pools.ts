'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

export function usePoolsList() {
  return useQuery({
    queryKey: ['pools'],
    queryFn: () => api.get<{ pools: any[]; total: number }>('/pools'),
  });
}

export function usePool(id: string) {
  return useQuery({
    queryKey: ['pools', id],
    queryFn: () => api.get<any>(`/pools/${id}`),
    enabled: !!id,
  });
}

export function useCreatePool() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: Record<string, unknown>) =>
      api.post<any>('/pools', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pools'] });
    },
  });
}

export function useUpdatePoolStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api.patch<any>(`/pools/${id}`, { status }),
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
    queryFn: () => api.get<any>(`/pools/${poolId}/reserves`),
    enabled: !!poolId,
  });
}
