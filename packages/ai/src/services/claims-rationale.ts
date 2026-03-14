import type { IAiProvider } from '../interfaces/ai-provider.js';
import { PROMPTS } from '../prompts/templates.js';

export interface ClaimsRationaleInput {
  triggerEvent: Record<string, unknown>;
  policy: { coverageType: string; coverageAmount: number; policyData: Record<string, unknown> };
  claimAmount: number;
}

export async function generateClaimsRationale(
  provider: IAiProvider,
  input: ClaimsRationaleInput,
): Promise<{ rationale: string; inputTokens?: number; outputTokens?: number; durationMs: number }> {
  const response = await provider.generateText({
    prompt: PROMPTS.claimsRationale(input),
    systemPrompt: 'You are a parametric insurance claims adjudicator. Provide objective analysis.',
    maxTokens: 1536,
    temperature: 0.2,
  });

  return {
    rationale: response.content,
    inputTokens: response.inputTokens,
    outputTokens: response.outputTokens,
    durationMs: response.durationMs,
  };
}
