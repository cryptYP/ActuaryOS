'use client';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api-client';
import type { SimulateTriggerRequest } from '@actuaryos/types';

export function useSimulateTrigger() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: SimulateTriggerRequest) =>
      api.post('/triggers/simulate', input),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['claims'] });
      queryClient.invalidateQueries({ queryKey: ['policies'] });
      queryClient.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });
}
