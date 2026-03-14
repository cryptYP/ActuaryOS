import { Client, Wallet, type Payment } from 'xrpl';
import type { IXrplAdapter, XrplPaymentParams, XrplEscrowParams, XrplTransactionResult } from '../interfaces/xrpl-adapter.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class XrplAdapter implements IXrplAdapter {
  private client: Client;
  private wallet: Wallet | null = null;
  private walletSeed: string;

  constructor(rpcUrl: string, walletSeed: string) {
    this.client = new Client(rpcUrl);
    this.walletSeed = walletSeed;
  }

  async connect(): Promise<void> {
    if (!this.client.isConnected()) {
      await this.client.connect();
    }
    if (this.walletSeed) {
      this.wallet = Wallet.fromSeed(this.walletSeed);
    }
  }

  async disconnect(): Promise<void> {
    if (this.client.isConnected()) {
      await this.client.disconnect();
    }
  }

  isConnected(): boolean {
    return this.client.isConnected();
  }

  async getBalance(address: string): Promise<{ available: number; currency: string }> {
    const balances = await this.client.getBalances(address);
    const xrp = balances.find((b) => b.currency === 'XRP');
    return {
      available: xrp ? parseFloat(xrp.value) : 0,
      currency: 'XRP',
    };
  }

  async sendPayment(params: XrplPaymentParams): Promise<XrplTransactionResult> {
    if (!this.wallet) throw new Error('Wallet not initialized. Call connect() first.');

    const payment: Payment = {
      TransactionType: 'Payment',
      Account: params.fromAddress || this.wallet.address,
      Destination: params.toAddress,
      Amount: String(Math.round(params.amount * 1_000_000)),
    };

    const prepared = await this.client.autofill(payment);
    const signed = this.wallet.sign(prepared);
    const result = await this.client.submitAndWait(signed.tx_blob);

    return {
      txHash: typeof result.result.hash === 'string' ? result.result.hash : signed.hash,
      status: result.result.meta && typeof result.result.meta === 'object' && 'TransactionResult' in result.result.meta
        ? (result.result.meta as { TransactionResult: string }).TransactionResult === 'tesSUCCESS' ? 'confirmed' : 'failed'
        : 'pending',
      fee: prepared.Fee ? parseInt(prepared.Fee) / 1_000_000 : 0.000012,
      timestamp: new Date(),
    };
  }

  async sendPayout(params: XrplPaymentParams): Promise<XrplTransactionResult> {
    return this.sendPayment(params);
  }

  async createEscrow(_params: XrplEscrowParams): Promise<XrplTransactionResult> {
    // Escrow creation not yet implemented - returns mock result
    console.warn('XRPL escrow creation not yet implemented, returning mock result');
    return {
      txHash: `mock_escrow_${generateId(idPrefixes.chainTx)}`,
      status: 'pending',
      fee: 0.000012,
      timestamp: new Date(),
    };
  }
}
