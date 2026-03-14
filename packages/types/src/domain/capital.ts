import { z } from 'zod';

export const ReserveSnapshotSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  totalDeposits: z.number().nonnegative(),
  lockedAmount: z.number().nonnegative(),
  availableAmount: z.number().nonnegative(),
  outstandingLiabilities: z.number().nonnegative(),
  sufficiencyRatio: z.number(),
  snapshotAt: z.date(),
});

export type ReserveSnapshot = z.infer<typeof ReserveSnapshotSchema>;

export const SolvencySnapshotSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  availableReserves: z.number(),
  stressLiabilities: z.number(),
  solvencyBuffer: z.number(),
  solvencyRatio: z.number(),
  scenario: z.string(),
  snapshotAt: z.date(),
});

export type SolvencySnapshot = z.infer<typeof SolvencySnapshotSchema>;
