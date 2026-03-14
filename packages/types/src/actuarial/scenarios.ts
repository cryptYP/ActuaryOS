import { z } from 'zod';

export const StressScenarioSchema = z.object({
  type: z.enum(['normal', 'moderate', 'severe', 'black_swan']),
  name: z.string(),
  description: z.string(),
  claimsMultiplier: z.number().positive(),
  severityMultiplier: z.number().positive(),
});

export type StressScenario = z.infer<typeof StressScenarioSchema>;

export const StressTestInputSchema = z.object({
  availableReserves: z.number().nonnegative(),
  outstandingLiabilities: z.number().nonnegative(),
  activePolicyCount: z.number().nonnegative(),
  averageClaimAmount: z.number().nonnegative(),
  historicalLossRatio: z.number().min(0).max(10),
});

export type StressTestInput = z.infer<typeof StressTestInputSchema>;

export const StressTestOutputSchema = z.object({
  scenario: StressScenarioSchema,
  projectedClaims: z.number(),
  projectedPayouts: z.number(),
  reserveAfterStress: z.number(),
  solvencyRatio: z.number(),
  breachesThreshold: z.boolean(),
});

export type StressTestOutput = z.infer<typeof StressTestOutputSchema>;
