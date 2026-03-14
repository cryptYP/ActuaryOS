// ---------------------------------------------------------------------------
// QuoteService — the main orchestration point for generating insurance quotes
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  policyQuoteRepo,
  reserveAccountRepo,
  policyRepo,
  underwritingDecisions,
  type UnderwritingDecisionInsert,
} from '@actuaryos/data';
import { quoteGenerated, quoteAccepted } from '@actuaryos/types';
import type {
  CreateQuoteRequest,
  PolicyQuote,
  UnderwritingResult,
} from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError } from './errors';
import { UnderwritingService } from './underwriting.service';
import { AiOrchestrationService } from './ai-orchestration.service';
import { PoolService } from './pool.service';

const QUOTE_TTL_MS = 30 * 60 * 1000; // 30 minutes

export const QuoteService = {
  /**
   * Generate a full underwriting quote with actuarial pricing + AI memo.
   */
  async generateQuote(
    ctx: ServiceContext,
    input: CreateQuoteRequest,
  ): Promise<PolicyQuote & { underwritingResult: UnderwritingResult }> {
    // 1. Validate pool is active
    const pool = await PoolService.getById(ctx, input.poolId);
    if (pool.status !== 'active') {
      throw new ValidationError(`Pool "${pool.name}" is not active (status: ${pool.status})`);
    }

    // 2. Get reserve state
    const reserveAccount = await reserveAccountRepo.getByPoolId(ctx.db, input.poolId);
    if (!reserveAccount) throw new NotFoundError('ReserveAccount', input.poolId);

    // 3. Get existing policies for concentration calculation
    const existingPolicies = await policyRepo.list(ctx.db, {
      poolId: input.poolId,
      status: 'active',
    });

    // 4. Get existing liabilities (sum of payoutAmount for active policies)
    const existingLiabilities = existingPolicies.reduce(
      (sum, p) => sum + Number(p.payoutAmount),
      0,
    );

    const quoteId = randomUUID();

    // 5. Run actuarial underwriting
    const underwritingResult = await UnderwritingService.evaluateApplication(ctx, {
      quoteId,
      poolId: input.poolId,
      coverageType: input.coverageType,
      flightNumber: input.flightNumber,
      airline: input.airline,
      origin: input.origin,
      destination: input.destination,
      departureDate: input.departureDate,
      triggerThresholdMinutes: input.triggerThresholdMinutes,
      requestedPayout: input.requestedPayout,
      currentAvailableReserves: Number(reserveAccount.availableBalance),
      currentLockedReserves: Number(reserveAccount.lockedBalance),
      existingExpectedLiabilities: existingLiabilities,
      existingPolicies: existingPolicies.map((p) => ({
        route: `${p.origin}-${p.destination}`,
        airline: p.airline as string,
        departureDate: p.departureDate as string,
      })),
    });

    // 6. Generate AI memo (best-effort — do not block quote on AI failure)
    let aiMemo = underwritingResult.memoMarkdown;
    let aiRunId: string | null = null;
    try {
      const memoResult = await AiOrchestrationService.underwrite(ctx, {
        quoteId,
        poolId: input.poolId,
        coverageType: input.coverageType,
        flightNumber: input.flightNumber,
        airline: input.airline,
        route: `${input.origin}-${input.destination}`,
        departureDate: input.departureDate,
        probability: underwritingResult.probabilityOfTrigger,
        expectedLoss: underwritingResult.expectedLoss,
        premium: underwritingResult.premium,
        reserveSufficiencyBefore: underwritingResult.reserveImpact.reserveSufficiencyBefore,
        reserveSufficiencyAfter: underwritingResult.reserveImpact.reserveSufficiencyAfter,
        solvencyBufferBefore: underwritingResult.reserveImpact.solvencyBufferBefore,
        solvencyBufferAfter: underwritingResult.reserveImpact.solvencyBufferAfter,
        concentrationScore: 0,
        drivers: underwritingResult.drivers,
        warnings: underwritingResult.warnings,
        recommendation: underwritingResult.recommendation,
        confidenceBand: underwritingResult.confidenceBand,
      });
      aiMemo = memoResult.memo;
      aiRunId = memoResult.aiRunId;
    } catch (_e) {
      // AI enrichment is non-critical
    }

    // 7. Insert policy quote
    const expiresAt = new Date(Date.now() + QUOTE_TTL_MS);
    const quote = await policyQuoteRepo.create(ctx.db, {
      id: quoteId,
      poolId: input.poolId,
      coverageType: input.coverageType,
      flightNumber: input.flightNumber,
      airline: input.airline,
      origin: input.origin,
      destination: input.destination,
      departureDate: input.departureDate,
      triggerThresholdMinutes: input.triggerThresholdMinutes,
      requestedPayout: String(input.requestedPayout),
      probabilityOfTrigger: String(underwritingResult.probabilityOfTrigger),
      expectedLoss: String(underwritingResult.expectedLoss),
      riskLoad: String(underwritingResult.riskLoad),
      expenseLoad: String(underwritingResult.expenseLoad),
      bufferLoad: String(underwritingResult.bufferLoad),
      premium: String(underwritingResult.premium),
      recommendation: underwritingResult.recommendation,
      confidenceBand: underwritingResult.confidenceBand,
      reserveImpactJson: underwritingResult.reserveImpact,
      driversJson: underwritingResult.drivers,
      warningsJson: underwritingResult.warnings,
      memoMarkdown: aiMemo,
      status: 'pending',
      expiresAt,
    });

    // 8. Insert underwriting decision
    await ctx.db.insert(underwritingDecisions).values({
      id: randomUUID(),
      quoteId,
      recommendation: underwritingResult.recommendation,
      riskFeaturesJson: {
        probabilityOfTrigger: underwritingResult.probabilityOfTrigger,
        expectedLoss: underwritingResult.expectedLoss,
        reserveImpact: underwritingResult.reserveImpact,
        drivers: underwritingResult.drivers,
      },
      memoMarkdown: aiMemo,
      aiRunId,
    } satisfies UnderwritingDecisionInsert);

    // 9. Emit event
    const domainQuote = mapQuote(quote);
    await ctx.eventBus.emit(quoteGenerated(domainQuote));

    return { ...domainQuote, underwritingResult };
  },

  /**
   * Get a quote by ID.
   */
  async getQuote(ctx: ServiceContext, id: string): Promise<PolicyQuote> {
    const quote = await policyQuoteRepo.getById(ctx.db, id);
    if (!quote) throw new NotFoundError('PolicyQuote', id);
    return mapQuote(quote);
  },

  /**
   * Accept a pending quote (must not be expired).
   */
  async acceptQuote(
    ctx: ServiceContext,
    id: string,
    policyholderId?: string,
  ): Promise<PolicyQuote> {
    const quote = await policyQuoteRepo.getById(ctx.db, id);
    if (!quote) throw new NotFoundError('PolicyQuote', id);

    if (quote.status !== 'pending') {
      throw new ValidationError(`Quote is not pending (status: ${quote.status})`);
    }

    if (quote.expiresAt && new Date(quote.expiresAt as unknown as string) < new Date()) {
      await policyQuoteRepo.updateStatus(ctx.db, id, 'expired');
      throw new ValidationError('Quote has expired');
    }

    const updated = await policyQuoteRepo.updateStatus(ctx.db, id, 'accepted');
    const domainQuote = mapQuote(updated);

    await ctx.eventBus.emit(
      quoteAccepted(id, policyholderId ?? 'unknown'),
    );

    return domainQuote;
  },
};

