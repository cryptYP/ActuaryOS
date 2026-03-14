// ---------------------------------------------------------------------------
// Domain Enums — defined as const objects with derived union types
// ---------------------------------------------------------------------------

export const PoolStatus = {
  DRAFT: "draft",
  ACTIVE: "active",
  PAUSED: "paused",
  CLOSED: "closed",
} as const;
export type PoolStatus = (typeof PoolStatus)[keyof typeof PoolStatus];

export const PolicyStatus = {
  QUOTED: "quoted",
  ACTIVE: "active",
  CLAIMED: "claimed",
  EXPIRED: "expired",
  CANCELLED: "cancelled",
} as const;
export type PolicyStatus = (typeof PolicyStatus)[keyof typeof PolicyStatus];

export const QuoteStatus = {
  PENDING: "pending",
  ACCEPTED: "accepted",
  DECLINED: "declined",
  EXPIRED: "expired",
} as const;
export type QuoteStatus = (typeof QuoteStatus)[keyof typeof QuoteStatus];

export const ClaimStatus = {
  PENDING: "pending",
  APPROVED: "approved",
  DECLINED: "declined",
  PAID: "paid",
} as const;
export type ClaimStatus = (typeof ClaimStatus)[keyof typeof ClaimStatus];

export const PayoutStatus = {
  CREATED: "created",
  SUBMITTED: "submitted",
  CONFIRMED: "confirmed",
  FAILED: "failed",
} as const;
export type PayoutStatus = (typeof PayoutStatus)[keyof typeof PayoutStatus];

export const SettlementStatus = {
  PENDING: "pending",
  SETTLED: "settled",
  FAILED: "failed",
} as const;
export type SettlementStatus =
  (typeof SettlementStatus)[keyof typeof SettlementStatus];

export const ExecutionStatus = {
  PENDING: "pending",
  EXECUTING: "executing",
  COMPLETED: "completed",
  FAILED: "failed",
} as const;
export type ExecutionStatus =
  (typeof ExecutionStatus)[keyof typeof ExecutionStatus];

export const CoverageType = {
  FLIGHT_DELAY: "flight_delay",
  WEATHER: "weather",
  SHIPPING: "shipping",
  EVENT_CANCELLATION: "event_cancellation",
  CUSTOM: "custom",
} as const;
export type CoverageType = (typeof CoverageType)[keyof typeof CoverageType];

export const TriggerOutcome = {
  TRIGGERED: "triggered",
  NOT_TRIGGERED: "not_triggered",
  INCONCLUSIVE: "inconclusive",
} as const;
export type TriggerOutcome =
  (typeof TriggerOutcome)[keyof typeof TriggerOutcome];

export const UnderwritingRecommendation = {
  APPROVE: "approve",
  REVIEW: "review",
  DECLINE: "decline",
} as const;
export type UnderwritingRecommendation =
  (typeof UnderwritingRecommendation)[keyof typeof UnderwritingRecommendation];

export const ConfidenceBand = {
  LOW: "low",
  MEDIUM: "medium",
  HIGH: "high",
} as const;
export type ConfidenceBand =
  (typeof ConfidenceBand)[keyof typeof ConfidenceBand];

export const ScenarioSeverity = {
  NORMAL: "normal",
  MODERATE: "moderate",
  SEVERE: "severe",
  BLACK_SWAN: "black_swan",
} as const;
export type ScenarioSeverity =
  (typeof ScenarioSeverity)[keyof typeof ScenarioSeverity];

export const AiRunType = {
  UNDERWRITING: "underwriting",
  RESERVE_MEMO: "reserve_memo",
  CLAIMS_MEMO: "claims_memo",
  SCENARIO: "scenario",
} as const;
export type AiRunType = (typeof AiRunType)[keyof typeof AiRunType];

export const AiRunStatus = {
  PENDING: "pending",
  RUNNING: "running",
  COMPLETED: "completed",
  FAILED: "failed",
} as const;
export type AiRunStatus = (typeof AiRunStatus)[keyof typeof AiRunStatus];

export const WalletProviderType = {
  XRPL_TESTNET: "xrpl_testnet",
  XRPL_MAINNET: "xrpl_mainnet",
  DEMO: "demo",
} as const;
export type WalletProviderType =
  (typeof WalletProviderType)[keyof typeof WalletProviderType];

export const DomainEventType = {
  POOL_CREATED: "pool.created",
  DEPOSIT_REQUESTED: "deposit.requested",
  DEPOSIT_CONFIRMED: "deposit.confirmed",
  QUOTE_GENERATED: "quote.generated",
  QUOTE_ACCEPTED: "quote.accepted",
  POLICY_ISSUED: "policy.issued",
  TRIGGER_INGESTED: "trigger.ingested",
  CLAIM_EVALUATED: "claim.evaluated",
  CLAIM_APPROVED: "claim.approved",
  PAYOUT_CREATED: "payout.created",
  PAYOUT_SUBMITTED: "payout.submitted",
  PAYOUT_CONFIRMED: "payout.confirmed",
  RESERVE_QUOTED: "reserve.quoted",
  RESERVE_EXECUTED: "reserve.executed",
  AI_MEMO_GENERATED: "ai.memo.generated",
  XRPL_TX_RECORDED: "xrpl.tx.recorded",
} as const;
export type DomainEventType =
  (typeof DomainEventType)[keyof typeof DomainEventType];
