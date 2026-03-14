import { z } from 'zod';
import { ExecutionStatus } from '../enums.js';

export const ReserveAccountSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  totalDeposits: z.number().nonnegative(),
  lockedAmount: z.number().nonnegative(),
  availableAmount: z.number().nonnegative(),
  outstandingLiabilities: z.number().nonnegative(),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type ReserveAccount = z.infer<typeof ReserveAccountSchema>;

export const CapitalDepositSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  reserveId: z.string(),
  amount: z.number().positive(),
  depositorId: z.string(),
  chainTxId: z.string().nullable(),
  createdAt: z.date(),
});

export type CapitalDeposit = z.infer<typeof CapitalDepositSchema>;

export const ReserveRebalanceIntentSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  fromAsset: z.string(),
  toAsset: z.string(),
  amount: z.number().positive(),
  reason: z.string(),
  status: z.nativeEnum(ExecutionStatus),
  liquidQuoteId: z.string().nullable(),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type ReserveRebalanceIntent = z.infer<typeof ReserveRebalanceIntentSchema>;

export const ReserveExecutionSchema = z.object({
  id: z.string(),
  rebalanceId: z.string(),
  status: z.nativeEnum(ExecutionStatus),
  executedAmount: z.number().nonnegative(),
  slippage: z.number().nullable(),
  liquidTxId: z.string().nullable(),
  executedAt: z.date().nullable(),
  createdAt: z.date(),
});

export type ReserveExecution = z.infer<typeof ReserveExecutionSchema>;
