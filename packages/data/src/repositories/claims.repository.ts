import type { PrismaClient } from '@prisma/client';

export class ClaimsRepository {
  constructor(private prisma: PrismaClient) {}

  async createTrigger(data: {
    id: string;
    poolId: string;
    eventType: string;
    eventData: Record<string, unknown>;
    outcome: string;
    affectedPolicies: string[];
    source: string;
  }) {
    return this.prisma.triggerEvent.create({
      data: { ...data, affectedPolicies: data.affectedPolicies } as any,
    });
  }

  async findTriggerById(id: string) {
    return this.prisma.triggerEvent.findUnique({ where: { id }, include: { claims: true } });
  }

  async createClaim(data: {
    id: string;
    policyId: string;
    poolId: string;
    triggerId: string;
    claimAmount: number;
    status?: string;
    rationale?: string;
    approvedAmount?: number;
    aiRunId?: string;
  }) {
    return this.prisma.claim.create({ data: data as any });
  }

  async findClaimById(id: string) {
    return this.prisma.claim.findUnique({
      where: { id },
      include: { policy: true, trigger: true, payouts: true },
    });
  }

  async findClaimsByPool(poolId: string) {
    return this.prisma.claim.findMany({
      where: { poolId },
      include: { policy: true },
      orderBy: { createdAt: 'desc' },
    });
  }

  async updateClaim(id: string, data: Record<string, unknown>) {
    return this.prisma.claim.update({ where: { id }, data: data as any });
  }

  async createPayout(data: {
    id: string;
    claimId: string;
    policyId: string;
    poolId: string;
    amount: number;
    recipientAddress: string;
    status?: string;
    chainTxId?: string;
  }) {
    return this.prisma.payoutIntent.create({ data: data as any });
  }

  async findPayoutById(id: string) {
    return this.prisma.payoutIntent.findUnique({
      where: { id },
      include: { claim: true, settlements: true },
    });
  }

  async updatePayout(id: string, data: Record<string, unknown>) {
    return this.prisma.payoutIntent.update({ where: { id }, data: data as any });
  }

  async createSettlement(data: {
    id: string;
    payoutId: string;
    status: string;
    settledAmount: number;
    chainTxHash?: string;
    settledAt?: Date;
  }) {
    return this.prisma.settlementEvent.create({ data: data as any });
  }
}
