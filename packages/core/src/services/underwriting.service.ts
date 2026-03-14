import type { ServiceContext } from '../context.js';
import { generateId, idPrefixes } from '@actuaryos/types';

export class UnderwritingService {
  constructor(private ctx: ServiceContext) {}

  async evaluateQuote(quoteId: string, userId?: string) {
    const quote = await this.ctx.repos.policy.findQuoteById(quoteId);
    if (!quote) throw new Error(`Quote ${quoteId} not found`);

    const decision = quote.recommendation ?? 'REVIEW';

    await this.ctx.repos.policy.createUnderwritingDecision({
      id: generateId(idPrefixes.underwriting),
      quoteId,
      decision: decision as string,
      reasoning: `Automated underwriting decision based on reserve sufficiency and risk assessment. Recommendation: ${decision}`,
    });

    return { quoteId, decision };
  }

  async overrideDecision(quoteId: string, newDecision: string, reason: string, userId: string) {
    const quote = await this.ctx.repos.policy.findQuoteById(quoteId);
    if (!quote) throw new Error(`Quote ${quoteId} not found`);

    await this.ctx.repos.policy.createUnderwritingDecision({
      id: generateId(idPrefixes.underwriting),
      quoteId,
      decision: newDecision,
      reasoning: reason,
      overriddenBy: userId,
      overrideReason: reason,
    });

    await this.ctx.repos.policy.updateQuote(quoteId, {
      status: newDecision,
      recommendation: newDecision,
    });

    return { quoteId, decision: newDecision };
  }
}
