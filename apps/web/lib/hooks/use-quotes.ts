'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

interface CreateQuoteInput {
  poolId: string;
  coverageType: string;
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  departureDate: string;
  triggerThresholdMinutes: number;
  requestedPayout: number;
}

export function useCreateQuote() {
  return useMutation({
    mutationFn: (input: CreateQuoteInput) =>
      api.post<any>('/quotes', input),
  });
}

export function useQuote(id: string) {
  return useQuery({
    queryKey: ['quotes', id],
    queryFn: () => api.get<any>(`/quotes/${id}`),
    enabled: !!id,
  });
}

export function useAcceptQuote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, policyholderId }: { id: string; policyholderId?: string }) =>
      api.post<any>(`/quotes/${id}/accept`, { policyholderId }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['quotes'] });
    },
  });
}
