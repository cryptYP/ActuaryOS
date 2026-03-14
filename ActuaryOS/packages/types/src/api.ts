// ---------------------------------------------------------------------------
// Zod schemas for all API request/response types
// ---------------------------------------------------------------------------

import { z } from "zod";

// ---------------------------------------------------------------------------
// Shared primitives
// ---------------------------------------------------------------------------

const idField = z.string().uuid();
const dateField = z.coerce.date();
const nullableDateField = z.coerce.date().nullable();
const nullableString = z.string().nullable();

const poolStatusSchema = z.enum(["draft", "active", "paused", "closed"]);
const policyStatusSchema = z.enum([
  "quoted",
  "active",
  "claimed",
  "expired",
  "cancelled",
]);
const quoteStatusSchema = z.enum([
  "pending",
  "accepted",
  "declined",
  "expired",
]);
const claimStatusSchema = z.enum(["pending", "approved", "declined", "paid"]);
const payoutStatusSchema = z.enum([
  "created",
  "submitted",
  "confirmed",
  "failed",
]);
const settlementStatusSchema = z.enum(["pending", "settled", "failed"]);
const executionStatusSchema = z.enum([
  "pending",
  "executing",
  "completed",
  "failed",
]);
const coverageTypeSchema = z.enum([
  "flight_delay",
  "weather",
  "shipping",
  "event_cancellation",
  "custom",
]);
const triggerOutcomeSchema = z.enum([
  "triggered",
  "not_triggered",
  "inconclusive",
]);
const recommendationSchema = z.enum(["approve", "review", "decline"]);
const confidenceBandSchema = z.enum(["low", "medium", "high"]);
const scenarioSeveritySchema = z.enum([
  "normal",
  "moderate",
  "severe",
  "black_swan",
]);
const aiRunTypeSchema = z.enum([
  "underwriting",
  "reserve_memo",
  "claims_memo",
  "scenario",
]);
const aiRunStatusSchema = z.enum(["pending", "running", "completed", "failed"]);
const walletProviderTypeSchema = z.enum([
  "xrpl_testnet",
  "xrpl_mainnet",
  "demo",
]);
const rebalanceActionSchema = z.enum(["deploy", "unwind", "rebalance"]);

const reserveImpactSchema = z.object({
  newExpectedOutstandingLiabilities: z.number(),
  reserveSufficiencyBefore: z.number(),
  reserveSufficiencyAfter: z.number(),
  solvencyBufferBefore: z.number(),
  solvencyBufferAfter: z.number(),
});

const domainEventSchema = z.object({
  id: idField,
  type: z.string(),
  entityType: z.string(),
  entityId: z.string(),
  payload: z.unknown(),
  userId: nullableString,
  correlationId: z.string(),
  occurredAt: dateField,
});

// ---------------------------------------------------------------------------
// Pool
// ---------------------------------------------------------------------------

export const CreatePoolRequestSchema = z.object({
  name: z.string().min(1),
  slug: z.string().min(1),
  coverageType: coverageTypeSchema,
  currency: z.string().min(1),
  reserveTargetRatio: z.number().min(0),
  reserveMinimum: z.number().min(0),
  maxExposure: z.number().min(0),
  payoutRulesJson: z.record(z.unknown()),
  underwritingConfigJson: z.record(z.unknown()),
});
export type CreatePoolRequest = z.infer<typeof CreatePoolRequestSchema>;

export const CreatePoolResponseSchema = z.object({
  id: idField,
  orgId: z.string(),
  name: z.string(),
  slug: z.string(),
  coverageType: coverageTypeSchema,
  currency: z.string(),
  reserveTargetRatio: z.number(),
  reserveMinimum: z.number(),
  maxExposure: z.number(),
  payoutRulesJson: z.record(z.unknown()),
  underwritingConfigJson: z.record(z.unknown()),
  status: poolStatusSchema,
  createdByUserId: z.string(),
  createdAt: dateField,
  updatedAt: dateField,
});
export type CreatePoolResponse = z.infer<typeof CreatePoolResponseSchema>;

