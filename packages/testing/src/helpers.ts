/**
 * Test helpers for ActuaryOS.
 * Provides mock service context and utility functions for tests.
 */

import type { ServiceContext } from '@actuaryos/types';
import { testPool, testReserveAccount, testPolicy, testQuote, testClaimApproved } from './fixtures';

/**
 * Creates a minimal mock ServiceContext for unit/integration tests.
 * Uses in-memory maps instead of real DB.
 */
export function createMockContext(): ServiceContext & { _stores: Record<string, Map<string, unknown>> } {
  const stores: Record<string, Map<string, unknown>> = {
    pools: new Map([[testPool.id, { ...testPool }]]),
    reserveAccounts: new Map([[testReserveAccount.id, { ...testReserveAccount }]]),
    policies: new Map([[testPolicy.id, { ...testPolicy }]]),
    quotes: new Map([[testQuote.id, { ...testQuote }]]),
    claims: new Map([[testClaimApproved.id, { ...testClaimApproved }]]),
    auditLogs: new Map(),
    chainTransactions: new Map(),
  };

  const eventLog: Array<{ type: string; payload: unknown }> = [];

  return {
    db: null as any, // Tests using this helper don't hit real DB
    adapters: {
      xrpl: () => ({
        createPaymentIntent: async (p: any) => ({ intentId: `intent-${Date.now()}`, status: 'ready' as const, params: p, createdAt: new Date().toISOString() }),
        sendPayment: async () => ({ txHash: `MOCK_TX_${Date.now()}`, ledgerIndex: 100, from: '', to: '', amount: '0', currency: 'RLUSD', status: 'validated', timestamp: new Date().toISOString(), explorerUrl: '' }),
        createPayoutIntent: async (p: any) => ({ intentId: `payout-${Date.now()}`, status: 'ready' as const, params: p, createdAt: new Date().toISOString() }),
        executePayout: async () => ({ txHash: `MOCK_TX_${Date.now()}`, ledgerIndex: 101, from: '', to: '', amount: '0', currency: 'RLUSD', status: 'validated', timestamp: new Date().toISOString(), explorerUrl: '' }),
        createEscrow: async () => ({ escrowId: `escrow-${Date.now()}`, txHash: `MOCK_TX_${Date.now()}`, status: 'created' as const }),
        releaseEscrow: async () => ({ txHash: `MOCK_TX_${Date.now()}`, ledgerIndex: 102, from: '', to: '', amount: '0', currency: 'RLUSD', status: 'validated', timestamp: new Date().toISOString(), explorerUrl: '' }),
        getTransactionStatus: async (txHash: string) => ({ txHash, status: 'validated' as const, ledgerIndex: 100 }),
        getAccountInfo: async (address: string) => ({ address, balance: '10000000000', sequence: 1, ownerCount: 0 }),
        getAccountTransactions: async () => [],
        connect: async () => {},
        disconnect: async () => {},
        isConnected: () => true,
        getNetwork: () => 'testnet' as const,
      }),
      liquid: () => ({
        quoteReserveDeployment: async (p: any) => ({
          quoteId: `lq-${Date.now()}`, poolId: p.poolId, action: 'deploy' as const,
          availableCapital: 75000, requiredReserveFloor: 25000, surplusCapital: 50000,
          quotedNotional: p.notional, estimatedCost: p.notional * 0.002, estimatedSlippage: p.notional * 0.001,
          liquidityWarning: p.notional > 50000, postActionReserveRatio: 1.8, postActionSolvencyBuffer: 45000,
          rationale: 'Deployment within safe parameters', expiresAt: new Date(Date.now() + 300000).toISOString(),
        }),
        executeReserveDeployment: async (quoteId: string) => ({
          executionId: `exec-${Date.now()}`, quoteId, status: 'completed' as const,
          executedNotional: 10000, actualCost: 20, actualSlippage: 10, timestamp: new Date().toISOString(),
        }),
        quoteReserveUnwind: async (p: any) => ({
          quoteId: `lq-${Date.now()}`, poolId: p.poolId, action: 'unwind' as const,
          availableCapital: 65000, requiredReserveFloor: 25000, surplusCapital: 40000,
          quotedNotional: p.notional, estimatedCost: p.notional * 0.003, estimatedSlippage: p.notional * 0.0015,
          liquidityWarning: false, postActionReserveRatio: 2.2, postActionSolvencyBuffer: 55000,
          rationale: 'Unwind within safe parameters', expiresAt: new Date(Date.now() + 300000).toISOString(),
        }),
        executeReserveUnwind: async (quoteId: string) => ({
          executionId: `exec-${Date.now()}`, quoteId, status: 'completed' as const,
          executedNotional: 10000, actualCost: 30, actualSlippage: 15, timestamp: new Date().toISOString(),
        }),
        getExecutionStatus: async (executionId: string) => ({
          executionId, quoteId: 'lq-1', status: 'completed' as const,
          executedNotional: 10000, actualCost: 20, actualSlippage: 10, timestamp: new Date().toISOString(),
        }),
        getMarketSnapshot: async () => ({
          timestamp: new Date().toISOString(),
          totalLiquidity: 1000000,
          availableStrategies: [
            { name: 'Conservative', apy: 0.035, risk: 'low' as const, capacity: 500000 },
            { name: 'Balanced', apy: 0.062, risk: 'medium' as const, capacity: 200000 },
            { name: 'Aggressive', apy: 0.118, risk: 'high' as const, capacity: 75000 },
          ],
        }),
      }),
      flightData: () => ({
        getFlightStatus: async (fn: string) => ({
          flightNumber: fn, airline: fn.substring(0, 2), origin: 'JFK', destination: 'LAX',
          scheduledDeparture: '2026-04-15T08:00:00Z', actualDeparture: '2026-04-15T08:47:00Z',
          delayMinutes: 47, status: 'delayed' as const,
        }),
        getHistoricalDelayRate: async (airline: string, route: string) => ({
          airline, route, averageDelayMinutes: 22, delayRate: 0.22, cancellationRate: 0.03,
          sampleSize: 15000, seasonalFactors: { '0': 1.1, '1': 1.05, '5': 1.1, '6': 1.15, '7': 1.1, '11': 1.3 },
        }),
        getWeatherRisk: async (airport: string) => ({
          airport, date: '2026-04-15', riskScore: 0.15, factors: ['Normal conditions'],
        }),
      }),
      gemini: () => ({
        name: 'gemini-mock',
        generateStructured: async <T>(_p: string, _s: any): Promise<T> => ({} as T),
        generateText: async () => 'Mock Gemini response',
        generateMemo: async () => '## AI Analysis\n\nMock memo content.',
      }),
      anthropic: () => ({
        name: 'anthropic-mock',
        generateStructured: async <T>(_p: string, _s: any): Promise<T> => ({} as T),
        generateText: async () => 'Mock Anthropic response',
        generateMemo: async () => '## Underwriting Assessment\n\nMock underwriting memo with rationale.',
      }),
      eventBus: () => ({
        emit: (event: any) => { eventLog.push(event); },
        on: () => {},
        off: () => {},
      }),
    } as any,
    eventBus: {
      emit: (event: any) => { eventLog.push(event); },
      on: () => {},
      off: () => {},
    },
    _stores: stores,
  } as any;
}

/**
 * Generate a unique ID for test entities.
 */
export function testId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).substring(2, 8)}`;
}

/**
 * Assert that an object has all expected keys.
 */
export function expectShape(obj: Record<string, unknown>, keys: string[]): void {
  for (const key of keys) {
    if (!(key in obj)) {
      throw new Error(`Missing key: ${key}`);
    }
  }
}

/**
 * Wait for a specified number of milliseconds.
 */
export function wait(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}
