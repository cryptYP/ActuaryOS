'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { CreateQuoteRequest, PolicyQuote } from '@actuaryos/types';

export function useCreateQuote() {
  return useMutation({
    mutationFn: (input: CreateQuoteRequest) =>
      api.post<PolicyQuote & { underwritingResult: unknown }>('/quotes', input),
  });
}

export function useQuote(id: string) {
  return useQuery({
    queryKey: ['quotes', id],
    queryFn: () => api.get<PolicyQuote>(`/quotes/${id}`),
    enabled: !!id,
  });
}

export function useAcceptQuote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, policyholderId }: { id: string; policyholderId?: string }) =>
      api.post<PolicyQuote>(`/quotes/${id}/accept`, { policyholderId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['quotes'] });
    },
  });
}
