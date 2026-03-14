// ---------------------------------------------------------------------------
// ReserveService — reserve account management, deposits, earmarks, snapshots
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  reserveAccountRepo,
  capitalDepositRepo,
  reserveSnapshotRepo,
} from '@actuaryos/data';
import { depositConfirmed, createDomainEvent } from '@actuaryos/types';
import type { ReserveAccount, CapitalDeposit, ReserveSnapshot } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, InsufficientReserveError } from './errors';
import { calculateReserveSufficiency } from '@actuaryos/actuarial';

export const ReserveService = {
  /**
   * Get the reserve account balance for a pool.
   */
  async getBalance(ctx: ServiceContext, poolId: string): Promise<ReserveAccount> {
    const account = await reserveAccountRepo.getByPoolId(ctx.db, poolId);
    if (!account) throw new NotFoundError('ReserveAccount', poolId);
    return mapReserveAccount(account);
  },

  /**
   * Record a capital deposit, update reserve balance, optionally create XRPL payment.
   */
  async recordDeposit(
    ctx: ServiceContext,
    params: { poolId: string; userId: string; amount: number; currency: string },
  ): Promise<CapitalDeposit> {
    const { poolId, userId, amount, currency } = params;

    const account = await reserveAccountRepo.getByPoolId(ctx.db, poolId);
    if (!account) throw new NotFoundError('ReserveAccount', poolId);

    // Insert deposit record
    const deposit = await capitalDepositRepo.create(ctx.db, {
      id: randomUUID(),
      poolId,
      userId,
      amount: String(amount),
      currency,
      status: 'confirmed',
    });

    // Update reserve account balances
    const newAvailable = Number(account.availableBalance) + amount;
    const newTotalDeposited = Number(account.totalDeposited) + amount;
    await reserveAccountRepo.updateBalances(ctx.db, account.id as string, {
      availableBalance: String(newAvailable),
      totalDeposited: String(newTotalDeposited),
    });

    // Optionally create XRPL payment intent for on-chain tracking
    try {
      await ctx.adapters.xrpl.createPaymentIntent({
        toAddress: 'pool-reserve-' + poolId,
        amount,
        currency,
        issuer: null,
        memo: `Capital deposit for pool ${poolId}`,
      });
    } catch (_e) {
      // Non-critical: on-chain recording may fail in dev/test
    }

    const domainDeposit = mapDeposit(deposit);
    await ctx.eventBus.emit(
      depositConfirmed(domainDeposit, deposit.txHash ?? 'off-chain'),
    );

    return domainDeposit;
  },

  /**
   * Earmark reserves for a policy — move from available to locked.
   */
  async earmarkForPolicy(
    ctx: ServiceContext,
    poolId: string,
    amount: number,
  ): Promise<void> {
    const account = await reserveAccountRepo.getByPoolId(ctx.db, poolId);
    if (!account) throw new NotFoundError('ReserveAccount', poolId);

    const available = Number(account.availableBalance);
    if (available < amount) {
      throw new InsufficientReserveError(amount, available);
    }

    await reserveAccountRepo.updateBalances(ctx.db, account.id as string, {
      availableBalance: String(available - amount),
      lockedBalance: String(Number(account.lockedBalance) + amount),
    });
  },

  /**
   * Release reserves after payout — deduct from locked balance.
   */
  async releaseForPayout(
    ctx: ServiceContext,
    poolId: string,
    amount: number,
  ): Promise<void> {
    const account = await reserveAccountRepo.getByPoolId(ctx.db, poolId);
    if (!account) throw new NotFoundError('ReserveAccount', poolId);

    const locked = Number(account.lockedBalance);
    const deduction = Math.min(amount, locked);

    await reserveAccountRepo.updateBalances(ctx.db, account.id as string, {
      lockedBalance: String(locked - deduction),
      totalWithdrawn: String(Number(account.totalWithdrawn) + deduction),
    });
  },

  /**
   * List all reserve snapshots for a pool.
   */
  async getSnapshots(
    ctx: ServiceContext,
    poolId: string,
  ): Promise<ReserveSnapshot[]> {
    const rows = await reserveSnapshotRepo.list(ctx.db, { poolId });
    return rows.map(mapSnapshot);
  },

  /**
   * Take a point-in-time snapshot of the reserve state.
   */
  async takeSnapshot(
    ctx: ServiceContext,
    poolId: string,
  ): Promise<ReserveSnapshot> {
    const account = await reserveAccountRepo.getByPoolId(ctx.db, poolId);
    if (!account) throw new NotFoundError('ReserveAccount', poolId);

    const available = Number(account.availableBalance);
    const locked = Number(account.lockedBalance);
    const sufficiency = calculateReserveSufficiency(available, locked);

    const snapshot = await reserveSnapshotRepo.create(ctx.db, {
      id: randomUUID(),
      poolId,
      availableBalance: String(available),
      lockedBalance: String(locked),
      reserveSufficiency: String(sufficiency === Infinity ? 999 : sufficiency),
      timestamp: new Date(),
    });

    return mapSnapshot(snapshot);
  },
};

// ---------------------------------------------------------------------------
// Mappers
// ---------------------------------------------------------------------------

function mapReserveAccount(row: Record<string, unknown>): ReserveAccount {
  return {
    id: row.id as string,
    poolId: row.poolId as string,
    availableBalance: Number(row.availableBalance),
    lockedBalance: Number(row.lockedBalance),
    totalDeposited: Number(row.totalDeposited),
    totalWithdrawn: Number(row.totalWithdrawn),
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}

function mapDeposit(row: Record<string, unknown>): CapitalDeposit {
  return {
    id: row.id as string,
    poolId: row.poolId as string,
    userId: row.userId as string,
    amount: Number(row.amount),
    currency: row.currency as string,
    txHash: (row.txHash as string) ?? null,
    status: row.status as string,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}

function mapSnapshot(row: Record<string, unknown>): ReserveSnapshot {
  return {
    id: row.id as string,
    poolId: row.poolId as string,
    availableBalance: Number(row.availableBalance),
    lockedBalance: Number(row.lockedBalance),
    reserveSufficiency: Number(row.reserveSufficiency),
    timestamp: row.timestamp as Date,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
