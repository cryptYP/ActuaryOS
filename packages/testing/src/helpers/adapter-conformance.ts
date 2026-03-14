import type { IXrplAdapter } from '@actuaryos/adapters';
import type { ILiquidAdapter } from '@actuaryos/adapters';

/**
 * Generic adapter contract tests.
 * These can be run against both real and mock implementations.
 */
export function testXrplAdapterConformance(
  createAdapter: () => IXrplAdapter,
  testRunner: { describe: Function; it: Function; expect: Function; beforeEach: Function },
) {
  const { describe, it, expect, beforeEach } = testRunner;

  describe('IXrplAdapter conformance', () => {
    let adapter: IXrplAdapter;

    beforeEach(async () => {
      adapter = createAdapter();
      await adapter.connect();
    });

    it('connects successfully', () => {
      expect(adapter.isConnected()).toBe(true);
    });

    it('returns a balance', async () => {
      const balance = await adapter.getBalance('rTestAddress');
      expect(balance).toHaveProperty('available');
      expect(balance).toHaveProperty('currency');
      expect(typeof balance.available).toBe('number');
    });

    it('sends a payment', async () => {
      const result = await adapter.sendPayment({
        fromAddress: 'rSender',
        toAddress: 'rReceiver',
        amount: 100,
        currency: 'RLUSD',
      });
      expect(result).toHaveProperty('txHash');
      expect(result).toHaveProperty('status');
      expect(['confirmed', 'pending', 'failed']).toContain(result.status);
    });
  });
}

export function testLiquidAdapterConformance(
  createAdapter: () => ILiquidAdapter,
  testRunner: { describe: Function; it: Function; expect: Function },
) {
  const { describe, it, expect } = testRunner;

  describe('ILiquidAdapter conformance', () => {
    let adapter: ILiquidAdapter;

    it('quotes a deployment', async () => {
      adapter = createAdapter();
      const quote = await adapter.quoteDeployment({
        fromAsset: 'RLUSD',
        toAsset: 'USDC',
        amount: 1000,
      });
      expect(quote).toHaveProperty('quoteId');
      expect(quote).toHaveProperty('outputAmount');
      expect(quote.outputAmount).toBeGreaterThan(0);
    });

    it('returns a market snapshot', async () => {
      adapter = createAdapter();
      const snapshot = await adapter.marketSnapshot('RLUSD');
      expect(snapshot).toHaveProperty('price');
      expect(snapshot.price).toBeGreaterThan(0);
    });
  });
}
