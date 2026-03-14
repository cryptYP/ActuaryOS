import type { PrismaClient } from '@prisma/client';
import { PolicyStatus } from '@actuaryos/types';

export class PolicyRepository {
  constructor(private prisma: PrismaClient) {}

  async createQuote(data: {
    id: string;
    poolId: string;
    coverageType: string;
    coverageAmount: number;
    inputData: Record<string, unknown>;
    policyholderId?: string;
  }) {
    return this.prisma.policyQuote.create({ data: data as any });
  }

  async findQuoteById(id: string) {
    return this.prisma.policyQuote.findUnique({ where: { id } });
  }

  async updateQuote(id: string, data: Record<string, unknown>) {
    return this.prisma.policyQuote.update({ where: { id }, data: data as any });
  }

  async createPolicy(data: {
    id: string;
    quoteId: string;
    poolId: string;
    policyholderId: string;
    coverageType: string;
    premium: number;
    coverageAmount: number;
    lockedReserve: number;
    startDate: Date;
    endDate: Date;
    policyData: Record<string, unknown>;
  }) {
    return this.prisma.policy.create({ data: data as any });
  }

  async findPolicyById(id: string) {
    return this.prisma.policy.findUnique({
      where: { id },
      include: { quote: true, policyholder: true, claims: true },
    });
  }

  async findPoliciesByPool(poolId: string) {
    return this.prisma.policy.findMany({
      where: { poolId },
      include: { policyholder: true },
      orderBy: { createdAt: 'desc' },
    });
  }

  async findActivePoliciesByPool(poolId: string) {
    return this.prisma.policy.findMany({
      where: { poolId, status: PolicyStatus.ACTIVE },
    });
  }

  async updatePolicy(id: string, data: Record<string, unknown>) {
    return this.prisma.policy.update({ where: { id }, data: data as any });
  }

  async createPolicyholder(data: {
    id: string;
    name: string;
    userId?: string;
    externalId?: string;
    email?: string;
    walletAddress?: string;
  }) {
    return this.prisma.policyholder.create({ data: data as any });
  }

  async findPolicyholderById(id: string) {
    return this.prisma.policyholder.findUnique({ where: { id } });
  }

  async createUnderwritingDecision(data: {
    id: string;
    quoteId: string;
    decision: string;
    reasoning: string;
    overriddenBy?: string;
    overrideReason?: string;
  }) {
    return this.prisma.underwritingDecision.create({ data: data as any });
  }
}
