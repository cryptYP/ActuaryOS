// ---------------------------------------------------------------------------
// Domain Entities & Nested Value Types
// ---------------------------------------------------------------------------

import type {
  PoolStatus,
  PolicyStatus,
  QuoteStatus,
  ClaimStatus,
  PayoutStatus,
  SettlementStatus,
  ExecutionStatus,
  CoverageType,
  TriggerOutcome,
  UnderwritingRecommendation,
  ConfidenceBand,
  ScenarioSeverity,
  AiRunType,
  AiRunStatus,
  WalletProviderType,
  DomainEventType,
} from "./enums";

// ---------------------------------------------------------------------------
// Nested value types
// ---------------------------------------------------------------------------

export interface ReserveImpact {
  newExpectedOutstandingLiabilities: number;
  reserveSufficiencyBefore: number;
  reserveSufficiencyAfter: number;
  solvencyBufferBefore: number;
  solvencyBufferAfter: number;
}

export interface UnderwritingResult {
  quoteId: string;
  coverageType: CoverageType;
  probabilityOfTrigger: number;
  expectedPayout: number;
  expectedLoss: number;
  riskLoad: number;
  expenseLoad: number;
  bufferLoad: number;
  premium: number;
  reserveImpact: ReserveImpact;
  recommendation: UnderwritingRecommendation;
  confidenceBand: ConfidenceBand;
  drivers: string[];
  warnings: string[];
  memoMarkdown: string;
}

export interface ClaimResult {
  claimId: string;
  policyId: string;
  triggerMet: boolean;
  triggerReason: string;
  payoutAmount: number;
  claimStatus: ClaimStatus;
  memoMarkdown: string;
  settlementIntentId: string;
}

export interface ReserveQuote {
  quoteId: string;
  poolId: string;
  action: "deploy" | "unwind" | "rebalance";
  availableCapital: number;
  requiredReserveFloor: number;
  surplusCapital: number;
  quotedNotional: number;
  estimatedCost: number;
  estimatedSlippage: number;
  liquidityWarning: string;
  postActionReserveRatio: number;
  postActionSolvencyBuffer: number;
  rationale: string;
}

export interface DashboardSummary {
  totalReserves: number;
  totalLiabilities: number;
  reserveSufficiencyRatio: number;
  solvencyBuffer: number;
  lossRatio: number;
  activePolicies: number;
  totalPremiumEarned: number;
  totalClaimsPaid: number;
  recentEvents: DomainEvent[];
}

// ---------------------------------------------------------------------------
// Core domain event envelope
// ---------------------------------------------------------------------------

export interface DomainEvent<TPayload = unknown> {
  id: string;
  type: DomainEventType;
  entityType: string;
  entityId: string;
  payload: TPayload;
  userId: string | null;
  correlationId: string;
  occurredAt: Date;
}

// ---------------------------------------------------------------------------
// Domain Entities (23 total)
// ---------------------------------------------------------------------------

