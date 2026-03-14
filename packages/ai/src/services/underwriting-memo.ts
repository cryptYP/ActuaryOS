import type { IAiProvider } from '../interfaces/ai-provider.js';
import { PROMPTS } from '../prompts/templates.js';

export interface UnderwritingMemoInput {
  coverageType: string;
  inputData: Record<string, unknown>;
  features: Record<string, unknown>;
  probability: number;
  premium: number;
  expectedLoss: number;
  concentrationScore: number;
  reserveImpact: { currentSufficiency: number; postPolicySufficiency: number };
}

export async function generateUnderwritingMemo(
  provider: IAiProvider,
  input: UnderwritingMemoInput,
): Promise<{ memo: string; inputTokens?: number; outputTokens?: number; durationMs: number }> {
  const response = await provider.generateText({
    prompt: PROMPTS.underwritingMemo(input),
    systemPrompt: 'You are an expert actuarial underwriter. Provide clear, structured analysis.',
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
