// ---------------------------------------------------------------------------
// LiquidReserveService — surplus capital deployment to Liquid Network
// ---------------------------------------------------------------------------

import { randomUUID } from 'crypto';
import {
  reserveAccountRepo,
  reserveRebalanceIntentRepo,
  reserveExecutionRepo,
  poolRepo,
} from '@actuaryos/data';
import { reserveQuoted, reserveExecuted } from '@actuaryos/types';
import type {
  ReserveQuote,
  ReserveRebalanceIntent,
  ReserveExecution,
} from '@actuaryos/types';
import type { ReserveQuoteRequest } from '@actuaryos/types';
import type { ServiceContext } from './context';
import { NotFoundError, ValidationError, InsufficientReserveError } from './errors';
import { calculateSolvencyBuffer } from '@actuaryos/actuarial';

const QUOTE_TTL_MS = 5 * 60 * 1000; // 5 minutes

export const LiquidReserveService = {
  /**
   * Quote a reserve deployment — calculate surplus and get Liquid quote.
   */
  async quoteDeployment(
    ctx: ServiceContext,
    input: ReserveQuoteRequest,
  ): Promise<ReserveQuote> {
    // 1. Get pool reserve account
    const account = await reserveAccountRepo.getByPoolId(ctx.db, input.poolId);
    if (!account) throw new NotFoundError('ReserveAccount', input.poolId);

    // 2. Get pool for reserve minimum
    const pool = await poolRepo.getById(ctx.db, input.poolId);
    if (!pool) throw new NotFoundError('Pool', input.poolId);

    const available = Number(account.availableBalance);
    const reserveMinimum = Number(pool.reserveMinimum);
    const surplus = available - reserveMinimum;

    // 3. Validate notional <= surplus
    if (input.notional > surplus) {
      throw new InsufficientReserveError(input.notional, surplus);
    }

    // 4. Get Liquid deployment quote from adapter
    const liquidQuote = await ctx.adapters.liquid.quoteReserveDeployment({
      poolId: input.poolId,
      notional: input.notional,
      strategy: 'conservative',
    });

    // 5. Calculate post-action metrics
    const postAvailable = available - input.notional;
    const locked = Number(account.lockedBalance);
    const postReserveRatio = locked > 0 ? postAvailable / locked : 999;
    const postSolvencyBuffer = calculateSolvencyBuffer(postAvailable + locked, locked);

    // 6. Insert rebalance intent
    const intentId = randomUUID();
    const intent = await reserveRebalanceIntentRepo.create(ctx.db, {
      id: intentId,
      poolId: input.poolId,
      action: input.action,
      quotedNotional: String(input.notional),
      estimatedCost: String(liquidQuote.estimatedCost),
      estimatedSlippage: String(liquidQuote.estimatedSlippage),
      liquidityWarning: liquidQuote.liquidityWarning ? true : false,
      postActionReserveRatio: String(postReserveRatio),
      postActionSolvencyBuffer: String(postSolvencyBuffer),
      rationale: `Deploying ${input.notional} surplus to Liquid Network`,
      status: 'pending',
      expiresAt: new Date(Date.now() + QUOTE_TTL_MS),
    });

    const domainIntent = mapRebalanceIntent(intent);
    await ctx.eventBus.emit(reserveQuoted(domainIntent));

    return {
      quoteId: intentId,
      poolId: input.poolId,
      action: input.action,
      availableCapital: available,
      requiredReserveFloor: reserveMinimum,
      surplusCapital: surplus,
      quotedNotional: input.notional,
      estimatedCost: liquidQuote.estimatedCost,
      estimatedSlippage: liquidQuote.estimatedSlippage,
      liquidityWarning: liquidQuote.liquidityWarning,
      postActionReserveRatio: postReserveRatio,
      postActionSolvencyBuffer: postSolvencyBuffer,
      rationale: `Deploying ${input.notional} surplus to Liquid Network`,
    };
  },

  /**
   * Execute a quoted deployment.
   */
  async executeDeployment(
    ctx: ServiceContext,
    quoteId: string,
  ): Promise<ReserveExecution> {
    // 1. Get rebalance intent
    const intent = await reserveRebalanceIntentRepo.getById(ctx.db, quoteId);
    if (!intent) throw new NotFoundError('ReserveRebalanceIntent', quoteId);

    if ((intent.status as string) !== 'pending') {
      throw new ValidationError(`Rebalance intent is not pending (status: ${intent.status})`);
    }

    // Check expiry
    if (intent.expiresAt && new Date(intent.expiresAt as unknown as string) < new Date()) {
      await reserveRebalanceIntentRepo.updateStatus(ctx.db, quoteId, 'failed');
      throw new ValidationError('Rebalance quote has expired');
    }

    // 2. Execute via Liquid adapter
    await reserveRebalanceIntentRepo.updateStatus(ctx.db, quoteId, 'executing');

    const result = await ctx.adapters.liquid.executeReserveDeployment(quoteId);

    // 3. Update reserve account
    const account = await reserveAccountRepo.getByPoolId(ctx.db, intent.poolId as string);
    if (account) {
      const newAvailable = Number(account.availableBalance) - result.executedNotional;
      await reserveAccountRepo.updateBalances(ctx.db, account.id as string, {
        availableBalance: String(Math.max(0, newAvailable)),
      });
    }

    // 4. Insert reserve execution record
    const executionId = randomUUID();
    const execution = await reserveExecutionRepo.create(ctx.db, {
      id: executionId,
      rebalanceIntentId: quoteId,
      executedNotional: String(result.executedNotional),
      actualCost: String(result.actualCost),
      actualSlippage: String(result.actualSlippage),
      status: result.status,
    });

    // 5. Update intent status
    await reserveRebalanceIntentRepo.updateStatus(ctx.db, quoteId, 'completed');

    const domainExecution = mapExecution(execution);
    await ctx.eventBus.emit(reserveExecuted(domainExecution));

    return domainExecution;
  },

  /**
   * Quote an unwind (reverse of deployment).
   */
  async quoteUnwind(
    ctx: ServiceContext,
    input: ReserveQuoteRequest,
  ): Promise<ReserveQuote> {
    const account = await reserveAccountRepo.getByPoolId(ctx.db, input.poolId);
    if (!account) throw new NotFoundError('ReserveAccount', input.poolId);

    const pool = await poolRepo.getById(ctx.db, input.poolId);
    if (!pool) throw new NotFoundError('Pool', input.poolId);

    const liquidQuote = await ctx.adapters.liquid.quoteReserveUnwind({
      poolId: input.poolId,
      notional: input.notional,
    });

    const available = Number(account.availableBalance);
    const locked = Number(account.lockedBalance);
    const postAvailable = available + liquidQuote.estimatedProceeds;
    const postReserveRatio = locked > 0 ? postAvailable / locked : 999;
    const postSolvencyBuffer = calculateSolvencyBuffer(postAvailable + locked, locked);

    const intentId = randomUUID();
    await reserveRebalanceIntentRepo.create(ctx.db, {
      id: intentId,
      poolId: input.poolId,
      action: 'unwind',
      quotedNotional: String(input.notional),
      estimatedCost: String(0),
      estimatedSlippage: String(liquidQuote.estimatedSlippage),
      liquidityWarning: liquidQuote.liquidityWarning ? true : false,
      postActionReserveRatio: String(postReserveRatio),
      postActionSolvencyBuffer: String(postSolvencyBuffer),
      rationale: `Unwinding ${input.notional} from Liquid Network`,
      status: 'pending',
      expiresAt: new Date(Date.now() + QUOTE_TTL_MS),
    });

    return {
      quoteId: intentId,
      poolId: input.poolId,
      action: 'unwind',
      availableCapital: available,
      requiredReserveFloor: Number(pool.reserveMinimum),
      surplusCapital: available - Number(pool.reserveMinimum),
      quotedNotional: input.notional,
      estimatedCost: 0,
      estimatedSlippage: liquidQuote.estimatedSlippage,
      liquidityWarning: liquidQuote.liquidityWarning,
      postActionReserveRatio: postReserveRatio,
      postActionSolvencyBuffer: postSolvencyBuffer,
      rationale: `Unwinding ${input.notional} from Liquid Network`,
    };
  },
};

