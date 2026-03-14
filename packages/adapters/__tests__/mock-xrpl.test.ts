import { describe, it, expect, beforeEach } from 'vitest';
import { MockXrplAdapter } from '../src/xrpl/mock-xrpl-adapter.js';

describe('MockXrplAdapter', () => {
  let adapter: MockXrplAdapter;

  beforeEach(async () => {
    adapter = new MockXrplAdapter();
    await adapter.connect();
  });

  it('connects and disconnects', async () => {
    expect(adapter.isConnected()).toBe(true);
    await adapter.disconnect();
    expect(adapter.isConnected()).toBe(false);
  });

  it('returns default balance', async () => {
    const balance = await adapter.getBalance('rTestAddress1');
    expect(balance.available).toBe(100000);
    expect(balance.currency).toBe('RLUSD');
  });

  it('processes payment correctly', async () => {
    const result = await adapter.sendPayment({
      fromAddress: 'rSender',
      toAddress: 'rReceiver',
      amount: 500,
      currency: 'RLUSD',
    });

    expect(result.status).toBe('confirmed');
    expect(result.txHash).toBeTruthy();

    const senderBalance = await adapter.getBalance('rSender');
    expect(senderBalance.available).toBe(99500);

    const receiverBalance = await adapter.getBalance('rReceiver');
    expect(receiverBalance.available).toBe(100500);
  });

  it('tracks multiple transactions', async () => {
    await adapter.sendPayment({ fromAddress: 'rA', toAddress: 'rB', amount: 100, currency: 'RLUSD' });
    await adapter.sendPayment({ fromAddress: 'rA', toAddress: 'rC', amount: 200, currency: 'RLUSD' });
    expect(adapter.getTransactions()).toHaveLength(2);
  });
});
