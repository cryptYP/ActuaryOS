import { generateId, idPrefixes } from '@actuaryos/types';

export function createTestQuote(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.quote),
    poolId: generateId(idPrefixes.pool),
    coverageType: 'FLIGHT_DELAY',
    status: 'APPROVED',
    coverageAmount: 500,
    inputData: {
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
      date: '2026-04-15',
    },
    extractedFeatures: {
      airline: 'AA',
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
      route: 'JFK-LAX',
      season: 'spring',
    },
    delayProbability: 0.22,
    concentrationScore: 0.05,
    expectedLoss: 110,
    riskLoad: 22,
    premium: 152,
    recommendation: 'APPROVED',
    ...overrides,
  };
}

export function createTestPolicy(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.policy),
    quoteId: generateId(idPrefixes.quote),
    poolId: generateId(idPrefixes.pool),
    policyholderId: generateId(idPrefixes.policyholder),
    coverageType: 'FLIGHT_DELAY',
    status: 'ACTIVE',
    premium: 152,
    coverageAmount: 500,
    lockedReserve: 500,
    startDate: new Date('2026-04-01'),
    endDate: new Date('2026-04-30'),
    policyData: {
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
      delayThresholdMinutes: 60,
    },
    ...overrides,
  };
}

export function createTestPolicyholder(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.policyholder),
    name: 'Test Policyholder',
    email: 'test@example.com',
    walletAddress: 'rTestWalletAddress',
    ...overrides,
  };
}
