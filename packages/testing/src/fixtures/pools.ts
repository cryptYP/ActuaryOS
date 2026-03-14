import { generateId, idPrefixes } from '@actuaryos/types';

export function createTestPool(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.pool),
    orgId: generateId(idPrefixes.org),
    name: 'Test Flight Delay Pool',
    description: 'Test pool for flight delay insurance',
    coverageType: 'FLIGHT_DELAY',
    status: 'ACTIVE',
    maxCoverage: 100000,
    riskLoadPercent: 20,
    expenseLoadPercent: 10,
    bufferLoadPercent: 5,
    ...overrides,
  };
}
