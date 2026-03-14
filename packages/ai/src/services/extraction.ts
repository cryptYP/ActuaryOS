import type { IAiProvider } from '../interfaces/ai-provider.js';
import type { FlightDelayFeatures } from '@actuaryos/types';
import { FlightDelayFeaturesSchema } from '@actuaryos/types';
import { PROMPTS } from '../prompts/templates.js';

export async function extractFlightFeatures(
  provider: IAiProvider,
  inputData: Record<string, unknown>,
): Promise<{ features: FlightDelayFeatures; inputTokens?: number; outputTokens?: number; durationMs: number }> {
  const response = await provider.generateStructured({
    prompt: PROMPTS.extraction(inputData),
    schema: FlightDelayFeaturesSchema,
    maxTokens: 512,
    temperature: 0,
  });

  return {
    features: response.data,
    inputTokens: response.inputTokens,
    outputTokens: response.outputTokens,
    durationMs: response.durationMs,
  };
}