export const GetPoolResponseSchema = CreatePoolResponseSchema;
export type GetPoolResponse = z.infer<typeof GetPoolResponseSchema>;

export const ListPoolsResponseSchema = z.object({
  pools: z.array(CreatePoolResponseSchema),
  total: z.number().int(),
});
export type ListPoolsResponse = z.infer<typeof ListPoolsResponseSchema>;

// ---------------------------------------------------------------------------
// Capital Deposit
// ---------------------------------------------------------------------------

export const CreateDepositRequestSchema = z.object({
  poolId: idField,
  amount: z.number().positive(),
  currency: z.string().min(1),
});
export type CreateDepositRequest = z.infer<typeof CreateDepositRequestSchema>;

export const CreateDepositResponseSchema = z.object({
  id: idField,
  poolId: z.string(),
  userId: z.string(),
  amount: z.number(),
  currency: z.string(),
  txHash: nullableString,
  status: z.string(),
  createdAt: dateField,
  updatedAt: dateField,
});
export type CreateDepositResponse = z.infer<typeof CreateDepositResponseSchema>;

// ---------------------------------------------------------------------------
// Quote
// ---------------------------------------------------------------------------

export const CreateQuoteRequestSchema = z.object({
  poolId: idField,
  coverageType: coverageTypeSchema,
  flightNumber: z.string().min(1),
  airline: z.string().min(1),
  origin: z.string().min(1),
  destination: z.string().min(1),
  departureDate: z.string().min(1),
  triggerThresholdMinutes: z.number().int().positive(),
  requestedPayout: z.number().positive(),
});
export type CreateQuoteRequest = z.infer<typeof CreateQuoteRequestSchema>;

export const CreateQuoteResponseSchema = z.object({
  id: idField,
  poolId: z.string(),
  coverageType: coverageTypeSchema,
  flightNumber: z.string(),
  airline: z.string(),
  origin: z.string(),
  destination: z.string(),
  departureDate: z.string(),
  triggerThresholdMinutes: z.number(),
  requestedPayout: z.number(),
  probabilityOfTrigger: z.number(),
  expectedLoss: z.number(),
  riskLoad: z.number(),
  expenseLoad: z.number(),
  bufferLoad: z.number(),
  premium: z.number(),
  recommendation: recommendationSchema,
  confidenceBand: confidenceBandSchema,
  reserveImpact: reserveImpactSchema,
  drivers: z.array(z.string()),
  warnings: z.array(z.string()),
  memoMarkdown: z.string(),
  status: quoteStatusSchema,
  expiresAt: dateField,
  createdAt: dateField,
  updatedAt: dateField,
});
export type CreateQuoteResponse = z.infer<typeof CreateQuoteResponseSchema>;

export const GetQuoteResponseSchema = CreateQuoteResponseSchema;
export type GetQuoteResponse = z.infer<typeof GetQuoteResponseSchema>;

// ---------------------------------------------------------------------------
// Policy
// ---------------------------------------------------------------------------

export const CreatePolicyRequestSchema = z.object({
  quoteId: idField,
  policyholderId: idField,
  premiumTxHash: nullableString.optional(),
});
export type CreatePolicyRequest = z.infer<typeof CreatePolicyRequestSchema>;

export const CreatePolicyResponseSchema = z.object({
  id: idField,
  quoteId: z.string(),
  poolId: z.string(),
  policyholderId: z.string(),
  flightNumber: z.string(),
  airline: z.string(),
  origin: z.string(),
  destination: z.string(),
  departureDate: z.string(),
  triggerThresholdMinutes: z.number(),
  payoutAmount: z.number(),
  premiumPaid: z.number(),
  status: policyStatusSchema,
  premiumTxHash: nullableString,
  createdAt: dateField,
  updatedAt: dateField,
});
export type CreatePolicyResponse = z.infer<typeof CreatePolicyResponseSchema>;

export const GetPolicyResponseSchema = CreatePolicyResponseSchema;
export type GetPolicyResponse = z.infer<typeof GetPolicyResponseSchema>;

