'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { Policy, CreatePolicyRequest } from '@actuaryos/types';

export function usePoliciesList(filters?: { poolId?: string; status?: string }) {
  const params = new URLSearchParams();
  if (filters?.poolId) params.set('poolId', filters.poolId);
  if (filters?.status) params.set('status', filters.status);
  const qs = params.toString();

  return useQuery({
    queryKey: ['policies', filters],
    queryFn: () =>
      api.get<{ policies: Policy[]; total: number }>(
        `/policies${qs ? `?${qs}` : ''}`,
      ),
  });
}

export function usePolicy(id: string) {
  return useQuery({
    queryKey: ['policies', id],
    queryFn: () => api.get<Policy>(`/policies/${id}`),
    enabled: !!id,
  });
}

export function useCreatePolicy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreatePolicyRequest) =>
      api.post<Policy>('/policies', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['policies'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}
