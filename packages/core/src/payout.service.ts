// ---------------------------------------------------------------------------
// PayoutService — payout intent management and execution
// ---------------------------------------------------------------------------

import { payoutIntentRepo, claimRepo, policyRepo } from '@actuaryos/data';
import { payoutCreated, payoutSubmitted } from '@actuaryos/types';
import type { PayoutIntent } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError } from './errors';
import { SettlementService } from './settlement.service';
import { ReserveService } from './reserve.service';
import { randomUUID } from 'crypto';

export const PayoutService = {
  /**
   * Create a payout intent record.
   */
  async createPayoutIntent(
    ctx: ServiceContext,
    input: {
      claimId: string;
      policyId: string;
      toAddress: string;
      amount: number;
      currency: string;
    },
  ): Promise<PayoutIntent> {
    const intent = await payoutIntentRepo.create(ctx.db, {
      id: randomUUID(),
      claimId: input.claimId,
      policyId: input.policyId,
      toAddress: input.toAddress,
      amount: String(input.amount),
      currency: input.currency,
      status: 'created',
    });

    const domainIntent = mapPayoutIntent(intent);
    await ctx.eventBus.emit(payoutCreated(domainIntent));
    return domainIntent;
  },

  /**
   * Execute a payout: settle on-chain, release reserves, update claim status.
   */
  async executePayout(
    ctx: ServiceContext,
    payoutIntentId: string,
  ): Promise<PayoutIntent> {
    // 1. Get payout intent
    const intent = await payoutIntentRepo.getById(ctx.db, payoutIntentId);
    if (!intent) throw new NotFoundError('PayoutIntent', payoutIntentId);

    if ((intent.status as string) !== 'created') {
      throw new ValidationError(
        `Payout already processed (status: ${intent.status})`,
      );
    }

    // 2. Settle on-chain
    const settlementEvent = await SettlementService.settleOnChain(ctx, {
      payoutIntentId,
      toAddress: intent.toAddress as string,
      amount: Number(intent.amount),
      currency: intent.currency as string,
    });

    // 3. Update payout status
    const updated = await payoutIntentRepo.updateStatus(
      ctx.db,
      payoutIntentId,
      'confirmed',
      settlementEvent.txHash,
    );

    // 4. Release reserves (deduct locked amount)
    // Get pool from claim -> policy chain
    const claim = await claimRepo.getById(ctx.db, intent.claimId as string);
    if (claim) {
      // Look up the policy to get the poolId
      const policy = await policyRepo.getById(ctx.db, claim.policyId as string);
      if (policy) {
        await ReserveService.releaseForPayout(
          ctx,
          policy.poolId as string,
          Number(intent.amount),
        );
      }
    }

    // 5. Update claim status to 'paid'
    if (claim) {
      await claimRepo.updateStatus(ctx.db, claim.id as string, 'paid');
    }

    // 6. Emit event
    const domainIntent = mapPayoutIntent(updated);
    await ctx.eventBus.emit(
      payoutSubmitted(domainIntent, settlementEvent.txHash),
    );

    return domainIntent;
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapPayoutIntent(row: Record<string, unknown>): PayoutIntent {
  return {
    id: row.id as string,
    claimId: row.claimId as string,
    policyId: row.policyId as string,
    toAddress: row.toAddress as string,
    amount: Number(row.amount),
    currency: row.currency as string,
    status: row.status as PayoutIntent['status'],
    txHash: (row.txHash as string) ?? null,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
