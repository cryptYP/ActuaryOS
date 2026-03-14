import { z } from 'zod';

export const ScenarioSnapshotSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  scenarioType: z.enum(['normal', 'moderate', 'severe', 'black_swan']),
  multiplier: z.number().positive(),
  projectedClaims: z.number().nonnegative(),
  projectedPayouts: z.number().nonnegative(),
  reserveAfterStress: z.number(),
  narrative: z.string().nullable(),
  aiRunId: z.string().nullable(),
  createdAt: z.date(),
});

export type ScenarioSnapshot = z.infer<typeof ScenarioSnapshotSchema>;
