import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes, ExecutionStatus } from '@actuaryos/types';

export class LiquidReserveService {
  constructor(private ctx: ServiceContext) {}

  async quoteRebalance(data: {
    poolId: string;
    fromAsset: string;
    toAsset: string;
    amount: number;
    reason: string;
  }) {
    const quote = await this.ctx.adapters.liquid.quoteDeployment({
      fromAsset: data.fromAsset,
      toAsset: data.toAsset,
      amount: data.amount,
    });

    const rebalanceId = generateId(idPrefixes.rebalance);
    await this.ctx.repos.reserve.createRebalanceIntent({
      id: rebalanceId,
      poolId: data.poolId,
      fromAsset: data.fromAsset,
      toAsset: data.toAsset,
      amount: data.amount,
      reason: data.reason,
      liquidQuoteId: quote.quoteId,
    });

    return { rebalanceId, quote };
  }

  async executeRebalance(rebalanceId: string, userId?: string) {
    const rebalance = await this.ctx.repos.reserve.findRebalanceById(rebalanceId);
    if (!rebalance) throw new Error(`Rebalance ${rebalanceId} not found`);
    if (!rebalance.liquidQuoteId) throw new Error('No Liquid quote attached');

    const execution = await this.ctx.adapters.liquid.execute(rebalance.liquidQuoteId);

    const executionId = generateId(idPrefixes.execution);
    await this.ctx.repos.reserve.createExecution({
      id: executionId,
      rebalanceId,
      status: execution.status === 'confirmed' ? ExecutionStatus.CONFIRMED : ExecutionStatus.PENDING,
      executedAmount: execution.executedAmount,
      slippage: execution.slippage,
      liquidTxId: execution.txId,
      executedAt: execution.status === 'confirmed' ? new Date() : undefined,
    });

    await this.ctx.repos.reserve.updateRebalance(rebalanceId, {
      status: execution.status === 'confirmed' ? ExecutionStatus.CONFIRMED : ExecutionStatus.SUBMITTED,
    });

    await this.ctx.repos.audit.log({
      id: generateId(idPrefixes.audit),
      action: 'RESERVE_REBALANCED',
      entityType: 'ReserveRebalanceIntent',
      entityId: rebalanceId,
      userId,
      metadata: { executedAmount: execution.executedAmount, slippage: execution.slippage },
    });

    return { executionId, execution };
  }

  async getExecutions(poolId: string) {
    return this.ctx.repos.reserve.getExecutions(poolId);
  }
}
