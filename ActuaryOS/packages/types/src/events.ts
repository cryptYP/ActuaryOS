// ---------------------------------------------------------------------------
// Domain event helpers — typed factory functions
// ---------------------------------------------------------------------------

import { randomUUID } from "crypto";
import type { DomainEvent } from "./domain";
import { DomainEventType } from "./enums";
import type {
  Pool,
  CapitalDeposit,
  PolicyQuote,
  Policy,
  TriggerEvent,
  Claim,
  PayoutIntent,
  SettlementEvent,
  ReserveRebalanceIntent,
  ReserveExecution,
  AiRun,
  ChainTransaction,
} from "./domain";

// ---------------------------------------------------------------------------
// Payload types for each domain event
// ---------------------------------------------------------------------------

export interface PoolCreatedPayload {
  pool: Pool;
}

export interface DepositRequestedPayload {
  deposit: CapitalDeposit;
}

export interface DepositConfirmedPayload {
  deposit: CapitalDeposit;
  txHash: string;
}

export interface QuoteGeneratedPayload {
  quote: PolicyQuote;
}

export interface QuoteAcceptedPayload {
  quoteId: string;
  policyholderId: string;
}

export interface PolicyIssuedPayload {
  policy: Policy;
}

export interface TriggerIngestedPayload {
  triggerEvent: TriggerEvent;
}

export interface ClaimEvaluatedPayload {
  claim: Claim;
}

export interface ClaimApprovedPayload {
  claim: Claim;
  payoutAmount: number;
}

export interface PayoutCreatedPayload {
  payoutIntent: PayoutIntent;
}

export interface PayoutSubmittedPayload {
  payoutIntent: PayoutIntent;
  txHash: string;
}

export interface PayoutConfirmedPayload {
  payoutIntent: PayoutIntent;
  settlement: SettlementEvent;
}

export interface ReserveQuotedPayload {
  rebalanceIntent: ReserveRebalanceIntent;
}

export interface ReserveExecutedPayload {
  execution: ReserveExecution;
}

export interface AiMemoGeneratedPayload {
  aiRun: AiRun;
  memoMarkdown: string;
  entityType: string;
  entityId: string;
}

export interface XrplTxRecordedPayload {
  transaction: ChainTransaction;
}

// ---------------------------------------------------------------------------
// Payload map — maps event type to its payload
// ---------------------------------------------------------------------------

export interface DomainEventPayloadMap {
  "pool.created": PoolCreatedPayload;
  "deposit.requested": DepositRequestedPayload;
  "deposit.confirmed": DepositConfirmedPayload;
  "quote.generated": QuoteGeneratedPayload;
  "quote.accepted": QuoteAcceptedPayload;
  "policy.issued": PolicyIssuedPayload;
  "trigger.ingested": TriggerIngestedPayload;
  "claim.evaluated": ClaimEvaluatedPayload;
  "claim.approved": ClaimApprovedPayload;
  "payout.created": PayoutCreatedPayload;
  "payout.submitted": PayoutSubmittedPayload;
  "payout.confirmed": PayoutConfirmedPayload;
  "reserve.quoted": ReserveQuotedPayload;
  "reserve.executed": ReserveExecutedPayload;
  "ai.memo.generated": AiMemoGeneratedPayload;
  "xrpl.tx.recorded": XrplTxRecordedPayload;
}

// ---------------------------------------------------------------------------
// Typed domain event — narrows payload by event type
// ---------------------------------------------------------------------------

export type TypedDomainEvent<T extends keyof DomainEventPayloadMap> =
  DomainEvent<DomainEventPayloadMap[T]> & { type: T };

// ---------------------------------------------------------------------------
// Factory function
// ---------------------------------------------------------------------------

export function createDomainEvent<T extends keyof DomainEventPayloadMap>(
  type: T,
  entityType: string,
  entityId: string,
  payload: DomainEventPayloadMap[T],
  options?: {
    userId?: string | null;
    correlationId?: string;
  }
): TypedDomainEvent<T> {
  return {
    id: randomUUID(),
    type,
    entityType,
    entityId,
    payload,
    userId: options?.userId ?? null,
    correlationId: options?.correlationId ?? randomUUID(),
    occurredAt: new Date(),
  } as TypedDomainEvent<T>;
}

// ---------------------------------------------------------------------------
// Convenience factories for each event type
// ---------------------------------------------------------------------------

export function poolCreated(
  pool: Pool,
  userId: string,
  correlationId?: string
): TypedDomainEvent<"pool.created"> {
  return createDomainEvent(
    "pool.created",
    "Pool",
    pool.id,
    { pool },
    { userId, correlationId }
  );
}

