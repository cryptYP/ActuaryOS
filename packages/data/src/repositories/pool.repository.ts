import type { PrismaClient } from '@prisma/client';
import { PoolStatus, PolicyStatus } from '@actuaryos/types';

export class PoolRepository {
  constructor(private prisma: PrismaClient) {}

  async create(data: {
    id: string;
    orgId: string;
    name: string;
    description?: string;
    coverageType: string;
    maxCoverage: number;
    riskLoadPercent?: number;
    expenseLoadPercent?: number;
    bufferLoadPercent?: number;
  }) {
    return this.prisma.pool.create({
      data: {
        id: data.id,
        orgId: data.orgId,
        name: data.name,
        description: data.description,
        coverageType: data.coverageType as any,
        maxCoverage: data.maxCoverage,
        riskLoadPercent: data.riskLoadPercent ?? 20,
        expenseLoadPercent: data.expenseLoadPercent ?? 10,
        bufferLoadPercent: data.bufferLoadPercent ?? 5,
        status: PoolStatus.ACTIVE,
        reserveAccount: {
          create: {
            id: `rsv_${data.id}`,
            totalDeposits: 0,
            lockedAmount: 0,
            availableAmount: 0,
            outstandingLiabilities: 0,
          },
        },
      },
      include: { reserveAccount: true },
    });
  }

  async findById(id: string) {
    return this.prisma.pool.findUnique({
      where: { id },
      include: { reserveAccount: true },
    });
  }

  async findAll(orgId?: string) {
    return this.prisma.pool.findMany({
      where: orgId ? { orgId } : undefined,
      include: { reserveAccount: true },
      orderBy: { createdAt: 'desc' },
    });
  }

  async update(id: string, data: { name?: string; description?: string; status?: string; maxCoverage?: number }) {
    return this.prisma.pool.update({
      where: { id },
      data: data as any,
      include: { reserveAccount: true },
    });
  }

  async getMetrics(poolId: string) {
    const [policies, claims] = await Promise.all([
      this.prisma.policy.aggregate({
        where: { poolId, status: PolicyStatus.ACTIVE },
        _count: true,
        _sum: { premium: true, coverageAmount: true },
      }),
      this.prisma.claim.aggregate({
        where: { poolId },
        _count: true,
        _sum: { approvedAmount: true },
      }),
    ]);
    return { policies, claims };
  }
}
