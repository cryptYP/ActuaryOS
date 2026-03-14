import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';
import { computeReserveSufficiency } from '@actuaryos/actuarial';

export class ReserveService {
  constructor(private ctx: ServiceContext) {}

  async deposit(poolId: string, amount: number, depositorId: string, userId?: string) {
    const reserve = await this.ctx.repos.reserve.findByPoolId(poolId);
    if (!reserve) throw new Error(`Reserve not found for pool ${poolId}`);

    const deposit = await this.ctx.repos.reserve.addDeposit({
      id: generateId(idPrefixes.deposit),
      poolId,
      reserveId: reserve.id,
      amount,
      depositorId,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'DEPOSIT_RECEIVED',
      entityType: 'ReserveAccount',
      entityId: reserve.id,
      userId,
      metadata: { amount },
    });

    return deposit;
  }

  async getState(poolId: string) {
    const reserve = await this.ctx.repos.reserve.findByPoolId(poolId);
    if (!reserve) throw new Error(`Reserve not found for pool ${poolId}`);

    const sufficiencyRatio = computeReserveSufficiency(
      reserve.availableAmount,
      reserve.outstandingLiabilities,
    );

    return { ...reserve, sufficiencyRatio };
  }

  async snapshot(poolId: string) {
    const reserve = await this.ctx.repos.reserve.findByPoolId(poolId);
    if (!reserve) throw new Error(`Reserve not found for pool ${poolId}`);

    const sufficiencyRatio = computeReserveSufficiency(
      reserve.availableAmount,
      reserve.outstandingLiabilities,
    );

    return this.ctx.repos.reserve.createSnapshot({
      id: generateId(idPrefixes.reserveSnap),
      poolId,
      totalDeposits: reserve.totalDeposits,
      lockedAmount: reserve.lockedAmount,
      availableAmount: reserve.availableAmount,
      outstandingLiabilities: reserve.outstandingLiabilities,
      sufficiencyRatio,
    });
  }

  async getSnapshots(poolId: string) {
    return this.ctx.repos.reserve.getSnapshots(poolId);
  }

  async lockReserve(poolId: string, amount: number, userId?: string) {
    const result = await this.ctx.repos.reserve.lockReserve(poolId, amount);

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'RESERVE_LOCKED',
      entityType: 'ReserveAccount',
      entityId: result.id,
      userId,
      metadata: { amount },
    });

    return result;
  }

  async releaseReserve(poolId: string, amount: number, userId?: string) {
    const result = await this.ctx.repos.reserve.releaseReserve(poolId, amount);

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'RESERVE_RELEASED',
      entityType: 'ReserveAccount',
      entityId: result.id,
      userId,
      metadata: { amount },
    });

    return result;
  }
}
