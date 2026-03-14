'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

export function usePoliciesList(filters?: { poolId?: string; status?: string }) {
  const params = new URLSearchParams();
  if (filters?.poolId) params.set('poolId', filters.poolId);
  if (filters?.status) params.set('status', filters.status);
  const qs = params.toString();

  return useQuery({
    queryKey: ['policies', filters],
    queryFn: () =>
      api.get<{ policies: any[]; total: number }>(
        `/policies${qs ? `?${qs}` : ''}`,
      ),
  });
}

export function usePolicy(id: string) {
  return useQuery({
    queryKey: ['policies', id],
    queryFn: () => api.get<any>(`/policies/${id}`),
    enabled: !!id,
  });
}

export function useCreatePolicy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { quoteId: string; policyholderId: string }) =>
      api.post<any>('/policies', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['policies'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}
