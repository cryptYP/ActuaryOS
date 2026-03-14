/**
 * Deterministic test fixtures for ActuaryOS.
 * All values are realistic but hardcoded for reproducible tests.
 */

import type {
  Pool,
  ReserveAccount,
  PolicyQuote,
  Policy,
  Policyholder,
  TriggerEvent,
  Claim,
  CapitalDeposit,
  User,
  Organization,
  UnderwritingResult,
  ReserveImpact,
  ClaimResult,
  DashboardSummary,
} from '@actuaryos/types';

// ---- Organizations ----

export const testOrg: Organization = {
  id: 'org-001',
  name: 'Parametric Insurance Co',
  slug: 'parametric-co',
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
};

// ---- Users ----

export const operatorUser: User = {
  id: 'user-001',
  email: 'operator@actuaryos.dev',
  name: 'Pool Operator',
  role: 'operator',
  orgId: 'org-001',
  createdAt: '2026-01-01T00:00:00Z',
  updatedAt: '2026-01-01T00:00:00Z',
};

export const policyholderUser: User = {
  id: 'user-002',
  email: 'alice@example.com',
  name: 'Alice Johnson',
  role: 'policyholder',
  orgId: 'org-001',
  createdAt: '2026-01-15T00:00:00Z',
  updatedAt: '2026-01-15T00:00:00Z',
};

// ---- Pools ----

export const testPool: Pool = {
  id: 'pool-001',
  orgId: 'org-001',
  name: 'Flight Delay Coverage Pool',
  slug: 'flight-delay-pool',
  coverageType: 'flight_delay',
  currency: 'RLUSD',
  reserveTargetRatio: 2.0,
  reserveMinimum: 25000,
  maxExposure: 500000,
  payoutRulesJson: {
    triggerType: 'delay_minutes',
    minThreshold: 30,
    maxPayout: 5000,
  },
  underwritingConfigJson: {
    riskLoadFactor: 0.25,
    expenseRatio: 0.08,
    maxConcentration: 0.7,
  },
  status: 'active',
  createdByUserId: 'user-001',
  createdAt: '2026-01-05T00:00:00Z',
  updatedAt: '2026-01-05T00:00:00Z',
};

// ---- Reserve Accounts ----

export const testReserveAccount: ReserveAccount = {
  id: 'reserve-001',
  poolId: 'pool-001',
  availableBalance: 75000,
  lockedBalance: 15000,
  totalDeposited: 90000,
  totalWithdrawn: 0,
  createdAt: '2026-01-05T00:00:00Z',
  updatedAt: '2026-03-01T00:00:00Z',
};

// ---- Capital Deposits ----

export const testDeposit: CapitalDeposit = {
  id: 'deposit-001',
  poolId: 'pool-001',
  userId: 'user-001',
  amount: 25000,
  currency: 'RLUSD',
  txHash: 'MOCK_TX_001',
  status: 'confirmed',
  createdAt: '2026-01-10T00:00:00Z',
  updatedAt: '2026-01-10T00:00:00Z',
};

// ---- Policyholders ----

export const testPolicyholder: Policyholder = {
  id: 'ph-001',
  userId: 'user-002',
  walletAddress: 'rDemoWallet123456789',
  name: 'Alice Johnson',
  email: 'alice@example.com',
  createdAt: '2026-01-15T00:00:00Z',
  updatedAt: '2026-01-15T00:00:00Z',
};

// ---- Policy Quotes ----

export const testQuote: PolicyQuote = {
  id: 'quote-001',
  poolId: 'pool-001',
  coverageType: 'flight_delay',
  flightNumber: 'UA100',
  airline: 'UA',
  origin: 'JFK',
  destination: 'LAX',
  departureDate: '2026-04-15',
  triggerThresholdMinutes: 30,
  requestedPayout: 500,
  probabilityOfTrigger: 0.22,
  expectedLoss: 110,
  riskLoad: 27.5,
  expenseLoad: 8.8,
  bufferLoad: 0,
  premium: 146.3,
  recommendation: 'approve',
  confidenceBand: 'medium',
  reserveImpact: {
    newExpectedOutstandingLiabilities: 15110,
    reserveSufficiencyBefore: 5.0,
    reserveSufficiencyAfter: 4.97,
    solvencyBufferBefore: 60000,
    solvencyBufferAfter: 59890,
  },
  drivers: ['Historical delay rate: 22%', 'Seasonal factor: 1.0x'],
  warnings: [],
  memoMarkdown: '## Underwriting Assessment\n\nLow risk policy with adequate reserves.',
  status: 'accepted',
  expiresAt: '2026-03-15T00:00:00Z',
  createdAt: '2026-03-14T10:00:00Z',
  updatedAt: '2026-03-14T10:05:00Z',
};

