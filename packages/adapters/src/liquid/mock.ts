import type {
  LiquidAdapter,
  LiquidDeploymentQuoteParams,
  LiquidDeploymentQuote,
  LiquidDeploymentResult,
  LiquidUnwindQuoteParams,
  LiquidUnwindQuote,
  LiquidUnwindResult,
  LiquidExecutionStatus,
  LiquidMarketSnapshot,
} from "@actuaryos/types";
import { ExecutionStatus } from "@actuaryos/types";

export class MockLiquidAdapter implements LiquidAdapter {
  private quoteCounter = 0;
  private executionCounter = 0;
  private deploymentQuotes = new Map<string, LiquidDeploymentQuote & { params: LiquidDeploymentQuoteParams }>();
  private unwindQuotes = new Map<string, LiquidUnwindQuote & { params: LiquidUnwindQuoteParams }>();
  private executions = new Map<string, LiquidExecutionStatus>();

  async quoteReserveDeployment(
    params: LiquidDeploymentQuoteParams
  ): Promise<LiquidDeploymentQuote> {
    this.quoteCounter += 1;
    const quoteId = `DEPLOY_QUOTE_${String(this.quoteCounter).padStart(4, "0")}`;
    const estimatedCost = params.notional * 0.002;
    const estimatedSlippage = params.notional * 0.001;
    const liquidityWarning =
      params.notional > 50000
        ? "High notional may exceed available liquidity"
        : "";

    const estimatedYield =
      params.strategy === "conservative"
        ? params.notional * 0.035
        : params.strategy === "balanced"
          ? params.notional * 0.062
          : params.notional * 0.118;

    const quote: LiquidDeploymentQuote = {
      quoteId,
      notional: params.notional,
      estimatedCost,
      estimatedSlippage,
      estimatedYield,
      liquidityWarning,
      expiresAt: new Date(Date.now() + 5 * 60 * 1000),
    };

    this.deploymentQuotes.set(quoteId, { ...quote, params });
    return quote;
  }

  async executeReserveDeployment(
    quoteId: string
  ): Promise<LiquidDeploymentResult> {
    const quote = this.deploymentQuotes.get(quoteId);
    if (!quote) {
      throw new Error(`Deployment quote not found: ${quoteId}`);
    }

    this.executionCounter += 1;
    const executionId = `DEPLOY_EXEC_${String(this.executionCounter).padStart(4, "0")}`;
    const txHash = `MOCK_LIQUID_TX_${this.executionCounter}`;

    const result: LiquidDeploymentResult = {
      executionId,
      executedNotional: quote.notional,
      actualCost: quote.estimatedCost * 1.01, // slight variance
      actualSlippage: quote.estimatedSlippage * 0.98,
      status: ExecutionStatus.COMPLETED,
      txHash,
    };

    this.executions.set(executionId, {
      executionId,
      status: ExecutionStatus.COMPLETED,
      executedNotional: result.executedNotional,
      txHash,
      completedAt: new Date(),
    });

    return result;
  }

  async quoteReserveUnwind(
    params: LiquidUnwindQuoteParams
  ): Promise<LiquidUnwindQuote> {
    this.quoteCounter += 1;
    const quoteId = `UNWIND_QUOTE_${String(this.quoteCounter).padStart(4, "0")}`;
    const estimatedSlippage = params.notional * 0.0015;
    const estimatedProceeds = params.notional - estimatedSlippage;
    const liquidityWarning =
      params.notional > 50000
        ? "High unwind may impact pool liquidity"
        : "";

    const quote: LiquidUnwindQuote = {
      quoteId,
      notional: params.notional,
      estimatedProceeds,
      estimatedSlippage,
      liquidityWarning,
      expiresAt: new Date(Date.now() + 5 * 60 * 1000),
    };

    this.unwindQuotes.set(quoteId, { ...quote, params });
    return quote;
  }

  async executeReserveUnwind(quoteId: string): Promise<LiquidUnwindResult> {
    const quote = this.unwindQuotes.get(quoteId);
    if (!quote) {
      throw new Error(`Unwind quote not found: ${quoteId}`);
    }

    this.executionCounter += 1;
    const executionId = `UNWIND_EXEC_${String(this.executionCounter).padStart(4, "0")}`;
    const txHash = `MOCK_LIQUID_TX_${this.executionCounter}`;

    const result: LiquidUnwindResult = {
      executionId,
      executedNotional: quote.notional,
      actualProceeds: quote.estimatedProceeds * 0.999,
      actualSlippage: quote.estimatedSlippage * 1.02,
      status: ExecutionStatus.COMPLETED,
      txHash,
    };

    this.executions.set(executionId, {
      executionId,
      status: ExecutionStatus.COMPLETED,
      executedNotional: result.executedNotional,
      txHash,
      completedAt: new Date(),
    });

    return result;
  }

  async getExecutionStatus(
    executionId: string
  ): Promise<LiquidExecutionStatus> {
    const status = this.executions.get(executionId);
    if (!status) {
      throw new Error(`Execution not found: ${executionId}`);
    }
    return status;
  }

  async getMarketSnapshot(): Promise<LiquidMarketSnapshot> {
    return {
      timestamp: new Date(),
      totalLiquidity: 1_000_000,
      availableLiquidity: 750_000,
      utilizationRate: 0.25,
      currentYield: 0.052,
      volatility: 0.08,
    };
  }
}
