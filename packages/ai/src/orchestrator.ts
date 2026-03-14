import type { FeatureFlags } from '@actuaryos/config';
import type { IAiProvider } from './interfaces/ai-provider.js';
import { AnthropicProvider } from './providers/anthropic.js';
import { GeminiProvider } from './providers/gemini.js';
import { MockAiProvider } from './providers/mock.js';

export interface AiOrchestrator {
  /** Anthropic for reasoning tasks (memos, analysis) */
  reasoning: IAiProvider;
  /** Gemini for extraction/parsing tasks */
  extraction: IAiProvider;
}

export function createAiOrchestrator(
  flags: FeatureFlags,
  anthropicKey: string,
  geminiKey: string,
): AiOrchestrator {
  const mock = new MockAiProvider();

  if (!flags.useRealAi) {
    return { reasoning: mock, extraction: mock };
  }

  const reasoning = anthropicKey
    ? new AnthropicProvider(anthropicKey)
    : mock;

  const extraction = geminiKey
    ? new GeminiProvider(geminiKey)
    : mock;

  return { reasoning, extraction };
}
