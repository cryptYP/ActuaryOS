import { z } from 'zod';
import { ClaimStatus, TriggerOutcome, PayoutStatus, SettlementStatus } from '../enums.js';

export const TriggerEventSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  eventType: z.string(),
  eventData: z.record(z.unknown()),
  outcome: z.nativeEnum(TriggerOutcome),
  affectedPolicies: z.array(z.string()),
  source: z.enum(['simulated', 'ingested']),
  createdAt: z.date(),
});

export type TriggerEvent = z.infer<typeof TriggerEventSchema>;

export const ClaimSchema = z.object({
  id: z.string(),
  policyId: z.string(),
  poolId: z.string(),
  triggerId: z.string(),
  status: z.nativeEnum(ClaimStatus),
  claimAmount: z.number().nonnegative(),
  approvedAmount: z.number().nonnegative().nullable(),
  rationale: z.string().nullable(),
  aiRunId: z.string().nullable(),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type Claim = z.infer<typeof ClaimSchema>;

export const PayoutIntentSchema = z.object({
  id: z.string(),
  claimId: z.string(),
  policyId: z.string(),
  poolId: z.string(),
  amount: z.number().positive(),
  recipientAddress: z.string(),
  status: z.nativeEnum(PayoutStatus),
  chainTxId: z.string().nullable(),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type PayoutIntent = z.infer<typeof PayoutIntentSchema>;

export const SettlementEventSchema = z.object({
  id: z.string(),
  payoutId: z.string(),
  status: z.nativeEnum(SettlementStatus),
  chainTxHash: z.string().nullable(),
  settledAmount: z.number().nonnegative(),
  settledAt: z.date().nullable(),
  createdAt: z.date(),
});

export type SettlementEvent = z.infer<typeof SettlementEventSchema>;