export const ListPoliciesResponseSchema = z.object({
  policies: z.array(CreatePolicyResponseSchema),
  total: z.number().int(),
});
export type ListPoliciesResponse = z.infer<typeof ListPoliciesResponseSchema>;

// ---------------------------------------------------------------------------
// Trigger
// ---------------------------------------------------------------------------

export const SimulateTriggerRequestSchema = z.object({
  flightNumber: z.string().min(1),
  departureDate: z.string().min(1),
  delayMinutes: z.number().int().min(0),
});
export type SimulateTriggerRequest = z.infer<
  typeof SimulateTriggerRequestSchema
>;

export const SimulateTriggerResponseSchema = z.object({
  triggerEventId: idField,
  flightNumber: z.string(),
  departureDate: z.string(),
  actualDelayMinutes: z.number(),
  outcome: triggerOutcomeSchema,
  affectedPolicies: z.number().int(),
  claimsCreated: z.number().int(),
});
export type SimulateTriggerResponse = z.infer<
  typeof SimulateTriggerResponseSchema
>;

export const IngestTriggerRequestSchema = z.object({
  flightNumber: z.string().min(1),
  departureDate: z.string().min(1),
  actualDelayMinutes: z.number().int().min(0),
  source: z.string().min(1),
  rawDataJson: z.record(z.unknown()).optional(),
});
export type IngestTriggerRequest = z.infer<typeof IngestTriggerRequestSchema>;

export const IngestTriggerResponseSchema = z.object({
  id: idField,
  flightNumber: z.string(),
  departureDate: z.string(),
  actualDelayMinutes: z.number(),
  outcome: triggerOutcomeSchema,
  source: z.string(),
  createdAt: dateField,
});
export type IngestTriggerResponse = z.infer<typeof IngestTriggerResponseSchema>;

// ---------------------------------------------------------------------------
// Claim
// ---------------------------------------------------------------------------

export const EvaluateClaimRequestSchema = z.object({
  policyId: idField,
  triggerEventId: idField,
});
export type EvaluateClaimRequest = z.infer<typeof EvaluateClaimRequestSchema>;

export const EvaluateClaimResponseSchema = z.object({
  claimId: idField,
  policyId: z.string(),
  triggerMet: z.boolean(),
  triggerReason: z.string(),
  payoutAmount: z.number(),
  claimStatus: claimStatusSchema,
  memoMarkdown: z.string(),
  settlementIntentId: z.string(),
});
export type EvaluateClaimResponse = z.infer<typeof EvaluateClaimResponseSchema>;

export const GetClaimResponseSchema = z.object({
  id: idField,
  policyId: z.string(),
  triggerEventId: z.string(),
  triggerMet: z.boolean(),
  triggerReason: z.string(),
  payoutAmount: z.number(),
  status: claimStatusSchema,
  memoMarkdown: nullableString,
  aiRunId: nullableString,
  createdAt: dateField,
  updatedAt: dateField,
});
export type GetClaimResponse = z.infer<typeof GetClaimResponseSchema>;

export const ListClaimsResponseSchema = z.object({
  claims: z.array(GetClaimResponseSchema),
  total: z.number().int(),
});
export type ListClaimsResponse = z.infer<typeof ListClaimsResponseSchema>;

// ---------------------------------------------------------------------------
// Payout
// ---------------------------------------------------------------------------

export const CreatePayoutRequestSchema = z.object({
  claimId: idField,
  toAddress: z.string().min(1),
  amount: z.number().positive(),
  currency: z.string().min(1),
});
export type CreatePayoutRequest = z.infer<typeof CreatePayoutRequestSchema>;

export const CreatePayoutResponseSchema = z.object({
  id: idField,
  claimId: z.string(),
  policyId: z.string(),
  toAddress: z.string(),
  amount: z.number(),
  currency: z.string(),
  status: payoutStatusSchema,
  txHash: nullableString,
  createdAt: dateField,
  updatedAt: dateField,
});
export type CreatePayoutResponse = z.infer<typeof CreatePayoutResponseSchema>;

