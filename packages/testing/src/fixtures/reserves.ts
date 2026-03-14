import { generateId, idPrefixes } from '@actuaryos/types';

export function createTestReserve(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.reserve),
    poolId: generateId(idPrefixes.pool),
    totalDeposits: 50000,
    lockedAmount: 5000,
    availableAmount: 45000,
    outstandingLiabilities: 5000,
    ...overrides,
  };
}

export function createTestDeposit(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.deposit),
    poolId: generateId(idPrefixes.pool),
    reserveId: generateId(idPrefixes.reserve),
    amount: 10000,
    depositorId: generateId(idPrefixes.user),
    ...overrides,
  };
}
