import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';
import { generateUnderwritingMemo, generateReserveMemo } from '@actuaryos/ai';
import { runAllStressTests, computeReserveSufficiency } from '@actuaryos/actuarial';

export class AiService {
  constructor(private ctx: ServiceContext) {}

  async generateUnderwritingAnalysis(quoteId: string) {
    const quote = await this.ctx.repos.policy.findQuoteById(quoteId);
    if (!quote) throw new Error(`Quote ${quoteId} not found`);

    const reserve = await this.ctx.repos.reserve.findByPoolId(quote.poolId);

    const aiRunId = generateId(idPrefixes.aiRun);
    await this.ctx.repos.ai.createRun({
      id: aiRunId,
      type: 'UNDERWRITING_MEMO',
      provider: this.ctx.ai.reasoning.name,
      model: 'default',
    });

    const currentSufficiency = reserve
      ? computeReserveSufficiency(reserve.availableAmount, reserve.outstandingLiabilities)
      : Infinity;

    const memo = await generateUnderwritingMemo(this.ctx.ai.reasoning, {
      coverageType: quote.coverageType,
      inputData: quote.inputData as Record<string, unknown>,
      features: (quote.extractedFeatures as Record<string, unknown>) ?? {},
      probability: quote.delayProbability ?? 0,
      premium: quote.premium ?? 0,
      expectedLoss: quote.expectedLoss ?? 0,
      concentrationScore: quote.concentrationScore ?? 0,
      reserveImpact: {
        currentSufficiency,
        postPolicySufficiency: currentSufficiency,
      },
    });

    await this.ctx.repos.ai.createArtifact({
      id: generateId(idPrefixes.aiArtifact),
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

    return { aiRunId, memo: memo.memo };
  }

  async generateReserveAnalysis(poolId: string) {
    const pool = await this.ctx.repos.pool.findById(poolId);
    if (!pool) throw new Error(`Pool ${poolId} not found`);

    const reserve = await this.ctx.repos.reserve.findByPoolId(poolId);
    if (!reserve) throw new Error(`Reserve not found for pool ${poolId}`);

    const metrics = await this.ctx.repos.pool.getMetrics(poolId);
    const sufficiency = computeReserveSufficiency(reserve.availableAmount, reserve.outstandingLiabilities);

    const stressResults = runAllStressTests({
      availableReserves: reserve.availableAmount,
      outstandingLiabilities: reserve.outstandingLiabilities,
      activePolicyCount: metrics.policies._count,
      averageClaimAmount: metrics.claims._count > 0
        ? (metrics.claims._sum.approvedAmount ?? 0) / metrics.claims._count
        : 0,
      historicalLossRatio: 0.3,
    });

    const aiRunId = generateId(idPrefixes.aiRun);
    await this.ctx.repos.ai.createRun({
      id: aiRunId,
      type: 'RESERVE_MEMO',
      provider: this.ctx.ai.reasoning.name,
      model: 'default',
    });

    const memo = await generateReserveMemo(this.ctx.ai.reasoning, {
      poolName: pool.name,
      reserves: {
        totalDeposits: reserve.totalDeposits,
        locked: reserve.lockedAmount,
        available: reserve.availableAmount,
        liabilities: reserve.outstandingLiabilities,
      },
      sufficiencyRatio: sufficiency,
      activePolicies: metrics.policies._count,
      totalPremiums: metrics.policies._sum.premium ?? 0,
      stressResults: stressResults.map((r) => ({
        scenario: r.scenario.name,
        reserveAfter: r.reserveAfterStress,
        breaches: r.breachesThreshold,
      })),
    });

    await this.ctx.repos.ai.createArtifact({
      id: generateId(idPrefixes.aiArtifact),
      aiRunId,
      artifactType: 'reserve_memo',
      content: memo.memo,
    });

    await this.ctx.repos.ai.completeRun(aiRunId, {
      status: 'COMPLETED',
      inputTokens: memo.inputTokens,
      outputTokens: memo.outputTokens,
      durationMs: memo.durationMs,
    });

    return { aiRunId, memo: memo.memo };
  }

  async getAiRun(id: string) {
    return this.ctx.repos.ai.findRunById(id);
  }
}
