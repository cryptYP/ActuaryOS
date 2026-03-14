export interface LiquidQuoteParams {
  fromAsset: string;
  toAsset: string;
  amount: number;
}

export interface LiquidQuoteResult {
  quoteId: string;
  fromAsset: string;
  toAsset: string;
  inputAmount: number;
  outputAmount: number;
  exchangeRate: number;
  slippage: number;
  expiresAt: Date;
}

export interface LiquidExecutionResult {
  executionId: string;
  status: 'confirmed' | 'pending' | 'failed';
  executedAmount: number;
  slippage: number;
  txId?: string;
}

export interface LiquidMarketSnapshot {
  asset: string;
  price: number;
  volume24h: number;
  timestamp: Date;
}

export interface ILiquidAdapter {
  quoteDeployment(params: LiquidQuoteParams): Promise<LiquidQuoteResult>;
  execute(quoteId: string): Promise<LiquidExecutionResult>;
  unwind(params: LiquidQuoteParams): Promise<LiquidQuoteResult>;
  marketSnapshot(asset: string): Promise<LiquidMarketSnapshot>;
}
