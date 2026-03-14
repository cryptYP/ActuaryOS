import type { PrismaClient } from '@prisma/client';

export class ReserveRepository {
  constructor(private prisma: PrismaClient) {}

  async findByPoolId(poolId: string) {
    return this.prisma.reserveAccount.findUnique({ where: { poolId } });
  }

  async updateReserve(poolId: string, data: {
    totalDeposits?: number;
    lockedAmount?: number;
    availableAmount?: number;
    outstandingLiabilities?: number;
  }) {
    return this.prisma.reserveAccount.update({ where: { poolId }, data });
  }

  async addDeposit(data: {
    id: string;
    poolId: string;
    reserveId: string;
    amount: number;
    depositorId: string;
    chainTxId?: string;
  }) {
    return this.prisma.$transaction(async (tx) => {
      const deposit = await tx.capitalDeposit.create({ data: data as any });
      await tx.reserveAccount.update({
        where: { id: data.reserveId },
        data: {
          totalDeposits: { increment: data.amount },
          availableAmount: { increment: data.amount },
        },
      });
      return deposit;
    });
  }

  async lockReserve(poolId: string, amount: number) {
    return this.prisma.reserveAccount.update({
      where: { poolId },
      data: {
        lockedAmount: { increment: amount },
        availableAmount: { decrement: amount },
        outstandingLiabilities: { increment: amount },
      },
    });
  }

  async releaseReserve(poolId: string, amount: number) {
    return this.prisma.reserveAccount.update({
      where: { poolId },
      data: {
        lockedAmount: { decrement: amount },
        availableAmount: { increment: amount },
        outstandingLiabilities: { decrement: amount },
      },
    });
  }

  async createSnapshot(data: {
    id: string;
    poolId: string;
    totalDeposits: number;
    lockedAmount: number;
    availableAmount: number;
    outstandingLiabilities: number;
    sufficiencyRatio: number;
  }) {
    return this.prisma.reserveSnapshot.create({ data: data as any });
  }

  async getSnapshots(poolId: string, limit = 50) {
    return this.prisma.reserveSnapshot.findMany({
      where: { poolId },
      orderBy: { snapshotAt: 'desc' },
      take: limit,
    });
  }

  async createSolvencySnapshot(data: {
    id: string;
    poolId: string;
    availableReserves: number;
    stressLiabilities: number;
    solvencyBuffer: number;
    solvencyRatio: number;
    scenario: string;
  }) {
    return this.prisma.solvencySnapshot.create({ data: data as any });
  }

  async createRebalanceIntent(data: {
    id: string;
    poolId: string;
    fromAsset: string;
    toAsset: string;
    amount: number;
    reason: string;
    liquidQuoteId?: string;
  }) {
    return this.prisma.reserveRebalanceIntent.create({ data: data as any });
  }

  async findRebalanceById(id: string) {
    return this.prisma.reserveRebalanceIntent.findUnique({
      where: { id },
      include: { executions: true },
    });
  }

  async updateRebalance(id: string, data: Record<string, unknown>) {
    return this.prisma.reserveRebalanceIntent.update({ where: { id }, data: data as any });
  }

  async createExecution(data: {
    id: string;
    rebalanceId: string;
    status: string;
    executedAmount: number;
    slippage?: number;
    liquidTxId?: string;
    executedAt?: Date;
  }) {
    return this.prisma.reserveExecution.create({ data: data as any });
  }

  async getExecutions(poolId: string) {
    return this.prisma.reserveRebalanceIntent.findMany({
      where: { poolId },
      include: { executions: true },
      orderBy: { createdAt: 'desc' },
    });
  }
}
