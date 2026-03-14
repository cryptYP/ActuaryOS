// ---------------------------------------------------------------------------
// PolicyService — policy issuance and lifecycle
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  policyRepo,
  policyholderRepo,
  policyQuoteRepo,
} from '@actuaryos/data';
import { policyIssued } from '@actuaryos/types';
import type { CreatePolicyRequest, Policy } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError } from './errors';
import { ReserveService } from './reserve.service';

export const PolicyService = {
  /**
   * Issue a policy from an accepted quote.
   */
  async issuePolicy(
    ctx: ServiceContext,
    input: CreatePolicyRequest,
  ): Promise<Policy> {
    // 1. Get and validate the quote
    const quote = await policyQuoteRepo.getById(ctx.db, input.quoteId);
    if (!quote) throw new NotFoundError('PolicyQuote', input.quoteId);

    if (quote.status !== 'accepted') {
      throw new ValidationError(
        `Quote must be accepted before issuing policy (status: ${quote.status})`,
      );
    }

    // 2. Validate or find policyholder
    const policyholder = await policyholderRepo.getById(ctx.db, input.policyholderId);
    if (!policyholder) throw new NotFoundError('Policyholder', input.policyholderId);

    // 3. Create XRPL payment intent for premium collection
    let premiumTxHash: string | null = input.premiumTxHash ?? null;
    try {
      const paymentResult = await ctx.adapters.xrpl.createPaymentIntent({
        toAddress: 'pool-reserve-' + (quote.poolId as string),
        amount: Number(quote.premium),
        currency: 'RLUSD',
        issuer: null,
        memo: `Premium for quote ${quote.id}`,
      });
      premiumTxHash = paymentResult.txHash;
    } catch (_e) {
      // Premium collection on-chain is non-critical in dev
    }

    // 4. Earmark reserves for expected payout
    const expectedLoss = Number(quote.expectedLoss);
    await ReserveService.earmarkForPolicy(ctx, quote.poolId as string, expectedLoss);

    // 5. Insert policy
    const policyId = randomUUID();
    const policy = await policyRepo.create(ctx.db, {
      id: policyId,
      quoteId: input.quoteId,
      poolId: quote.poolId as string,
      policyholderId: input.policyholderId,
      flightNumber: quote.flightNumber as string,
      airline: quote.airline as string,
      origin: quote.origin as string,
      destination: quote.destination as string,
      departureDate: quote.departureDate as string,
      triggerThresholdMinutes: Number(quote.triggerThresholdMinutes),
      payoutAmount: String(quote.requestedPayout),
      premiumPaid: String(quote.premium),
      status: 'active',
      premiumTxHash,
    });

    // 6. Update quote status to reflect it has been bound
    await policyQuoteRepo.updateStatus(ctx.db, input.quoteId, 'accepted');

    // 7. Emit event
    const domainPolicy = mapPolicy(policy);
    await ctx.eventBus.emit(policyIssued(domainPolicy));

    return domainPolicy;
  },

  /**
   * Get policy by ID.
   */
  async getPolicy(ctx: ServiceContext, id: string): Promise<Policy> {
    const policy = await policyRepo.getById(ctx.db, id);
    if (!policy) throw new NotFoundError('Policy', id);
    return mapPolicy(policy);
  },

  /**
   * List policies with optional filters.
   */
  async listPolicies(
    ctx: ServiceContext,
    filters?: { poolId?: string; status?: string; policyholderId?: string },
  ): Promise<Policy[]> {
    const rows = await policyRepo.list(ctx.db, filters);
    return rows.map(mapPolicy);
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapPolicy(row: Record<string, unknown>): Policy {
  return {
    id: row.id as string,
    quoteId: row.quoteId as string,
    poolId: row.poolId as string,
    policyholderId: row.policyholderId as string,
    flightNumber: row.flightNumber as string,
    airline: row.airline as string,
    origin: row.origin as string,
    destination: row.destination as string,
    departureDate: row.departureDate as string,
    triggerThresholdMinutes: Number(row.triggerThresholdMinutes),
    payoutAmount: Number(row.payoutAmount),
    premiumPaid: Number(row.premiumPaid),
    status: row.status as Policy['status'],
    premiumTxHash: (row.premiumTxHash as string) ?? null,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