// ---- Policies ----

export const testPolicy: Policy = {
  id: 'policy-001',
  quoteId: 'quote-001',
  poolId: 'pool-001',
  policyholderId: 'ph-001',
  flightNumber: 'UA100',
  airline: 'UA',
  origin: 'JFK',
  destination: 'LAX',
  departureDate: '2026-04-15',
  triggerThresholdMinutes: 30,
  payoutAmount: 500,
  premiumPaid: 146.3,
  status: 'active',
  premiumTxHash: 'MOCK_TX_002',
  createdAt: '2026-03-14T10:10:00Z',
  updatedAt: '2026-03-14T10:10:00Z',
};

// ---- Trigger Events ----

export const testTriggerDelayed: TriggerEvent = {
  id: 'trigger-001',
  flightNumber: 'UA100',
  departureDate: '2026-04-15',
  actualDelayMinutes: 47,
  outcome: 'triggered',
  rawDataJson: { source: 'simulation', type: 'delay', minutes: 47 },
  source: 'simulation',
  createdAt: '2026-04-15T18:00:00Z',
  updatedAt: '2026-04-15T18:00:00Z',
};

export const testTriggerOnTime: TriggerEvent = {
  id: 'trigger-002',
  flightNumber: 'DL200',
  departureDate: '2026-04-15',
  actualDelayMinutes: 5,
  outcome: 'not_triggered',
  rawDataJson: { source: 'simulation', type: 'on_time', minutes: 5 },
  source: 'simulation',
  createdAt: '2026-04-15T20:00:00Z',
  updatedAt: '2026-04-15T20:00:00Z',
};

// ---- Claims ----

export const testClaimApproved: Claim = {
  id: 'claim-001',
  policyId: 'policy-001',
  triggerEventId: 'trigger-001',
  triggerMet: true,
  triggerReason: 'Flight UA100 delayed 47 minutes, exceeding 30-minute threshold',
  payoutAmount: 500,
  status: 'approved',
  memoMarkdown: '## Claims Decision\n\nTrigger threshold met. Payout authorized.',
  aiRunId: null,
  createdAt: '2026-04-15T18:05:00Z',
  updatedAt: '2026-04-15T18:05:00Z',
};

// ---- Underwriting Result ----

export const testUnderwritingResult: UnderwritingResult = {
  quoteId: 'quote-001',
  coverageType: 'flight_delay',
  probabilityOfTrigger: 0.22,
  expectedPayout: 500,
  expectedLoss: 110,
  riskLoad: 27.5,
  expenseLoad: 8.8,
  bufferLoad: 0,
  premium: 146.3,
  reserveImpact: {
    newExpectedOutstandingLiabilities: 15110,
    reserveSufficiencyBefore: 5.0,
    reserveSufficiencyAfter: 4.97,
    solvencyBufferBefore: 60000,
    solvencyBufferAfter: 59890,
  },
  recommendation: 'approve',
  confidenceBand: 'medium',
  drivers: ['Historical delay rate: 22%', 'Seasonal factor: 1.0x'],
  warnings: [],
  memoMarkdown: '## Underwriting Assessment\n\nLow risk policy with adequate reserves.',
};

// ---- Claim Result ----

export const testClaimResult: ClaimResult = {
  claimId: 'claim-001',
  policyId: 'policy-001',
  triggerMet: true,
  triggerReason: 'Flight UA100 delayed 47 minutes, exceeding 30-minute threshold',
  payoutAmount: 500,
  claimStatus: 'approved',
  memoMarkdown: '## Claims Decision\n\nTrigger threshold met. Payout authorized.',
  settlementIntentId: null,
};

// ---- Reserve Impact ----

export const testReserveImpact: ReserveImpact = {
  newExpectedOutstandingLiabilities: 15110,
  reserveSufficiencyBefore: 5.0,
  reserveSufficiencyAfter: 4.97,
  solvencyBufferBefore: 60000,
  solvencyBufferAfter: 59890,
};

// ---- Dashboard Summary ----

export const testDashboardSummary: DashboardSummary = {
  totalReserves: 90000,
  totalLiabilities: 15000,
  reserveSufficiencyRatio: 5.0,
  solvencyBuffer: 60000,
  lossRatio: 0.034,
  activePolicies: 2,
  totalPremiumEarned: 292.6,
  totalClaimsPaid: 500,
  recentEvents: [
    { id: 'evt-1', type: 'policy.issued', entityType: 'policy', entityId: 'policy-001', timestamp: '2026-03-14T10:10:00Z' },
    { id: 'evt-2', type: 'claim.approved', entityType: 'claim', entityId: 'claim-001', timestamp: '2026-04-15T18:05:00Z' },
  ],
};