export interface User {
  id: string;
  email: string;
  name: string;
  role: "operator" | "provider" | "policyholder" | "analyst" | "admin";
  orgId: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface Pool {
  id: string;
  orgId: string;
  name: string;
  slug: string;
  coverageType: CoverageType;
  currency: string;
  reserveTargetRatio: number;
  reserveMinimum: number;
  maxExposure: number;
  payoutRulesJson: Record<string, unknown>;
  underwritingConfigJson: Record<string, unknown>;
  status: PoolStatus;
  createdByUserId: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface ReserveAccount {
  id: string;
  poolId: string;
  availableBalance: number;
  lockedBalance: number;
  totalDeposited: number;
  totalWithdrawn: number;
  createdAt: Date;
  updatedAt: Date;
}

export interface CapitalDeposit {
  id: string;
  poolId: string;
  userId: string;
  amount: number;
  currency: string;
  txHash: string | null;
  status: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface PolicyQuote {
  id: string;
  poolId: string;
  coverageType: CoverageType;
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  departureDate: string;
  triggerThresholdMinutes: number;
  requestedPayout: number;
  probabilityOfTrigger: number;
  expectedLoss: number;
  riskLoad: number;
  expenseLoad: number;
  bufferLoad: number;
  premium: number;
  recommendation: UnderwritingRecommendation;
  confidenceBand: ConfidenceBand;
  reserveImpact: ReserveImpact;
  drivers: string[];
  warnings: string[];
  memoMarkdown: string;
  status: QuoteStatus;
  expiresAt: Date;
  createdAt: Date;
  updatedAt: Date;
}

export interface Policy {
  id: string;
  quoteId: string;
  poolId: string;
  policyholderId: string;
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  departureDate: string;
  triggerThresholdMinutes: number;
  payoutAmount: number;
  premiumPaid: number;
  status: PolicyStatus;
  premiumTxHash: string | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface Policyholder {
  id: string;
  userId: string;
  walletAddress: string;
  name: string;
  email: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface UnderwritingDecision {
  id: string;
  quoteId: string;
  recommendation: UnderwritingRecommendation;
  riskFeaturesJson: Record<string, unknown>;
  memoMarkdown: string;
  aiRunId: string | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface TriggerEvent {
  id: string;
  flightNumber: string;
  departureDate: string;
  actualDelayMinutes: number;
  outcome: TriggerOutcome;
  rawDataJson: Record<string, unknown>;
  source: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface Claim {
  id: string;
  policyId: string;
  triggerEventId: string;
  triggerMet: boolean;
  triggerReason: string;
  payoutAmount: number;
  status: ClaimStatus;
  memoMarkdown: string | null;
  aiRunId: string | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface PayoutIntent {
  id: string;
  claimId: string;
  policyId: string;
  toAddress: string;
  amount: number;
  currency: string;
  status: PayoutStatus;
  txHash: string | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface SettlementEvent {
  id: string;
  payoutIntentId: string;
  txHash: string;
  ledgerIndex: number;
  status: SettlementStatus;
  settledAt: Date | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface ReserveRebalanceIntent {
  id: string;
  poolId: string;
  action: "deploy" | "unwind" | "rebalance";
  quotedNotional: number;
  estimatedCost: number;
  estimatedSlippage: number;
  liquidityWarning: string;
  postActionReserveRatio: number;
  postActionSolvencyBuffer: number;
  rationale: string;
  status: ExecutionStatus;
  expiresAt: Date;
  createdAt: Date;
  updatedAt: Date;
}

export interface ReserveExecution {
  id: string;
  rebalanceIntentId: string;
  executedNotional: number;
  actualCost: number;
  actualSlippage: number;
  status: ExecutionStatus;
  createdAt: Date;
  updatedAt: Date;
}

export interface WalletConnection {
  id: string;
  userId: string;
  address: string;
  providerType: WalletProviderType;
  network: string;
  isActive: boolean;
  createdAt: Date;
  updatedAt: Date;
}

export interface ChainTransaction {
  id: string;
  txHash: string;
  ledgerIndex: number;
  fromAddress: string;
  toAddress: string;
  amount: number;
  currency: string;
  issuer: string | null;
  status: string;
  memo: string | null;
  explorerUrl: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface AiRun {
  id: string;
  type: AiRunType;
  status: AiRunStatus;
  inputJson: Record<string, unknown>;
  outputJson: Record<string, unknown> | null;
  provider: string;
  model: string;
  tokensUsed: number | null;
  durationMs: number | null;
  createdAt: Date;
  updatedAt: Date;
}

export interface AiArtifact {
  id: string;
  aiRunId: string;
  type: string;
  contentMarkdown: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface AuditLog {
  id: string;
  eventType: string;
  entityType: string;
  entityId: string;
  userId: string | null;
  payloadJson: Record<string, unknown>;
  correlationId: string;
  createdAt: Date;
}

export interface ScenarioSnapshot {
  id: string;
  poolId: string;
  severity: ScenarioSeverity;
  expectedLoss: number;
  stressMultiplier: number;
  scenarioDataJson: Record<string, unknown>;
  createdAt: Date;
  updatedAt: Date;
}

export interface ReserveSnapshot {
  id: string;
  poolId: string;
  availableBalance: number;
  lockedBalance: number;
  reserveSufficiency: number;
  timestamp: Date;
  createdAt: Date;
  updatedAt: Date;
}

export interface SolvencySnapshot {
  id: string;
  poolId: string;
  solvencyBuffer: number;
  stressLiabilities: number;
  availableReserves: number;
  timestamp: Date;
  createdAt: Date;
  updatedAt: Date;
}
