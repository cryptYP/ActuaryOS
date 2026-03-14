import type { ILiquidAdapter, LiquidQuoteParams, LiquidQuoteResult, LiquidExecutionResult, LiquidMarketSnapshot } from '../interfaces/liquid-adapter.js';
import { generateId } from '@actuaryos/types';

const EXCHANGE_RATES: Record<string, number> = {
  'RLUSD/USDC': 1.001,
  'USDC/RLUSD': 0.999,
  'RLUSD/XRP': 0.42,
  'XRP/RLUSD': 2.38,
  'RLUSD/USD': 1.0,
  'USD/RLUSD': 1.0,
};

export class MockLiquidAdapter implements ILiquidAdapter {
  private quotes: Map<string, LiquidQuoteResult> = new Map();

  async quoteDeployment(params: LiquidQuoteParams): Promise<LiquidQuoteResult> {
    const pair = `${params.fromAsset}/${params.toAsset}`;
    const baseRate = EXCHANGE_RATES[pair] ?? 1.0;
    const slippage = 0.001 + Math.random() * 0.004; // 0.1% - 0.5%
    const effectiveRate = baseRate * (1 - slippage);
    const outputAmount = params.amount * effectiveRate;

    const quote: LiquidQuoteResult = {
      quoteId: generateId(),
      fromAsset: params.fromAsset,
      toAsset: params.toAsset,
      inputAmount: params.amount,
      outputAmount: Math.round(outputAmount * 100) / 100,
      exchangeRate: effectiveRate,
      slippage,
      expiresAt: new Date(Date.now() + 30_000),
    };

    this.quotes.set(quote.quoteId, quote);
    return quote;
  }

  async execute(quoteId: string): Promise<LiquidExecutionResult> {
    const quote = this.quotes.get(quoteId);
    return {
      executionId: generateId(),
      status: 'confirmed',
      executedAmount: quote?.outputAmount ?? 0,
      slippage: quote?.slippage ?? 0.002,
      txId: `liq_tx_${generateId()}`,
    };
  }

  async unwind(params: LiquidQuoteParams): Promise<LiquidQuoteResult> {
    return this.quoteDeployment({
      fromAsset: params.toAsset,
      toAsset: params.fromAsset,
      amount: params.amount,
    });
  }

  async marketSnapshot(asset: string): Promise<LiquidMarketSnapshot> {
    const prices: Record<string, number> = {
      RLUSD: 1.0,
      USDC: 1.0,
      XRP: 0.42,
      USD: 1.0,
    };

    return {
      asset,
      price: prices[asset] ?? 1.0,
      volume24h: 1_500_000 + Math.random() * 500_000,
      timestamp: new Date(),
    };
  }
}
