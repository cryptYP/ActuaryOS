import type { ServiceContext } from '../context.js';
import { computeReserveSufficiency, computeLossRatio } from '@actuaryos/actuarial';
import { ClaimStatus } from '@actuaryos/types';
import type { DashboardSummary } from '@actuaryos/types';

export class DashboardService {
  constructor(private ctx: ServiceContext) {}

  async getSummary(poolId: string): Promise<DashboardSummary> {
    const data = await this.ctx.repos.dashboard.getSummary(poolId);

    if (!data.pool) throw new Error(`Pool ${poolId} not found`);

    const totalPaid = data.claimAgg
      .filter((c) => c.status === ClaimStatus.PAID || c.status === ClaimStatus.APPROVED)
      .reduce((sum, c) => sum + (c._sum.approvedAmount ?? 0), 0);

    const totalPremiums = data.policyAgg._sum.premium ?? 0;
    const lossRatio = computeLossRatio(totalPaid, totalPremiums);

    const sufficiencyRatio = data.reserve
      ? computeReserveSufficiency(data.reserve.availableAmount, data.reserve.outstandingLiabilities)
      : 0;

    const pendingCount = data.claimAgg.find((c) => c.status === ClaimStatus.PENDING)?._count ?? 0;
    const approvedCount = data.claimAgg.find((c) => c.status === ClaimStatus.APPROVED)?._count ?? 0;
    const totalClaimCount = data.claimAgg.reduce((sum, c) => sum + c._count, 0);

    return {
      pool: {
        id: data.pool.id,
        name: data.pool.name,
        status: data.pool.status,
        coverageType: data.pool.coverageType,
      },
      reserves: {
        totalDeposits: data.reserve?.totalDeposits ?? 0,
        lockedAmount: data.reserve?.lockedAmount ?? 0,
        availableAmount: data.reserve?.availableAmount ?? 0,
        sufficiencyRatio,
      },
      policies: {
        activeCount: data.policyAgg._count,
        totalPremiums,
        totalCoverage: data.policyAgg._sum.coverageAmount ?? 0,
      },
      claims: {
        totalCount: totalClaimCount,
        pendingCount,
        approvedCount,
        totalPaid,
        lossRatio,
      },
      solvency: {
        buffer: data.latestSolvency?.solvencyBuffer ?? 0,
        ratio: data.latestSolvency?.solvencyRatio ?? 0,
        scenario: data.latestSolvency?.scenario ?? 'none',
      },
    };
  }
}
