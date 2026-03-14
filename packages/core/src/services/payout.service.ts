import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, ClaimStatus } from '@actuaryos/types';

export class PayoutService {
  constructor(private ctx: ServiceContext) {}

  async createPayout(claimId: string, userId?: string) {
    const claim = await this.ctx.repos.claims.findClaimById(claimId);
    if (!claim) throw new Error(`Claim ${claimId} not found`);
    if (claim.status !== ClaimStatus.APPROVED) throw new Error(`Claim ${claimId} is not approved`);

    const policy = await this.ctx.repos.policy.findPolicyById(claim.policyId);
    if (!policy) throw new Error(`Policy ${claim.policyId} not found`);

    const policyholder = await this.ctx.repos.policy.findPolicyholderById(policy.policyholderId);
    if (!policyholder?.walletAddress) {
      throw new Error(`Policyholder ${policy.policyholderId} does not have a wallet address configured. Insurance payouts require a valid recipient address.`);
    }
    const recipientAddress = policyholder.walletAddress;

    const payoutId = generateId(idPrefixes.payout);
    const payout = await this.ctx.repos.claims.createPayout({
      id: payoutId,
      claimId,
      policyId: claim.policyId,
      poolId: claim.poolId,
      amount: claim.approvedAmount ?? claim.claimAmount,
      recipientAddress,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'PAYOUT_CREATED',
      entityType: 'PayoutIntent',
      entityId: payoutId,
      userId,
      metadata: { amount: claim.approvedAmount, claimId },
    });

    return payout;
  }

  async getPayout(id: string) {
    return this.ctx.repos.claims.findPayoutById(id);
  }
}