export const GetPayoutResponseSchema = CreatePayoutResponseSchema;
export type GetPayoutResponse = z.infer<typeof GetPayoutResponseSchema>;

// ---------------------------------------------------------------------------
// Reserve
// ---------------------------------------------------------------------------

export const ReserveQuoteRequestSchema = z.object({
  poolId: idField,
  action: rebalanceActionSchema,
  notional: z.number().positive(),
});
export type ReserveQuoteRequest = z.infer<typeof ReserveQuoteRequestSchema>;

export const ReserveQuoteResponseSchema = z.object({
  quoteId: idField,
  poolId: z.string(),
  action: rebalanceActionSchema,
  availableCapital: z.number(),
  requiredReserveFloor: z.number(),
  surplusCapital: z.number(),
  quotedNotional: z.number(),
  estimatedCost: z.number(),
  estimatedSlippage: z.number(),
  liquidityWarning: z.string(),
  postActionReserveRatio: z.number(),
  postActionSolvencyBuffer: z.number(),
  rationale: z.string(),
});
export type ReserveQuoteResponse = z.infer<typeof ReserveQuoteResponseSchema>;

export const ReserveRebalanceRequestSchema = z.object({
  rebalanceIntentId: idField,
  confirm: z.boolean(),
});
export type ReserveRebalanceRequest = z.infer<
  typeof ReserveRebalanceRequestSchema
>;

export const ReserveRebalanceResponseSchema = z.object({
  id: idField,
  rebalanceIntentId: z.string(),
  executedNotional: z.number(),
  actualCost: z.number(),
  actualSlippage: z.number(),
  status: executionStatusSchema,
  createdAt: dateField,
  updatedAt: dateField,
});
export type ReserveRebalanceResponse = z.infer<
  typeof ReserveRebalanceResponseSchema
>;

export const ListExecutionsResponseSchema = z.object({
  executions: z.array(ReserveRebalanceResponseSchema),
  total: z.number().int(),
});
export type ListExecutionsResponse = z.infer<
  typeof ListExecutionsResponseSchema
>;

// ---------------------------------------------------------------------------
// Wallet
// ---------------------------------------------------------------------------

export const WalletSessionRequestSchema = z.object({
  address: z.string().min(1),
  providerType: walletProviderTypeSchema,
  network: z.string().min(1),
});
export type WalletSessionRequest = z.infer<typeof WalletSessionRequestSchema>;

export const WalletSessionResponseSchema = z.object({
  id: idField,
  userId: z.string(),
  address: z.string(),
  providerType: walletProviderTypeSchema,
  network: z.string(),
  isActive: z.boolean(),
  createdAt: dateField,
  updatedAt: dateField,
});
export type WalletSessionResponse = z.infer<typeof WalletSessionResponseSchema>;

// ---------------------------------------------------------------------------
// XRPL
// ---------------------------------------------------------------------------

export const XrplPaymentIntentRequestSchema = z.object({
  toAddress: z.string().min(1),
  amount: z.number().positive(),
  currency: z.string().min(1),
  issuer: nullableString.optional(),
  memo: z.string().optional(),
});
export type XrplPaymentIntentRequest = z.infer<
  typeof XrplPaymentIntentRequestSchema
>;

export const XrplPaymentIntentResponseSchema = z.object({
  id: idField,
  txHash: z.string(),
  ledgerIndex: z.number().int(),
  fromAddress: z.string(),
  toAddress: z.string(),
  amount: z.number(),
  currency: z.string(),
  issuer: nullableString,
  status: z.string(),
  memo: nullableString,
  explorerUrl: z.string(),
  createdAt: dateField,
});
export type XrplPaymentIntentResponse = z.infer<
  typeof XrplPaymentIntentResponseSchema
>;

export const XrplPayoutIntentRequestSchema = z.object({
  claimId: idField,
  toAddress: z.string().min(1),
  amount: z.number().positive(),
  currency: z.string().min(1),
});
export type XrplPayoutIntentRequest = z.infer<
  typeof XrplPayoutIntentRequestSchema