export function depositRequested(
  deposit: CapitalDeposit,
  userId: string,
  correlationId?: string
): TypedDomainEvent<"deposit.requested"> {
  return createDomainEvent(
    "deposit.requested",
    "CapitalDeposit",
    deposit.id,
    { deposit },
    { userId, correlationId }
  );
}

export function depositConfirmed(
  deposit: CapitalDeposit,
  txHash: string,
  correlationId?: string
): TypedDomainEvent<"deposit.confirmed"> {
  return createDomainEvent(
    "deposit.confirmed",
    "CapitalDeposit",
    deposit.id,
    { deposit, txHash },
    { userId: deposit.userId, correlationId }
  );
}

export function quoteGenerated(
  quote: PolicyQuote,
  correlationId?: string
): TypedDomainEvent<"quote.generated"> {
  return createDomainEvent(
    "quote.generated",
    "PolicyQuote",
    quote.id,
    { quote },
    { correlationId }
  );
}

export function quoteAccepted(
  quoteId: string,
  policyholderId: string,
  correlationId?: string
): TypedDomainEvent<"quote.accepted"> {
  return createDomainEvent(
    "quote.accepted",
    "PolicyQuote",
    quoteId,
    { quoteId, policyholderId },
    { correlationId }
  );
}

export function policyIssued(
  policy: Policy,
  correlationId?: string
): TypedDomainEvent<"policy.issued"> {
  return createDomainEvent(
    "policy.issued",
    "Policy",
    policy.id,
    { policy },
    { userId: policy.policyholderId, correlationId }
  );
}

export function triggerIngested(
  triggerEvent: TriggerEvent,
  correlationId?: string
): TypedDomainEvent<"trigger.ingested"> {
  return createDomainEvent(
    "trigger.ingested",
    "TriggerEvent",
    triggerEvent.id,
    { triggerEvent },
    { correlationId }
  );
}

export function claimEvaluated(
  claim: Claim,
  correlationId?: string
): TypedDomainEvent<"claim.evaluated"> {
  return createDomainEvent(
    "claim.evaluated",
    "Claim",
    claim.id,
    { claim },
    { correlationId }
  );
}

export function claimApproved(
  claim: Claim,
  correlationId?: string
): TypedDomainEvent<"claim.approved"> {
  return createDomainEvent(
    "claim.approved",
    "Claim",
    claim.id,
    { claim, payoutAmount: claim.payoutAmount },
    { correlationId }
  );
}

export function payoutCreated(
  payoutIntent: PayoutIntent,
  correlationId?: string
): TypedDomainEvent<"payout.created"> {
  return createDomainEvent(
    "payout.created",
    "PayoutIntent",
    payoutIntent.id,
    { payoutIntent },
    { correlationId }
  );
}

export function payoutSubmitted(
  payoutIntent: PayoutIntent,
  txHash: string,
  correlationId?: string
): TypedDomainEvent<"payout.submitted"> {
  return createDomainEvent(
    "payout.submitted",
    "PayoutIntent",
    payoutIntent.id,
    { payoutIntent, txHash },
    { correlationId }
  );
}

export function payoutConfirmed(
  payoutIntent: PayoutIntent,
  settlement: SettlementEvent,
  correlationId?: string
): TypedDomainEvent<"payout.confirmed"> {
  return createDomainEvent(
    "payout.confirmed",
    "PayoutIntent",
    payoutIntent.id,
    { payoutIntent, settlement },
    { correlationId }
  );
}

export function reserveQuoted(
  rebalanceIntent: ReserveRebalanceIntent,
  correlationId?: string
): TypedDomainEvent<"reserve.quoted"> {
  return createDomainEvent(
    "reserve.quoted",
    "ReserveRebalanceIntent",
    rebalanceIntent.id,
    { rebalanceIntent },
    { correlationId }
  );
}

export function reserveExecuted(
  execution: ReserveExecution,
  correlationId?: string
): TypedDomainEvent<"reserve.executed"> {
  return createDomainEvent(
    "reserve.executed",
    "ReserveExecution",
    execution.id,
    { execution },
    { correlationId }
  );
}

export function aiMemoGenerated(
  aiRun: AiRun,
  memoMarkdown: string,
  entityType: string,
  entityId: string,
  correlationId?: string
): TypedDomainEvent<"ai.memo.generated"> {
  return createDomainEvent(
    "ai.memo.generated",
    entityType,
    entityId,
    { aiRun, memoMarkdown, entityType, entityId },
    { correlationId }
  );
}

export function xrplTxRecorded(
  transaction: ChainTransaction,
  correlationId?: string
): TypedDomainEvent<"xrpl.tx.recorded"> {
  return createDomainEvent(
    "xrpl.tx.recorded",
    "ChainTransaction",
    transaction.id,
    { transaction },
    { correlationId }
  );
}
