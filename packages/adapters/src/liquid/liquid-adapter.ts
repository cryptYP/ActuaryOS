import type { ILiquidAdapter, LiquidQuoteParams, LiquidQuoteResult, LiquidExecutionResult, LiquidMarketSnapshot } from '../interfaces/liquid-adapter.js';
import { MockLiquidAdapter } from './mock-liquid-adapter.js';

export class LiquidAdapter implements ILiquidAdapter {
  private fallback: MockLiquidAdapter;

  constructor(_apiKey: string, _apiUrl: string) {
    this.fallback = new MockLiquidAdapter();
    console.info('Liquid SDK: initialized with fallback to mock (SDK integration pending)');
  }

  async quoteDeployment(params: LiquidQuoteParams): Promise<LiquidQuoteResult> {
    console.info('Liquid SDK: attempting real quote...');
    // Fall back to mock for now
    return this.fallback.quoteDeployment(params);
  }

  async execute(quoteId: string): Promise<LiquidExecutionResult> {
    console.info('Liquid SDK: attempting real execution...');
    return this.fallback.execute(quoteId);
  }

  async unwind(params: LiquidQuoteParams): Promise<LiquidQuoteResult> {
    console.info('Liquid SDK: attempting real unwind...');
    return this.fallback.unwind(params);
  }

  async marketSnapshot(asset: string): Promise<LiquidMarketSnapshot> {
    console.info('Liquid SDK: attempting real market snapshot...');
    return this.fallback.marketSnapshot(asset);
  }
}