>;

export const XrplPayoutIntentResponseSchema = z.object({
  payoutIntentId: idField,
  txHash: z.string(),
  ledgerIndex: z.number().int(),
  status: z.string(),
  explorerUrl: z.string(),
  createdAt: dateField,
});
export type XrplPayoutIntentResponse = z.infer<
  typeof XrplPayoutIntentResponseSchema
>;

// ---------------------------------------------------------------------------
// AI
// ---------------------------------------------------------------------------

export const AiUnderwriteRequestSchema = z.object({
  quoteId: idField,
  poolId: idField,
  coverageType: coverageTypeSchema,
  flightNumber: z.string().min(1),
  airline: z.string().min(1),
  origin: z.string().min(1),
  destination: z.string().min(1),
  departureDate: z.string().min(1),
  triggerThresholdMinutes: z.number().int().positive(),
  requestedPayout: z.number().positive(),
});
export type AiUnderwriteRequest = z.infer<typeof AiUnderwriteRequestSchema>;

export const AiUnderwriteResponseSchema = z.object({
  quoteId: z.string(),
  coverageType: coverageTypeSchema,
  probabilityOfTrigger: z.number(),
  expectedPayout: z.number(),
  expectedLoss: z.number(),
  riskLoad: z.number(),
  expenseLoad: z.number(),
  bufferLoad: z.number(),
  premium: z.number(),
  reserveImpact: reserveImpactSchema,
  recommendation: recommendationSchema,
  confidenceBand: confidenceBandSchema,
  drivers: z.array(z.string()),
  warnings: z.array(z.string()),
  memoMarkdown: z.string(),
  aiRunId: idField,
});
export type AiUnderwriteResponse = z.infer<typeof AiUnderwriteResponseSchema>;

export const AiReserveMemoRequestSchema = z.object({
  poolId: idField,
  action: rebalanceActionSchema,
  quotedNotional: z.number(),
  estimatedCost: z.number(),
  estimatedSlippage: z.number(),
});
export type AiReserveMemoRequest = z.infer<typeof AiReserveMemoRequestSchema>;

export const AiReserveMemoResponseSchema = z.object({
  memoMarkdown: z.string(),
  rationale: z.string(),
  riskAssessment: z.string(),
  aiRunId: idField,
});
export type AiReserveMemoResponse = z.infer<typeof AiReserveMemoResponseSchema>;

export const GetAiRunResponseSchema = z.object({
  id: idField,
  type: aiRunTypeSchema,
  status: aiRunStatusSchema,
  inputJson: z.record(z.unknown()),
  outputJson: z.record(z.unknown()).nullable(),
  provider: z.string(),
  model: z.string(),
  tokensUsed: z.number().nullable(),
  durationMs: z.number().nullable(),
  createdAt: dateField,
  updatedAt: dateField,
});
export type GetAiRunResponse = z.infer<typeof GetAiRunResponseSchema>;

// ---------------------------------------------------------------------------
// Audit Logs
// ---------------------------------------------------------------------------

export const ListAuditLogsResponseSchema = z.object({
  logs: z.array(
    z.object({
      id: idField,
      eventType: z.string(),
      entityType: z.string(),
      entityId: z.string(),
      userId: nullableString,
      payloadJson: z.record(z.unknown()),
      correlationId: z.string(),
      createdAt: dateField,
    })
  ),
  total: z.number().int(),
});
export type ListAuditLogsResponse = z.infer<typeof ListAuditLogsResponseSchema>;

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

export const DashboardSummaryResponseSchema = z.object({
  totalReserves: z.number(),
  totalLiabilities: z.number(),
  reserveSufficiencyRatio: z.number(),
  solvencyBuffer: z.number(),
  lossRatio: z.number(),
  activePolicies: z.number().int(),
  totalPremiumEarned: z.number(),
  totalClaimsPaid: z.number(),
  recentEvents: z.array(domainEventSchema),
});
export type DashboardSummaryResponse = z.infer<
  typeof DashboardSummaryResponseSchema
>;