// ---------------------------------------------------------------------------
// Mappers
// ---------------------------------------------------------------------------

function mapRebalanceIntent(row: Record<string, unknown>): ReserveRebalanceIntent {
  return {
    id: row.id as string,
    poolId: row.poolId as string,
    action: row.action as ReserveRebalanceIntent['action'],
    quotedNotional: Number(row.quotedNotional),
    estimatedCost: Number(row.estimatedCost),
    estimatedSlippage: Number(row.estimatedSlippage),
    liquidityWarning: String(row.liquidityWarning),
    postActionReserveRatio: Number(row.postActionReserveRatio),
    postActionSolvencyBuffer: Number(row.postActionSolvencyBuffer),
    rationale: row.rationale as string,
    status: row.status as ReserveRebalanceIntent['status'],
    expiresAt: row.expiresAt as Date,
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}

function mapExecution(row: Record<string, unknown>): ReserveExecution {
  return {
    id: row.id as string,
    rebalanceIntentId: row.rebalanceIntentId as string,
    executedNotional: Number(row.executedNotional),
    actualCost: Number(row.actualCost),
    actualSlippage: Number(row.actualSlippage),
    status: row.status as ReserveExecution['status'],
    createdAt: row.createdAt as Date,
    updatedAt: row.updatedAt as Date,
  };
}
