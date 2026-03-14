// ---------------------------------------------------------------------------
// AiOrchestrationService — coordinates Gemini + Anthropic for memo generation
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  aiRunRepo,
  aiArtifacts,
  type AiArtifactInsert,
} from '@actuaryos/data';
import { aiMemoGenerated } from '@actuaryos/types';
import {
  underwritingMemoPrompt,
  reserveMemoPrompt,
  claimsMemoPrompt,
  featureExtractionPrompt,
} from '@actuaryos/ai';
import type { AiRun } from '@actuaryos/types';
import type { ServiceContext } from './context';

interface MemoResult {
  memo: string;
  aiRunId: string;
}

export const AiOrchestrationService = {
  /**
   * Generate underwriting memo using Gemini for feature extraction
   * and Anthropic for narrative memo.
   */
  async underwrite(
    ctx: ServiceContext,
    applicationData: {
      quoteId: string;
      poolId: string;
      coverageType: string;
      flightNumber: string;
      airline: string;
      route: string;
      departureDate: string;
      probability: number;
      expectedLoss: number;
      premium: number;
      reserveSufficiencyBefore: number;
      reserveSufficiencyAfter: number;
      solvencyBufferBefore: number;
      solvencyBufferAfter: number;
      concentrationScore: number;
      drivers: string[];
      warnings: string[];
      recommendation: string;
      confidenceBand: string;
    },
  ): Promise<MemoResult> {
    const startTime = Date.now();

    // 1. Create AiRun record
    const aiRunId = randomUUID();
    await aiRunRepo.create(ctx.db, {
      id: aiRunId,
      type: 'underwriting',
      status: 'running',
      inputJson: applicationData as unknown as Record<string, unknown>,
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: 0,
      durationMs: 0,
    });

    let memo: string;
    let totalTokens = 0;

    try {
      // 2. Call Gemini for feature extraction (structured data enrichment)
      let _features: unknown = null;
      try {
        const geminiResult = await ctx.adapters.gemini.generateStructured({
          prompt: featureExtractionPrompt(JSON.stringify(applicationData)),
          systemPrompt: 'Extract structured features for underwriting analysis.',
          schema: {
            type: 'object',
            properties: {
              riskCategory: { type: 'string' },
              seasonalRisk: { type: 'string' },
              routeComplexity: { type: 'string' },
            },
          },
        });
        _features = geminiResult.data;
        totalTokens += geminiResult.tokensUsed;
      } catch (_e) {
        // Gemini enrichment is optional
      }

      // 3. Call Anthropic for underwriting memo
      const memoResult = await ctx.adapters.anthropic.generateMemo({
        context: applicationData as unknown as Record<string, unknown>,
        memoType: 'underwriting',
        systemPrompt: underwritingMemoPrompt(applicationData),
        temperature: 0.3,
        maxTokens: 2000,
      });

      memo = memoResult.markdown;
      totalTokens += memoResult.tokensUsed;
    } catch (e) {
      // Update AiRun as failed
      const durationMs = Date.now() - startTime;
      await aiRunRepo.update(ctx.db, aiRunId, {
        status: 'failed',
        durationMs,
        outputJson: { error: (e as Error).message },
      });
      throw e;
    }

    // 4. Update AiRun (status=completed)
    const durationMs = Date.now() - startTime;
    await aiRunRepo.update(ctx.db, aiRunId, {
      status: 'completed',
      tokensUsed: totalTokens,
      durationMs,
      outputJson: { memoLength: memo.length },
    });

    // 5. Create AiArtifact
    await ctx.db.insert(aiArtifacts).values({
      id: randomUUID(),
      aiRunId,
      type: 'underwriting_memo',
      contentMarkdown: memo,
    } satisfies AiArtifactInsert);

    // 6. Emit event
    const aiRun: AiRun = {
      id: aiRunId,
      type: 'underwriting',
      status: 'completed',
      inputJson: applicationData as unknown as Record<string, unknown>,
      outputJson: { memoLength: memo.length },
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: totalTokens,
      durationMs,
      createdAt: new Date(),
      updatedAt: new Date(),
    };
    await ctx.eventBus.emit(
      aiMemoGenerated(aiRun, memo, 'PolicyQuote', applicationData.quoteId),
    );

    return { memo, aiRunId };
  },

  /**
   * Generate reserve health memo.
   */
  async generateReserveMemo(
    ctx: ServiceContext,
    reserveState: {
      poolId: string;
      poolName: string;
      availableReserves: number;
      lockedReserves: number;
      reserveSufficiency: number;
      solvencyBuffer: number;
      lossRatio: number;
      activePolicies: number;
      totalLiabilities: number;
      scenarioResults: Array<{
        severity: string;
        stressedLiabilities: number;
        buffer: number;
      }>;
    },
  ): Promise<MemoResult> {
    const startTime = Date.now();
    const aiRunId = randomUUID();

    await aiRunRepo.create(ctx.db, {
      id: aiRunId,
      type: 'reserve_memo',
      status: 'running',
      inputJson: reserveState as unknown as Record<string, unknown>,
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: 0,
      durationMs: 0,
    });

    let memo: string;
    let totalTokens = 0;

    try {
      const memoResult = await ctx.adapters.anthropic.generateMemo({
        context: reserveState as unknown as Record<string, unknown>,
        memoType: 'reserve',
        systemPrompt: reserveMemoPrompt(reserveState),
        temperature: 0.3,
        maxTokens: 2000,
      });

      memo = memoResult.markdown;
      totalTokens = memoResult.tokensUsed;
    } catch (e) {
      const durationMs = Date.now() - startTime;
      await aiRunRepo.update(ctx.db, aiRunId, {
        status: 'failed',
        durationMs,
        outputJson: { error: (e as Error).message },
      });
      throw e;
    }

    const durationMs = Date.now() - startTime;
    await aiRunRepo.update(ctx.db, aiRunId, {
      status: 'completed',
      tokensUsed: totalTokens,
      durationMs,
      outputJson: { memoLength: memo.length },
    });

    await ctx.db.insert(aiArtifacts).values({
      id: randomUUID(),
      aiRunId,
      type: 'reserve_memo',
      contentMarkdown: memo,
    } satisfies AiArtifactInsert);

    const aiRun: AiRun = {
      id: aiRunId,
      type: 'reserve_memo',
      status: 'completed',
      inputJson: reserveState as unknown as Record<string, unknown>,
      outputJson: { memoLength: memo.length },
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: totalTokens,
      durationMs,
      createdAt: new Date(),
      updatedAt: new Date(),
    };
    await ctx.eventBus.emit(
      aiMemoGenerated(aiRun, memo, 'Pool', reserveState.poolId),
    );

    return { memo, aiRunId };
  },

  /**
   * Generate claims decision memo.
   */
  async generateClaimsMemo(
    ctx: ServiceContext,
    claimData: {
      policyId: string;
      flightNumber: string;
      triggerThreshold: number;
      actualDelay: number;
      triggerMet: boolean;
      payoutAmount: number;
      policyPremium: number;
      poolLossRatio: number;
    },
  ): Promise<MemoResult> {
    const startTime = Date.now();
    const aiRunId = randomUUID();

    await aiRunRepo.create(ctx.db, {
      id: aiRunId,
      type: 'claims_memo',
      status: 'running',
      inputJson: claimData as unknown as Record<string, unknown>,
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: 0,
      durationMs: 0,
    });

    let memo: string;
    let totalTokens = 0;

    try {
      const memoResult = await ctx.adapters.anthropic.generateMemo({
        context: claimData as unknown as Record<string, unknown>,
        memoType: 'claims',
        systemPrompt: claimsMemoPrompt(claimData),
        temperature: 0.3,
        maxTokens: 1500,
      });

      memo = memoResult.markdown;
      totalTokens = memoResult.tokensUsed;
    } catch (e) {
      const durationMs = Date.now() - startTime;
      await aiRunRepo.update(ctx.db, aiRunId, {
        status: 'failed',
        durationMs,
        outputJson: { error: (e as Error).message },
      });
      throw e;
    }

    const durationMs = Date.now() - startTime;
    await aiRunRepo.update(ctx.db, aiRunId, {
      status: 'completed',
      tokensUsed: totalTokens,
      durationMs,
      outputJson: { memoLength: memo.length },
    });

    await ctx.db.insert(aiArtifacts).values({
      id: randomUUID(),
      aiRunId,
      type: 'claims_memo',
      contentMarkdown: memo,
    } satisfies AiArtifactInsert);

    const aiRun: AiRun = {
      id: aiRunId,
      type: 'claims_memo',
      status: 'completed',
      inputJson: claimData as unknown as Record<string, unknown>,
      outputJson: { memoLength: memo.length },
      provider: 'anthropic',
      model: 'claude-3-haiku',
      tokensUsed: totalTokens,
      durationMs,
      createdAt: new Date(),
      updatedAt: new Date(),
    };
    await ctx.eventBus.emit(
      aiMemoGenerated(aiRun, memo, 'Claim', claimData.policyId),
    );

    return { memo, aiRunId };
  },
};
