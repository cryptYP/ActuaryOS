import type { IAiProvider } from '../interfaces/ai-provider.js';
import { PROMPTS } from '../prompts/templates.js';

export interface ScenarioNarrativeInput {
  scenarioType: string;
  multiplier: number;
  projectedClaims: number;
  projectedPayouts: number;
  reserveAfterStress: number;
}

export async function generateScenarioNarrative(
  provider: IAiProvider,
  input: ScenarioNarrativeInput,
): Promise<{ narrative: string; inputTokens?: number; outputTokens?: number; durationMs: number }> {
  const response = await provider.generateText({
    prompt: PROMPTS.scenarioNarrative(input),
    systemPrompt: 'You are an insurance risk analyst. Write clear scenario narratives.',
    maxTokens: 1024,
    temperature: 0.4,
  });

  return {
    narrative: response.content,
    inputTokens: response.inputTokens,
    outputTokens: response.outputTokens,
    durationMs: response.durationMs,
  };
}
