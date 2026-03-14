import { describe, it, expect, beforeEach } from 'vitest';
import { MockXrplAdapter } from '../src/xrpl/mock-xrpl-adapter.js';
import { MockLiquidAdapter } from '../src/liquid/mock-liquid-adapter.js';
import { MockFlightDataAdapter } from '../src/flight-data/mock-flight-data.js';

describe('MockXrplAdapter - Error Handling', () => {
  let adapter: MockXrplAdapter;

  beforeEach(async () => {
    adapter = new MockXrplAdapter();
    await adapter.connect();
  });

  it('fails payment when insufficient balance', async () => {
    // First drain the account
    await adapter.sendPayment({
      fromAddress: 'rPoor',
      toAddress: 'rRich',
      amount: 100000,
      currency: 'RLUSD',
    });

    // Try to send more than remaining
    const result = await adapter.sendPayment({
      fromAddress: 'rPoor',
      toAddress: 'rRich',
      amount: 1,
      currency: 'RLUSD',
    });
    expect(result.status).toBe('failed');
  });

  it('handles zero amount payment', async () => {
    const result = await adapter.sendPayment({
      fromAddress: 'rA',
      toAddress: 'rB',
      amount: 0,
      currency: 'RLUSD',
    });
    // Zero amount should succeed (deduct 0)
    expect(result.status).toBe('confirmed');
  });

  it('handles payment to self', async () => {
    const result = await adapter.sendPayment({
      fromAddress: 'rSelf',
      toAddress: 'rSelf',
      amount: 100,
      currency: 'RLUSD',
    });
    expect(result.status).toBe('confirmed');
    const balance = await adapter.getBalance('rSelf');
    expect(balance.available).toBe(100000); // Should be unchanged
  });

  it('reports disconnected state after disconnect', async () => {
    await adapter.disconnect();
    expect(adapter.isConnected()).toBe(false);
  });

  it('can reconnect after disconnect', async () => {
    await adapter.disconnect();
    await adapter.connect();
    expect(adapter.isConnected()).toBe(true);
  });

  it('escrow returns confirmed', async () => {
    const result = await adapter.createEscrow({
      fromAddress: 'rA',
      toAddress: 'rB',
      amount: 100,
      currency: 'RLUSD',
    });
    expect(result.status).toBe('confirmed');
    expect(result.txHash).toBeTruthy();
  });

  it('large payment updates balances correctly', async () => {
    await adapter.sendPayment({
      fromAddress: 'rA',
      toAddress: 'rB',
      amount: 50000,
      currency: 'RLUSD',
    });
    const balanceA = await adapter.getBalance('rA');
    const balanceB = await adapter.getBalance('rB');
    expect(balanceA.available).toBe(50000);
    expect(balanceB.available).toBe(150000);
  });
});

describe('MockLiquidAdapter - Error Handling', () => {
  const adapter = new MockLiquidAdapter();

  it('handles unknown asset pair with default rate', async () => {
    const quote = await adapter.quoteDeployment({
      fromAsset: 'BTC',
      toAsset: 'ETH',
      amount: 1,
    });
    expect(quote.exchangeRate).toBeLessThanOrEqual(1);
    expect(quote.outputAmount).toBeGreaterThan(0);
  });

  it('execute returns data even for unknown quoteId', async () => {
    const result = await adapter.execute('nonexistent-quote');
    expect(result.status).toBe('confirmed');
    expect(result.executedAmount).toBe(0); // No quote found
  });

  it('unwind reverses asset pair', async () => {
    const quote = await adapter.unwind({
      fromAsset: 'RLUSD',
      toAsset: 'USDC',
      amount: 1000,
    });
    // Unwind should reverse the pair (USDC->RLUSD internally)
    expect(quote.inputAmount).toBe(1000);
    expect(quote.outputAmount).toBeGreaterThan(0);
  });

  it('handles zero amount quote', async () => {
    const quote = await adapter.quoteDeployment({
      fromAsset: 'RLUSD',
      toAsset: 'USDC',
      amount: 0,
    });
    expect(quote.outputAmount).toBe(0);
  });

  it('handles very large amount', async () => {
    const quote = await adapter.quoteDeployment({
      fromAsset: 'RLUSD',
      toAsset: 'USDC',
      amount: 1000000000,
    });
    expect(quote.outputAmount).toBeGreaterThan(0);
  });

  it('returns different quote IDs', async () => {
    const q1 = await adapter.quoteDeployment({ fromAsset: 'RLUSD', toAsset: 'USDC', amount: 100 });
    const q2 = await adapter.quoteDeployment({ fromAsset: 'RLUSD', toAsset: 'USDC', amount: 100 });
    expect(q1.quoteId).not.toBe(q2.quoteId);
  });

  it('market snapshot returns default for unknown asset', async () => {
    const snapshot = await adapter.marketSnapshot('UNKNOWN');
    expect(snapshot.price).toBe(1.0);
    expect(snapshot.asset).toBe('UNKNOWN');
  });
});

describe('MockFlightDataAdapter - Error Handling', () => {
  const adapter = new MockFlightDataAdapter();

  it('handles empty flight number', async () => {
    const status = await adapter.getFlightStatus('', '2026-04-15');
    expect(status.flightNumber).toBe('');
  });

  it('handles invalid date gracefully', async () => {
    const status = await adapter.getFlightStatus('AA100', 'invalid-date');
    expect(status).toBeDefined();
    expect(status.flightNumber).toBe('AA100');
  });

  it('delay probability stays in [0, 1] for any input', async () => {
    const testCases = [
      { route: '', airline: '', season: '' },
      { route: 'JFK-LAX', airline: 'AA', season: 'winter' },
      { route: 'UNKNOWN', airline: 'ZZ', season: 'summer' },
    ];
    for (const tc of testCases) {
      const prob = await adapter.getDelayProbability(tc.route, tc.airline, tc.season);
      expect(prob).toBeGreaterThanOrEqual(0);
      expect(prob).toBeLessThanOrEqual(1);
    }
  });

  it('returns valid status for any flight query', async () => {
    // Run multiple times since delay is random, check that all statuses are valid
    for (let i = 0; i < 10; i++) {
      const status = await adapter.getFlightStatus('DL500', '2026-04-15');
      expect(['on_time', 'delayed', 'cancelled', 'unknown']).toContain(status.status);
      expect(status.delayMinutes).toBeGreaterThanOrEqual(0);
    }
  });
});
