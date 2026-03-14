import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, PoolStatus } from '@actuaryos/types';
import {
  computePremium,
  computeConcentrationScore,
  lookupDelayProbability,
  getSeasonFromDate,
  computeReserveSufficiency,
  computePostPolicySufficiency,
  getSufficiencyLevel,
} from '@actuaryos/actuarial';
import { extractFlightFeatures, generateUnderwritingMemo } from '@actuaryos/ai';

export class QuoteService {
  constructor(private ctx: ServiceContext) {}

  async generateQuote(data: {
    poolId: string;
    coverageType: string;
    coverageAmount: number;
    inputData: Record<string, unknown>;
  }, userId?: string) {
    const pool = await this.ctx.repos.pool.findById(data.poolId);
    if (!pool) throw new Error(`Pool ${data.poolId} not found`);
    if (pool.status !== PoolStatus.ACTIVE) throw new Error(`Pool ${data.poolId} is not active`);

    const quoteId = generateId(idPrefixes.quote);

    // Step 1: Create initial quote record
    await this.ctx.repos.policy.createQuote({
      id: quoteId,
      poolId: data.poolId,
      coverageType: data.coverageType,
      coverageAmount: data.coverageAmount,
      inputData: data.inputData,
    });

    // Step 2: Extract structured features via AI (Gemini/mock)
    let features: Record<string, unknown>;
    try {
      const extraction = await extractFlightFeatures(this.ctx.ai.extraction, data.inputData);
      features = extraction.features as unknown as Record<string, unknown>;
    } catch {
      features = data.inputData;
    }

    // Step 3: Look up delay probability
    const route = (features.route as string) ?? `${features.origin}-${features.destination}`;
    const airline = (features.airline as string) ?? '';
    const season = (features.season as string) ?? getSeasonFromDate((features.departureDate as string) ?? new Date().toISOString());
    const delayProbability = lookupDelayProbability({ route, airline, season });

    // Step 4: Compute concentration score
    const activePolicies = await this.ctx.repos.policy.findActivePoliciesByPool(data.poolId);
    const sameRouteCount = activePolicies.filter((p) => {
      const pd = p.policyData as Record<string, unknown>;
      return pd?.route === route || `${pd?.origin}-${pd?.destination}` === route;
    }).length;
    const concentrationScore = computeConcentrationScore({
      sameRouteCount,
      sameAirlineCount: activePolicies.filter((p) => (p.policyData as Record<string, unknown>)?.airline === airline).length,
      sameDayCount: activePolicies.filter((p) => (p.policyData as Record<string, unknown>)?.departureDate === features.departureDate).length,
      totalPolicies: activePolicies.length,
    });

    // Step 5: Compute premium
    const pricing = computePremium({
      delayProbability,
      expectedPayoutAmount: data.coverageAmount,
      coverageAmount: data.coverageAmount,
      riskLoadPercent: pool.riskLoadPercent,
      expenseLoadPercent: pool.expenseLoadPercent,
      bufferLoadPercent: pool.bufferLoadPercent,
      concentrationScore,
    });

    // Step 6: Compute reserve impact
    const reserve = await this.ctx.repos.reserve.findByPoolId(data.poolId);
    const currentSufficiency = reserve
      ? computeReserveSufficiency(reserve.availableAmount, reserve.outstandingLiabilities)
      : Infinity;
    const postPolicy = reserve
      ? computePostPolicySufficiency(reserve.availableAmount, reserve.outstandingLiabilities, data.coverageAmount)
      : { ratio: Infinity, level: 'healthy' as const, canUnderwrite: true };

    const reserveImpact = {
      currentSufficiency,
      postPolicySufficiency: postPolicy.ratio,
      postPolicyLevel: postPolicy.level,
      canUnderwrite: postPolicy.canUnderwrite,
    };

    // Step 7: Determine recommendation
    let recommendation: 'APPROVED' | 'REVIEW' | 'DECLINED';
    if (!postPolicy.canUnderwrite) {
      recommendation = 'DECLINED';
    } else if (postPolicy.level === 'warning') {
      recommendation = 'REVIEW';
    } else {
      recommendation = 'APPROVED';
    }

    // Step 8: Generate underwriting memo via AI (Anthropic/mock)
    let memoId: string | null = null;
    try {
      const aiRunId = generateId(idPrefixes.aiRun);
      await this.ctx.repos.ai.createRun({
        id: aiRunId,
        type: 'UNDERWRITING_MEMO',
        provider: this.ctx.ai.reasoning.name,
        model: 'default',
      });

      const memo = await generateUnderwritingMemo(this.ctx.ai.reasoning, {
        coverageType: data.coverageType,
        inputData: data.inputData,
        features,
        probability: delayProbability,
        premium: pricing.grossPremium,
        expectedLoss: pricing.expectedLoss,
        concentrationScore,
        reserveImpact: {
          currentSufficiency,
          postPolicySufficiency: postPolicy.ratio,
        },
      });

      const artifactId = generateId(idPrefixes.aiArtifact);
      await this.ctx.repos.ai.createArtifact({
        id: artifactId,
        aiRunId,
        artifactType: 'underwriting_memo',
        content: memo.memo,
      });

      await this.ctx.repos.ai.completeRun(aiRunId, {
        status: 'COMPLETED',
        inputTokens: memo.inputTokens,
        outputTokens: memo.outputTokens,
        durationMs: memo.durationMs,
      });

      memoId = aiRunId;
    } catch (err) {
      console.warn('AI memo generation failed, continuing without memo:', err);
    }

    // Step 9: Update quote record
    const updatedQuote = await this.ctx.repos.policy.updateQuote(quoteId, {
      extractedFeatures: features,
      delayProbability,
      concentrationScore,
      expectedLoss: pricing.expectedLoss,
      riskLoad: pricing.riskLoad,
      premium: pricing.grossPremium,
      recommendation,
      status: recommendation,
      reserveImpact,
      memoId,
      expiresAt: new Date(Date.now() + 24 * 60 * 60 * 1000), // 24h
    });

    // Step 10: Audit log
    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'QUOTE_GENERATED',
      entityType: 'PolicyQuote',
      entityId: quoteId,
      userId,
      metadata: {
        premium: pricing.grossPremium,
        recommendation,
        delayProbability,
        concentrationScore,
      },
    });

    return updatedQuote;
  }

  async getQuote(id: string) {
    return this.ctx.repos.policy.findQuoteById(id);
  }
}
