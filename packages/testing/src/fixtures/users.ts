import { generateId, idPrefixes } from '@actuaryos/types';

export function createTestOrg(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.org),
    name: 'Test Organization',
    ...overrides,
  };
}

export function createTestUser(overrides: Record<string, unknown> = {}) {
  return {
    id: generateId(idPrefixes.user),
    orgId: generateId(idPrefixes.org),
    email: `test-${Date.now()}@actuaryos.dev`,
    name: 'Test User',
    role: 'admin',
    ...overrides,
  };
}
