import type { PrismaClient } from '@prisma/client';
import { PolicyStatus } from '@actuaryos/types';

export class DashboardRepository {
  constructor(private prisma: PrismaClient) {}

  async getSummary(poolId: string) {
    const [pool, reserve, policyAgg, claimAgg, latestSolvency] = await Promise.all([
      this.prisma.pool.findUnique({ where: { id: poolId } }),
      this.prisma.reserveAccount.findUnique({ where: { poolId } }),
      this.prisma.policy.aggregate({
        where: { poolId, status: PolicyStatus.ACTIVE },
        _count: true,
        _sum: { premium: true, coverageAmount: true },
      }),
      this.prisma.claim.groupBy({
        by: ['status'],
        where: { poolId },
        _count: true,
        _sum: { approvedAmount: true },
      }),
      this.prisma.solvencySnapshot.findFirst({
        where: { poolId },
        orderBy: { snapshotAt: 'desc' },
      }),
    ]);

    return { pool, reserve, policyAgg, claimAgg, latestSolvency };
  }
}
