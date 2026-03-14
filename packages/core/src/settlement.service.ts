// ---------------------------------------------------------------------------
// SettlementService — on-chain settlement via XRPL
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  chainTransactionRepo,
  settlementEvents,
  type SettlementEventInsert,
} from '@actuaryos/data';
import { xrplTxRecorded } from '@actuaryos/types';
import type { SettlementEvent, ChainTransaction } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { AdapterError } from './errors';

export const SettlementService = {
  /**
   * Settle a payout on-chain via XRPL adapter.
   * Records the chain transaction and settlement event in DB.
   */
  async settleOnChain(
    ctx: ServiceContext,
    params: {
      payoutIntentId: string;
      toAddress: string;
      amount: number;
      currency: string;
    },
  ): Promise<SettlementEvent> {
    // 1. Create XRPL payout intent via adapter
    let xrplResult;
    try {
      xrplResult = await ctx.adapters.xrpl.createPayoutIntent({
        claimId: params.payoutIntentId,
        toAddress: params.toAddress,
        amount: params.amount,
        currency: params.currency,
      });
    } catch (e) {
      throw new AdapterError('XRPL', `Failed to create payout intent: ${(e as Error).message}`);
    }

    // 2. Execute payout via adapter
    let executionResult;
    try {
      executionResult = await ctx.adapters.xrpl.executePayout(xrplResult.payoutIntentId);
    } catch (e) {
      throw new AdapterError('XRPL', `Failed to execute payout: ${(e as Error).message}`);
    }

    // 3. Record chain transaction in DB
    const chainTx = await chainTransactionRepo.create(ctx.db, {
      id: randomUUID(),
      txHash: executionResult.txHash,
      ledgerIndex: executionResult.ledgerIndex,
      fromAddress: 'pool-reserve',
      toAddress: params.toAddress,
      amount: String(params.amount),
      currency: params.currency,
      issuer: null,
      status: executionResult.status,
      memo: `Payout for intent ${params.payoutIntentId}`,
      explorerUrl: executionResult.explorerUrl,
      timestamp: new Date(),
    });

    // 4. Insert settlement event
    const settlementId = randomUUID();
    const [settlementRow] = await ctx.db
      .insert(settlementEvents)
      .values({
        id: settlementId,
        payoutIntentId: params.payoutIntentId,
        txHash: executionResult.txHash,
        ledgerIndex: executionResult.ledgerIndex,
        status: 'settled',
        settledAt: new Date(),
      } satisfies SettlementEventInsert)
      .returning();

    // 5. Emit xrpl.tx.recorded event
    const domainChainTx: ChainTransaction = {
      id: chainTx.id as string,
      txHash: chainTx.txHash as string,
      ledgerIndex: Number(chainTx.ledgerIndex),
      fromAddress: chainTx.fromAddress as string,
      toAddress: chainTx.toAddress as string,
      amount: Number(chainTx.amount),
      currency: chainTx.currency as string,
      issuer: (chainTx.issuer as string) ?? null,
      status: chainTx.status as string,
      memo: (chainTx.memo as string) ?? null,
      explorerUrl: chainTx.explorerUrl as string,
      createdAt: chainTx.createdAt as Date,
      updatedAt: chainTx.updatedAt as Date,
    };
    await ctx.eventBus.emit(xrplTxRecorded(domainChainTx));

    // 6. Return settlement event
    return {
      id: settlementRow!.id as string,
      payoutIntentId: settlementRow!.payoutIntentId as string,
      txHash: settlementRow!.txHash as string,
      ledgerIndex: Number(settlementRow!.ledgerIndex),
      status: settlementRow!.status as SettlementEvent['status'],
      settledAt: settlementRow!.settledAt as Date | null,
      createdAt: settlementRow!.createdAt as Date,
      updatedAt: settlementRow!.updatedAt as Date,
    };
  },
};
