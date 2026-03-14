'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

/* eslint-disable @typescript-eslint/no-explicit-any */

export function useAuditLogs(filters?: {
  eventType?: string;
  entityType?: string;
  limit?: number;
  offset?: number;
}) {
  const params = new URLSearchParams();
  if (filters?.eventType) params.set('eventType', filters.eventType);
  if (filters?.entityType) params.set('entityType', filters.entityType);
  if (filters?.limit) params.set('limit', String(filters.limit));
  if (filters?.offset) params.set('offset', String(filters.offset));
  const qs = params.toString();

  return useQuery({
    queryKey: ['audit', filters],
    queryFn: () =>
      api.get<{ logs: any[]; total: number }>(
        `/audit${qs ? `?${qs}` : ''}`,
      ),
  });
}
