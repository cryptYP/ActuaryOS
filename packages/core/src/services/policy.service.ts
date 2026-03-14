import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, QuoteStatus } from '@actuaryos/types';

export class PolicyService {
  constructor(private ctx: ServiceContext) {}

  async issuePolicy(data: {
    quoteId: string;
    policyholderId: string;
    startDate: string;
    endDate: string;
    policyholderName?: string;
    policyholderEmail?: string;
    walletAddress?: string;
  }, userId?: string) {
    const quote = await this.ctx.repos.policy.findQuoteById(data.quoteId);
    if (!quote) throw new Error(`Quote ${data.quoteId} not found`);
    if (quote.status !== QuoteStatus.APPROVED) throw new Error(`Quote ${data.quoteId} is not approved (status: ${quote.status})`);
    if (!quote.premium) throw new Error('Quote has no premium calculated');

    // Ensure policyholder exists
    let policyholder = await this.ctx.repos.policy.findPolicyholderById(data.policyholderId);
    if (!policyholder) {
      policyholder = await this.ctx.repos.policy.createPolicyholder({
        id: data.policyholderId,
        name: data.policyholderName ?? `Policyholder ${data.policyholderId}`,
        email: data.policyholderEmail,
        walletAddress: data.walletAddress,
      });
    }

    const policyId = generateId(idPrefixes.policy);
    const lockedReserve = quote.coverageAmount;

    // Lock reserves
    await this.ctx.repos.reserve.lockReserve(quote.poolId, lockedReserve);

    // Create policy
    const policy = await this.ctx.repos.policy.createPolicy({
      id: policyId,
      quoteId: data.quoteId,
      poolId: quote.poolId,
      policyholderId: data.policyholderId,
      coverageType: quote.coverageType as string,
      premium: quote.premium,
      coverageAmount: quote.coverageAmount,
      lockedReserve,
      startDate: new Date(data.startDate),
      endDate: new Date(data.endDate),
      policyData: {
        ...(quote.inputData as Record<string, unknown>),
        ...(quote.extractedFeatures as Record<string, unknown> ?? {}),
      },
    });

    // Mark quote as used
    await this.ctx.repos.policy.updateQuote(data.quoteId, { status: QuoteStatus.EXPIRED });

    // Audit
    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'POLICY_ISSUED',
      entityType: 'Policy',
      entityId: policyId,
      userId,
      metadata: { premium: quote.premium, coverageAmount: quote.coverageAmount },
    });

    return policy;
  }

  async getPolicy(id: string) {
    return this.ctx.repos.policy.findPolicyById(id);
  }

  async listPolicies(poolId: string) {
    return this.ctx.repos.policy.findPoliciesByPool(poolId);
  }
}