// ---------------------------------------------------------------------------
// Mapper
// ---------------------------------------------------------------------------

function mapQuote(row: Record<string, unknown>): PolicyQuote {
  return {
    id: row.id as string,
    poolId: row.poolId as string,
    coverageType: row.coverageType as PolicyQuote['coverageType'],
    flightNumber: row.flightNumber as string,
    airline: row.airline as string,
    origin: row.origin as string,
    destination: row.destination as string,
    departureDate: row.departureDate as string,
    triggerThresholdMinutes: Number(row.triggerThresholdMinutes),
    requestedPayout: Number(row.requestedPayout),
    probabilityOfTrigger: Number(row.probabilityOfTrigger),
    expectedLoss: Number(row.expectedLoss),
    riskLoad: Number(row.riskLoad),
    expenseLoad: Number(row.expenseLoad),
    bufferLoad: Number(row.bufferLoad),
    premium: Number(row.premium),
    recommendation: row.recommendation as PolicyQuote['recommendation'],
    confidenceBand: row.confidenceBand as PolicyQuote['confidenceBand'],
    reserveImpact: (row.reserveImpactJson ?? row.reserveImpact) as PolicyQuote['reserveImpact'],
    drivers: (row.driversJson ?? row.drivers ?? []) as string[],
    warnings: (row.warningsJson ?? row.warnings ?? []) as string[],
    memoMarkdown: row.memoMarkdown as string,
    status: row.status as PolicyQuote['status'],
    expiresAt: row.expiresAt as Date,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
