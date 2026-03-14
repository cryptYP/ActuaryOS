import type { IAiProvider } from '../interfaces/ai-provider.js';
import { PROMPTS } from '../prompts/templates.js';

export interface ReserveMemoInput {
  poolName: string;
  reserves: { totalDeposits: number; locked: number; available: number; liabilities: number };
  sufficiencyRatio: number;
  activePolicies: number;
  totalPremiums: number;
  stressResults: Array<{ scenario: string; reserveAfter: number; breaches: boolean }>;
}

export async function generateReserveMemo(
  provider: IAiProvider,
  input: ReserveMemoInput,
): Promise<{ memo: string; inputTokens?: number; outputTokens?: number; durationMs: number }> {
  const response = await provider.generateText({
    prompt: PROMPTS.reserveMemo(input),
    systemPrompt: 'You are a reserve risk analyst. Provide actionable reserve analysis.',
    maxTokens: 2048,
    temperature: 0.3,
  });

  return {
    memo: response.content,
    inputTokens: response.inputTokens,
    outputTokens: response.outputTokens,
    durationMs: response.durationMs,
  };
}
