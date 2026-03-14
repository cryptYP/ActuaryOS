'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';

interface SimulateTriggerInput {
  flightNumber: string;
  departureDate: string;
  delayMinutes: number;
}

export function useSimulateTrigger() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: SimulateTriggerInput) =>
      api.post('/triggers/simulate', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['claims'] });
      queryClient.invalidateQueries({ queryKey: ['policies'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}
