import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';

async function getPoolReserveAddress(ctx: ServiceContext, poolId: string): Promise<string> {
  const walletConnections = await ctx.repos.wallet.findByUserId(poolId);
  const connection = walletConnections.find((w) => w.isActive);
  if (!connection) {
    throw new Error(`No reserve wallet configured for pool ${poolId}`);
  }
  return connection.address;
}

export class XrplService {
  constructor(private ctx: ServiceContext) {}

  async sendPayment(data: {
    poolId: string;
    amount: number;
    currency: string;
    fromAddress: string;
    toAddress?: string;
  }, userId?: string) {
    if (!data.toAddress) {
      throw new Error('toAddress is required for sendPayment');
    }
    const toAddress = data.toAddress;

    const result = await this.ctx.adapters.xrpl.sendPayment({
      fromAddress: data.fromAddress,
      toAddress,
      amount: data.amount,
      currency: data.currency,
    });

    const chainTxId = generateId(idPrefixes.chainTx);
    await this.ctx.repos.wallet.createChainTx({
      id: chainTxId,
      txHash: result.txHash,
      txType: 'payment',
      fromAddress: data.fromAddress,
      toAddress,
      amount: data.amount,
      currency: data.currency,
      network: 'xrpl-testnet',
      status: result.status,
      confirmedAt: result.status === 'confirmed' ? new Date() : undefined,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'DEPOSIT_RECEIVED',
      entityType: 'ChainTransaction',
      entityId: chainTxId,
      userId,
      metadata: { amount: data.amount, txHash: result.txHash },
    });

    return { chainTxId, txHash: result.txHash, status: result.status };
  }

  async sendPayout(payoutId: string, userId?: string) {
    const payout = await this.ctx.repos.claims.findPayoutById(payoutId);
    if (!payout) throw new Error(`Payout ${payoutId} not found`);

    const reserveAddress = await getPoolReserveAddress(this.ctx, payout.poolId);

    const result = await this.ctx.adapters.xrpl.sendPayout({
      fromAddress: reserveAddress,
      toAddress: payout.recipientAddress,
      amount: payout.amount,
      currency: 'RLUSD',
    });

    const chainTxId = generateId(idPrefixes.chainTx);
    await this.ctx.repos.wallet.createChainTx({
      id: chainTxId,
      txHash: result.txHash,
      txType: 'payout',
      fromAddress: reserveAddress,
      toAddress: payout.recipientAddress,
      amount: payout.amount,
      currency: 'RLUSD',
      network: 'xrpl-testnet',
      status: result.status,
      confirmedAt: result.status === 'confirmed' ? new Date() : undefined,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'PAYOUT_SUBMITTED',
      entityType: 'PayoutIntent',
      entityId: payoutId,
      userId,
      metadata: { amount: payout.amount, txHash: result.txHash },
    });

    return { chainTxId, txHash: result.txHash, status: result.status };
  }

  async mockWebhook(txHash: string) {
    const tx = await this.ctx.repos.wallet.findChainTxByHash(txHash);
    if (tx) {
      await this.ctx.repos.wallet.updateChainTx(tx.id, {
        status: 'confirmed',
        confirmedAt: new Date(),
      });
    }
    return { txHash, status: 'confirmed' };
  }
}
