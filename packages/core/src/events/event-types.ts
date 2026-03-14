export type DomainEvent =
  | { type: 'POOL_CREATED'; poolId: string }
  | { type: 'DEPOSIT_RECEIVED'; poolId: string; amount: number }
  | { type: 'QUOTE_GENERATED'; quoteId: string; poolId: string }
  | { type: 'POLICY_ISSUED'; policyId: string; poolId: string }
  | { type: 'TRIGGER_FIRED'; triggerId: string; poolId: string }
  | { type: 'CLAIM_EVALUATED'; claimId: string; policyId: string }
  | { type: 'PAYOUT_CREATED'; payoutId: string; claimId: string }
  | { type: 'SETTLEMENT_COMPLETED'; settlementId: string; payoutId: string }
  | { type: 'RESERVE_LOCKED'; poolId: string; amount: number }
  | { type: 'RESERVE_RELEASED'; poolId: string; amount: number }
  | { type: 'RESERVE_REBALANCED'; poolId: string; rebalanceId: string };
