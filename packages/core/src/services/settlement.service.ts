import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, PayoutStatus, SettlementStatus } from '@actuaryos/types';

export class SettlementService {
  constructor(private ctx: ServiceContext) {}

  async executeSettlement(payoutId: string, userId?: string) {
    const payout = await this.ctx.repos.claims.findPayoutById(payoutId);
    if (!payout) throw new Error(`Payout ${payoutId} not found`);
    if (payout.status !== PayoutStatus.PENDING) throw new Error(`Payout ${payoutId} is not pending`);

    // Update payout to submitted
    await this.ctx.repos.claims.updatePayout(payoutId, { status: PayoutStatus.SUBMITTED });

    // Look up pool reserve wallet address
    const walletConnections = await this.ctx.repos.wallet.findByUserId(payout.poolId);
    const reserveWallet = walletConnections.find((w) => w.isActive);
    if (!reserveWallet) {
      throw new Error(`No reserve wallet configured for pool ${payout.poolId}`);
    }
    const reserveAddress = reserveWallet.address;

    // Execute XRPL payout
    const txResult = await this.ctx.adapters.xrpl.sendPayout({
      fromAddress: reserveAddress,
      toAddress: payout.recipientAddress,
      amount: payout.amount,
      currency: 'RLUSD',
      memo: `Payout for claim ${payout.claimId}`,
    });

    // Record chain transaction
    const chainTxId = generateId(idPrefixes.chainTx);
    await this.ctx.repos.wallet.createChainTx({
      id: chainTxId,
      txHash: txResult.txHash,
      txType: 'payout',
      fromAddress: reserveAddress,
      toAddress: payout.recipientAddress,
      amount: payout.amount,
      currency: 'RLUSD',
      network: 'xrpl-testnet',
      status: txResult.status,
      confirmedAt: txResult.status === 'confirmed' ? new Date() : undefined,
    });

    // Create settlement event
    const settlementId = generateId(idPrefixes.settlement);
    await this.ctx.repos.claims.createSettlement({
      id: settlementId,
      payoutId,
      status: txResult.status === 'confirmed' ? SettlementStatus.CONFIRMED : SettlementStatus.PENDING,
      settledAmount: payout.amount,
      chainTxHash: txResult.txHash,
      settledAt: txResult.status === 'confirmed' ? new Date() : undefined,
    });

    // Update payout status
    const finalStatus = txResult.status === 'confirmed' ? PayoutStatus.CONFIRMED : PayoutStatus.SUBMITTED;
    await this.ctx.repos.claims.updatePayout(payoutId, {
      status: finalStatus,
      chainTxId,
    });

    // Release locked reserves
    if (txResult.status === 'confirmed') {
      await this.ctx.repos.reserve.releaseReserve(payout.poolId, payout.amount);
    }

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'SETTLEMENT_COMPLETED',
      entityType: 'SettlementEvent',
      entityId: settlementId,
      userId,
      metadata: { amount: payout.amount, txHash: txResult.txHash, status: txResult.status },
    });

    return { settlementId, txHash: txResult.txHash, status: txResult.status };
  }
}
