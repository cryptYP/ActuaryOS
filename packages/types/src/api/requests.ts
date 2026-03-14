import { z } from 'zod';
import { CoverageType } from '../enums.js';

export const CreatePoolRequestSchema = z.object({
  name: z.string().min(1).max(200),
  description: z.string().optional(),
  coverageType: z.nativeEnum(CoverageType),
  maxCoverage: z.number().positive(),
  riskLoadPercent: z.number().min(0).max(100).optional(),
  expenseLoadPercent: z.number().min(0).max(100).optional(),
  bufferLoadPercent: z.number().min(0).max(100).optional(),
});

export type CreatePoolRequest = z.infer<typeof CreatePoolRequestSchema>;

export const UpdatePoolRequestSchema = z.object({
  name: z.string().min(1).max(200).optional(),
  description: z.string().optional(),
  status: z.enum(['ACTIVE', 'PAUSED', 'CLOSED']).optional(),
  maxCoverage: z.number().positive().optional(),
});

export type UpdatePoolRequest = z.infer<typeof UpdatePoolRequestSchema>;

export const CreateDepositRequestSchema = z.object({
  amount: z.number().positive(),
  depositorId: z.string(),
});

export type CreateDepositRequest = z.infer<typeof CreateDepositRequestSchema>;

export const GenerateQuoteRequestSchema = z.object({
  poolId: z.string(),
  coverageType: z.nativeEnum(CoverageType),
  coverageAmount: z.number().positive(),
  inputData: z.record(z.unknown()),
});

export type GenerateQuoteRequest = z.infer<typeof GenerateQuoteRequestSchema>;

export const IssuePolicyRequestSchema = z.object({
  quoteId: z.string(),
  policyholderId: z.string(),
  startDate: z.string().datetime(),
  endDate: z.string().datetime(),
});

export type IssuePolicyRequest = z.infer<typeof IssuePolicyRequestSchema>;

export const SimulateTriggerRequestSchema = z.object({
  poolId: z.string(),
  eventType: z.string(),
  eventData: z.record(z.unknown()),
});

export type SimulateTriggerRequest = z.infer<typeof SimulateTriggerRequestSchema>;

export const EvaluateClaimRequestSchema = z.object({
  triggerId: z.string(),
  policyId: z.string(),
});

export type EvaluateClaimRequest = z.infer<typeof EvaluateClaimRequestSchema>;

export const CreatePayoutRequestSchema = z.object({
  claimId: z.string(),
});

export type CreatePayoutRequest = z.infer<typeof CreatePayoutRequestSchema>;

export const ReserveQuoteRequestSchema = z.object({
  poolId: z.string(),
  fromAsset: z.string(),
  toAsset: z.string(),
  amount: z.number().positive(),
  reason: z.string(),
});

export type ReserveQuoteRequest = z.infer<typeof ReserveQuoteRequestSchema>;

export const RebalanceRequestSchema = z.object({
  rebalanceId: z.string(),
});

export type RebalanceRequest = z.infer<typeof RebalanceRequestSchema>;

export const PaymentIntentRequestSchema = z.object({
  poolId: z.string(),
  amount: z.number().positive(),
  currency: z.string().default('RLUSD'),
  fromAddress: z.string(),
});

export type PaymentIntentRequest = z.infer<typeof PaymentIntentRequestSchema>;

export const PayoutIntentRequestSchema = z.object({
  payoutId: z.string(),
});

export type PayoutIntentRequest = z.infer<typeof PayoutIntentRequestSchema>;

export const WalletSessionRequestSchema = z.object({
  provider: z.enum(['XRPL', 'MOCK']),
  address: z.string(),
});

export type WalletSessionRequest = z.infer<typeof WalletSessionRequestSchema>;

export const AiUnderwriteRequestSchema = z.object({
  quoteId: z.string(),
});

export type AiUnderwriteRequest = z.infer<typeof AiUnderwriteRequestSchema>;

export const AiReserveMemoRequestSchema = z.object({
  poolId: z.string(),
});

export type AiReserveMemoRequest = z.infer<typeof AiReserveMemoRequestSchema>;
