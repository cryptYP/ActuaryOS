import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, PolicyStatus, ClaimStatus, TriggerOutcome } from '@actuaryos/types';
import { generateClaimsRationale } from '@actuaryos/ai';

export class ClaimService {
  constructor(private ctx: ServiceContext) {}

  async evaluateClaim(data: { triggerId: string; policyId: string }, userId?: string) {
    const trigger = await this.ctx.repos.claims.findTriggerById(data.triggerId);
    if (!trigger) throw new Error(`Trigger ${data.triggerId} not found`);

    const policy = await this.ctx.repos.policy.findPolicyById(data.policyId);
    if (!policy) throw new Error(`Policy ${data.policyId} not found`);
    if (policy.status !== PolicyStatus.ACTIVE) throw new Error(`Policy ${data.policyId} is not active`);

    const claimId = generateId(idPrefixes.claim);
    const claimAmount = policy.coverageAmount;

    // Determine approval based on trigger outcome
    const isApproved = trigger.outcome === TriggerOutcome.TRIGGERED;
    const status = isApproved ? ClaimStatus.APPROVED : ClaimStatus.DENIED;

    // Generate AI rationale
    let rationale = `Claim ${isApproved ? 'approved' : 'denied'} based on trigger outcome: ${trigger.outcome}`;
    let aiRunId: string | null = null;

    try {
      const runId = generateId(idPrefixes.aiRun);
      await this.ctx.repos.ai.createRun({
        id: runId,
        type: 'CLAIMS_RATIONALE',
        provider: this.ctx.ai.reasoning.name,
        model: 'default',
      });

      const result = await generateClaimsRationale(this.ctx.ai.reasoning, {
        triggerEvent: trigger.eventData as Record<string, unknown>,
        policy: {
          coverageType: policy.coverageType,
          coverageAmount: policy.coverageAmount,
          policyData: policy.policyData as Record<string, unknown>,
        },
        claimAmount,
      });

      rationale = result.rationale;
      aiRunId = runId;

      await this.ctx.repos.ai.createArtifact({
        id: generateId(idPrefixes.aiArtifact),
        aiRunId: runId,
        artifactType: 'claims_rationale',
        content: rationale,
      });

      await this.ctx.repos.ai.completeRun(runId, {
        status: 'COMPLETED',
        inputTokens: result.inputTokens,
        outputTokens: result.outputTokens,
        durationMs: result.durationMs,
      });
    } catch (err) {
      console.warn('AI claims rationale generation failed:', err);
    }

    const claim = await this.ctx.repos.claims.createClaim({
      id: claimId,
      policyId: data.policyId,
      poolId: policy.poolId,
      triggerId: data.triggerId,
      claimAmount,
      status,
      approvedAmount: isApproved ? claimAmount : 0,
      rationale,
      aiRunId: aiRunId ?? undefined,
    });

    // Update policy status
    if (isApproved) {
      await this.ctx.repos.policy.updatePolicy(data.policyId, { status: PolicyStatus.CLAIMED });
    }

    const auditAction = isApproved ? 'CLAIM_APPROVED' : 'CLAIM_DENIED';
    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: auditAction,
      entityType: 'Claim',
      entityId: claimId,
      userId,
      metadata: { amount: claimAmount, status },
    });

    return claim;
  }

  async getClaim(id: string) {
    return this.ctx.repos.claims.findClaimById(id);
  }

  async listClaims(poolId: string) {
    return this.ctx.repos.claims.findClaimsByPool(poolId);
  }
}
