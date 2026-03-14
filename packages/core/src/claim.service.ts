// ---------------------------------------------------------------------------
// ClaimService — parametric claim evaluation and auto-payout
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  claimRepo,
  policyRepo,
  triggerEventRepo,
  payoutIntentRepo,
  policyholderRepo,
} from '@actuaryos/data';
import { claimEvaluated, claimApproved } from '@actuaryos/types';
import type { ClaimResult, Claim, ClaimStatus } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError, DuplicateClaimError } from './errors';
import { AiOrchestrationService } from './ai-orchestration.service';
import { calculateLossRatio } from '@actuaryos/actuarial';

export const ClaimService = {
  /**
   * Evaluate a claim for a given policy + trigger event.
   * Auto-approves and creates payout intent when trigger is met.
   */
  async evaluateClaim(
    ctx: ServiceContext,
    input: { policyId: string; triggerEventId: string },
  ): Promise<ClaimResult> {
    // 1. Get policy and trigger event
    const policy = await policyRepo.getById(ctx.db, input.policyId);
    if (!policy) throw new NotFoundError('Policy', input.policyId);

    const triggerEvent = await triggerEventRepo.getById(ctx.db, input.triggerEventId);
    if (!triggerEvent) throw new NotFoundError('TriggerEvent', input.triggerEventId);

    // 2. Check idempotency — no duplicate claims
    const existingClaims = await claimRepo.list(ctx.db, { policyId: input.policyId });
    const duplicateClaim = existingClaims.find(
      (c) => (c.triggerEventId as string) === input.triggerEventId,
    );
    if (duplicateClaim) {
      throw new DuplicateClaimError(input.policyId);
    }

    // 3. Evaluate: does actual delay meet trigger threshold?
    const actualDelay = Number(triggerEvent.actualDelayMinutes);
    const threshold = Number(policy.triggerThresholdMinutes);
    const triggerMet = actualDelay >= threshold;

    // 4. Compute payout: full payout amount if trigger met, 0 otherwise
    const payoutAmount = triggerMet ? Number(policy.payoutAmount) : 0;

    // 5. Determine claim status and trigger reason
    const claimStatus: ClaimStatus = triggerMet ? 'approved' : 'declined';
    const triggerReason = triggerMet
      ? `Flight delayed ${actualDelay}min >= ${threshold}min threshold`
      : `Flight delayed ${actualDelay}min < ${threshold}min threshold`;

    // 6. Generate AI claims memo (best-effort)
    let memoMarkdown = `## Claim Decision\n\n**${claimStatus.toUpperCase()}**: ${triggerReason}\n\nPayout: $${payoutAmount.toFixed(2)}`;
    let aiRunId: string | null = null;

    try {
      // Calculate pool loss ratio for context
      const allClaims = await claimRepo.list(ctx.db, { status: 'paid' });
      const totalClaimsPaid = allClaims.reduce((s, c) => s + Number(c.payoutAmount), 0);
      const allPolicies = await policyRepo.list(ctx.db, { poolId: policy.poolId as string });
      const totalPremium = allPolicies.reduce((s, p) => s + Number(p.premiumPaid), 0);
      const postClaimLossRatio = calculateLossRatio(totalClaimsPaid + payoutAmount, totalPremium);

      const memoResult = await AiOrchestrationService.generateClaimsMemo(ctx, {
        policyId: input.policyId,
        flightNumber: policy.flightNumber as string,
        triggerThreshold: threshold,
        actualDelay,
        triggerMet,
        payoutAmount,
        policyPremium: Number(policy.premiumPaid),
        poolLossRatio: postClaimLossRatio === Infinity ? 0 : postClaimLossRatio,
      });
      memoMarkdown = memoResult.memo;
      aiRunId = memoResult.aiRunId;
    } catch (_e) {
      // AI enrichment is non-critical
    }

    // 7. Insert claim
    const claimId = randomUUID();
    const claim = await claimRepo.create(ctx.db, {
      id: claimId,
      policyId: input.policyId,
      triggerEventId: input.triggerEventId,
      triggerMet,
      triggerReason,
      payoutAmount: String(payoutAmount),
      status: claimStatus,
      memoMarkdown,
      aiRunId,
    });

    // 8. If approved, create payout intent and update policy status
    let settlementIntentId = '';
    if (triggerMet) {
      // Get policyholder wallet for payout
      const policyholder = await policyholderRepo.getById(
        ctx.db,
        policy.policyholderId as string,
      );
      const toAddress = policyholder?.walletAddress as string ?? 'unknown';

      const payoutIntent = await payoutIntentRepo.create(ctx.db, {
        id: randomUUID(),
        claimId,
        policyId: input.policyId,
        toAddress,
        amount: String(payoutAmount),
        currency: 'RLUSD',
        status: 'created',
      });
      settlementIntentId = payoutIntent.id as string;

      // Update policy status to claimed
      await policyRepo.updateStatus(ctx.db, input.policyId, 'claimed');
    }

    // 9. Emit events
    const domainClaim = mapClaim(claim);
    await ctx.eventBus.emit(claimEvaluated(domainClaim));
    if (triggerMet) {
      await ctx.eventBus.emit(claimApproved(domainClaim));
    }

    return {
      claimId,
      policyId: input.policyId,
      triggerMet,
      triggerReason,
      payoutAmount,
      claimStatus,
      memoMarkdown,
      settlementIntentId,
    };
  },

  /**
   * Get claim by ID.
   */
  async getClaim(ctx: ServiceContext, id: string): Promise<Claim> {
    const claim = await claimRepo.getById(ctx.db, id);
    if (!claim) throw new NotFoundError('Claim', id);
    return mapClaim(claim);
  },

  /**
   * List claims with optional filters.
   */
  async listClaims(
    ctx: ServiceContext,
    filters?: { policyId?: string; status?: string },
  ): Promise<Claim[]> {
    const rows = await claimRepo.list(ctx.db, filters);
    return rows.map(mapClaim);
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapClaim(row: Record<string, unknown>): Claim {
  return {
    id: row.id as string,
    policyId: row.policyId as string,
    triggerEventId: row.triggerEventId as string,
    triggerMet: row.triggerMet as boolean,
    triggerReason: row.triggerReason as string,
    payoutAmount: Number(row.payoutAmount),
    status: row.status as Claim['status'],
    memoMarkdown: (row.memoMarkdown as string) ?? null,
    aiRunId: (row.aiRunId as string) ?? null,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
