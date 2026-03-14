import Anthropic from '@anthropic-ai/sdk';
import type { IAiProvider } from '../interfaces/ai-provider.js';
import type { AiRequest, AiResponse, AiStructuredRequest, AiStructuredResponse } from '../interfaces/types.js';

export class AnthropicProvider implements IAiProvider {
  name = 'anthropic';
  private client: Anthropic;
  private model = 'claude-sonnet-4-20250514';

  constructor(apiKey: string) {
    this.client = new Anthropic({ apiKey });
  }

  async generateText(request: AiRequest): Promise<AiResponse> {
    const start = Date.now();
    const message = await this.client.messages.create({
      model: this.model,
      max_tokens: request.maxTokens ?? 2048,
      temperature: request.temperature ?? 0.3,
      system: request.systemPrompt ?? 'You are an expert actuarial analyst.',
      messages: [{ role: 'user', content: request.prompt }],
    });

    const content = message.content
      .filter((c): c is Anthropic.TextBlock => c.type === 'text')
      .map((c) => c.text)
      .join('');

    return {
      content,
      inputTokens: message.usage.input_tokens,
      outputTokens: message.usage.output_tokens,
      model: this.model,
      provider: this.name,
      durationMs: Date.now() - start,
    };
  }

  async generateStructured<T>(request: AiStructuredRequest<T>): Promise<AiStructuredResponse<T>> {
    const modifiedPrompt = `${request.prompt}\n\nRespond with valid JSON only. No markdown, no explanation.`;
    const response = await this.generateText({ ...request, prompt: modifiedPrompt });

    const jsonStr = extractJson(response.content);
    const data = request.schema.parse(JSON.parse(jsonStr));

    return { ...response, data };
  }
}

function extractJson(text: string): string {
  // Try to find JSON in code blocks
  const codeBlockMatch = text.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (codeBlockMatch) return codeBlockMatch[1].trim();

  // Try to find raw JSON
  const jsonMatch = text.match(/\{[\s\S]*\}/);
  if (jsonMatch) return jsonMatch[0];

  return text.trim();
}
