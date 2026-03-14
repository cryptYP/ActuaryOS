// ---------------------------------------------------------------------------
// DashboardService — aggregate metrics for the operator dashboard
// ---------------------------------------------------------------------------

import {
  reserveAccountRepo,
  policyRepo,
  claimRepo,
  auditLogRepo,
} from '@actuaryos/data';
import {
  calculateLossRatio,
  calculateReserveSufficiency,
  calculateSolvencyBuffer,
  STRESS_MULTIPLIERS,
} from '@actuaryos/actuarial';
import type { DashboardSummary, DomainEvent } from '@actuaryos/types';
import type { ServiceContext } from './context';

export const DashboardService = {
  /**
   * Build an aggregate summary for the operator dashboard.
   * Optionally scoped to a single pool.
   */
  async getSummary(
    ctx: ServiceContext,
    poolId?: string,
  ): Promise<DashboardSummary> {
    // Reserve accounts
    const allAccounts = await reserveAccountRepo.list(ctx.db);
    const accounts = poolId
      ? allAccounts.filter((a) => (a.poolId as string) === poolId)
      : allAccounts;

    const totalAvailable = accounts.reduce(
      (sum, a) => sum + Number(a.availableBalance),
      0,
    );
    const totalLocked = accounts.reduce(
      (sum, a) => sum + Number(a.lockedBalance),
      0,
    );
    const totalReserves = totalAvailable + totalLocked;

    // Active policies
    const policyFilters: { poolId?: string; status?: string } = { status: 'active' };
    if (poolId) policyFilters.poolId = poolId;
    const activePolicies = await policyRepo.list(ctx.db, policyFilters);
    const activePolicyCount = activePolicies.length;

    // Total liabilities (sum of payoutAmount for active policies)
    const totalLiabilities = activePolicies.reduce(
      (sum, p) => sum + Number(p.payoutAmount),
      0,
    );

    // Total premium earned (all policies, not just active)
    const allPolicies = poolId
      ? await policyRepo.list(ctx.db, { poolId })
      : await policyRepo.list(ctx.db);
    const totalPremiumEarned = allPolicies.reduce(
      (sum, p) => sum + Number(p.premiumPaid),
      0,
    );

    // Total claims paid
    const paidClaims = await claimRepo.list(ctx.db, { status: 'paid' });
    const totalClaimsPaid = paidClaims.reduce(
      (sum, c) => sum + Number(c.payoutAmount),
      0,
    );

    // Derived metrics
    const reserveSufficiencyRatio = calculateReserveSufficiency(
      totalAvailable,
      totalLiabilities,
    );
    const solvencyBuffer = calculateSolvencyBuffer(
      totalReserves,
      totalLiabilities * STRESS_MULTIPLIERS.moderate,
    );
    const lossRatio = calculateLossRatio(totalClaimsPaid, totalPremiumEarned);

    // Recent audit events (last 20)
    const recentAuditLogs = await auditLogRepo.list(ctx.db, {});
    const recentEvents: DomainEvent[] = recentAuditLogs.slice(0, 20).map((log) => ({
      id: log.id as string,
      type: log.eventType as DomainEvent['type'],
      entityType: log.entityType as string,
      entityId: log.entityId as string,
      payload: log.payloadJson as Record<string, unknown>,
      userId: (log.userId as string) ?? null,
      correlationId: log.correlationId as string,
      occurredAt: log.createdAt as Date,
    }));

    return {
      totalReserves,
      totalLiabilities,
      reserveSufficiencyRatio: reserveSufficiencyRatio === Infinity ? 999 : reserveSufficiencyRatio,
      solvencyBuffer,
      lossRatio: lossRatio === Infinity ? 0 : lossRatio,
      activePolicies: activePolicyCount,
      totalPremiumEarned,
      totalClaimsPaid,
      recentEvents,
    };
  },
};
