'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

export function useClaimsList(filters?: { policyId?: string; status?: string }) {
  const params = new URLSearchParams();
  if (filters?.policyId) params.set('policyId', filters.policyId);
  if (filters?.status) params.set('status', filters.status);
  const qs = params.toString();

  return useQuery({
    queryKey: ['claims', filters],
    queryFn: () =>
      api.get<{ claims: any[]; total: number }>(
        `/claims${qs ? `?${qs}` : ''}`,
      ),
  });
}

export function useClaim(id: string) {
  return useQuery({
    queryKey: ['claims', id],
    queryFn: () => api.get<any>(`/claims/${id}`),
    enabled: !!id,
  });
}

export function useEvaluateClaim() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { triggerId: string; policyId: string }) =>
      api.post<any>('/claims/evaluate', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['claims'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}
