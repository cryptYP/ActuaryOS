import { generateId, idPrefixes } from '@actuaryos/types';

export function createTestTrigger(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.trigger),
    poolId: generateId(idPrefixes.pool),
    eventType: 'FLIGHT_DELAY',
    eventData: {
      flightNumber: 'AA100',
      delayMinutes: 90,
      date: '2026-04-15',
    },
    outcome: 'TRIGGERED',
    affectedPolicies: [],
    source: 'simulated',
    ...overrides,
  };
}

export function createTestClaim(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.claim),
    policyId: generateId(idPrefixes.policy),
    poolId: generateId(idPrefixes.pool),
    triggerId: generateId(idPrefixes.trigger),
    status: 'APPROVED',
    claimAmount: 500,
    approvedAmount: 500,
    rationale: 'Flight delayed by 90 minutes, exceeding 60-minute threshold.',
    ...overrides,
  };
}
