import type { IXrplAdapter, XrplPaymentParams, XrplEscrowParams, XrplTransactionResult } from '../interfaces/xrpl-adapter.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class MockXrplAdapter implements IXrplAdapter {
  private connected = false;
  private balances: Map<string, number> = new Map();
  private transactions: XrplTransactionResult[] = [];
  private defaultBalance = 100000;

  async connect(): Promise<void> {
    this.connected = true;
  }

  async disconnect(): Promise<void> {
    this.connected = false;
  }

  isConnected(): boolean {
    return this.connected;
  }

  async getBalance(address: string): Promise<{ available: number; currency: string }> {
    await this.simulateDelay();
    const balance = this.balances.get(address) ?? this.defaultBalance;
    return { available: balance, currency: 'RLUSD' };
  }

  async sendPayment(params: XrplPaymentParams): Promise<XrplTransactionResult> {
    await this.simulateDelay();

    const senderBalance = this.balances.get(params.fromAddress) ?? this.defaultBalance;
    if (senderBalance < params.amount) {
      return {
        txHash: generateId(idPrefixes.chainTx),
        status: 'failed',
        fee: 0.000012,
        timestamp: new Date(),
      };
    }

    this.balances.set(params.fromAddress, senderBalance - params.amount);
    const receiverBalance = this.balances.get(params.toAddress) ?? this.defaultBalance;
    this.balances.set(params.toAddress, receiverBalance + params.amount);

    const result: XrplTransactionResult = {
      txHash: generateId(idPrefixes.chainTx),
      status: 'confirmed',
      fee: 0.000012,
      timestamp: new Date(),
    };

    this.transactions.push(result);
    return result;
  }

  async sendPayout(params: XrplPaymentParams): Promise<XrplTransactionResult> {
    return this.sendPayment(params);
  }

  async createEscrow(_params: XrplEscrowParams): Promise<XrplTransactionResult> {
    await this.simulateDelay();
    const result: XrplTransactionResult = {
      txHash: generateId(idPrefixes.chainTx),
      status: 'confirmed',
      fee: 0.000012,
      timestamp: new Date(),
    };
    this.transactions.push(result);
    return result;
  }

  getTransactions(): XrplTransactionResult[] {
    return [...this.transactions];
  }

  private async simulateDelay(): Promise<void> {
    await new Promise((r) => setTimeout(r, 50));
  }
}
