import { describe, it, expect } from 'vitest';
import { MockLiquidAdapter } from '../src/liquid/mock-liquid-adapter.js';

describe('MockLiquidAdapter', () => {
  const adapter = new MockLiquidAdapter();

  it('returns valid quote', async () => {
    const quote = await adapter.quoteDeployment({
      fromAsset: 'RLUSD',
      toAsset: 'USDC',
      amount: 1000,
    });

    expect(quote.quoteId).toBeTruthy();
    expect(quote.inputAmount).toBe(1000);
    expect(quote.outputAmount).toBeGreaterThan(0);
    expect(quote.slippage).toBeGreaterThanOrEqual(0.001);
    expect(quote.slippage).toBeLessThanOrEqual(0.005);
  });

  it('executes confirmed', async () => {
    const quote = await adapter.quoteDeployment({ fromAsset: 'RLUSD', toAsset: 'XRP', amount: 500 });
    const execution = await adapter.execute(quote.quoteId);
    expect(execution.status).toBe('confirmed');
    expect(execution.executedAmount).toBeGreaterThan(0);
  });

  it('returns market snapshot', async () => {
    const snapshot = await adapter.marketSnapshot('RLUSD');
    expect(snapshot.asset).toBe('RLUSD');
    expect(snapshot.price).toBe(1.0);
    expect(snapshot.volume24h).toBeGreaterThan(0);
  });
});
