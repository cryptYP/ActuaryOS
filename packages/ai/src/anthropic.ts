// ---------------------------------------------------------------------------
// AnthropicProvider — Claude AI provider for reasoning memos
// ---------------------------------------------------------------------------

import Anthropic from "@anthropic-ai/sdk";
import type {
  AIProvider,
  AiStructuredParams,
  AiStructuredResult,
  AiTextParams,
  AiTextResult,
  AiMemoParams,
  AiMemoResult,
} from "@actuaryos/types";

export class AnthropicProvider implements AIProvider {
  public readonly name: string;
  private readonly client: Anthropic;
  private readonly model: string;

  constructor(apiKey: string, model = "claude-sonnet-4-20250514") {
    this.name = `anthropic:${model}`;
    this.client = new Anthropic({ apiKey });
    this.model = model;
  }

  async generateStructured<T = unknown>(
    params: AiStructuredParams<T>
  ): Promise<AiStructuredResult<T>> {
    const start = Date.now();

    const schemaDescription = JSON.stringify(params.schema, null, 2);
    const systemPrompt = `${params.systemPrompt}\n\nYou MUST respond with ONLY a valid JSON object matching this schema:\n${schemaDescription}\n\nDo not include any text outside the JSON object.`;

    const response = await this.client.messages.create({
      model: this.model,
      max_tokens: params.maxTokens ?? 4096,
      temperature: params.temperature ?? 0.1,
      system: systemPrompt,
      messages: [
        {
          role: "user",
          content: params.prompt,
        },
      ],
    });

    const textBlock = response.content.find((block) => block.type === "text");
    const rawText = textBlock && textBlock.type === "text" ? textBlock.text : "{}";
    const parsed = JSON.parse(rawText) as T;

    const tokensUsed =
      (response.usage.input_tokens ?? 0) + (response.usage.output_tokens ?? 0);

    return {
      data: parsed,
      tokensUsed,
      durationMs: Date.now() - start,
      model: this.model,
    };
  }

  async generateText(params: AiTextParams): Promise<AiTextResult> {
    const start = Date.now();

    const response = await this.client.messages.create({
      model: this.model,
      max_tokens: params.maxTokens ?? 4096,
      temperature: params.temperature ?? 0.3,
      system: params.systemPrompt,
      messages: [
        {
          role: "user",
          content: params.prompt,
        },
      ],
    });

    const textBlock = response.content.find((block) => block.type === "text");
    const text = textBlock && textBlock.type === "text" ? textBlock.text : "";

    const tokensUsed =
      (response.usage.input_tokens ?? 0) + (response.usage.output_tokens ?? 0);

    return {
      text,
      tokensUsed,
      durationMs: Date.now() - start,
      model: this.model,
    };
  }

  async generateMemo(params: AiMemoParams): Promise<AiMemoResult> {
    const start = Date.now();

    const contextSummary = JSON.stringify(params.context, null, 2);

    const response = await this.client.messages.create({
      model: this.model,
      max_tokens: params.maxTokens ?? 8192,
      temperature: params.temperature ?? 0.4,
      system: params.systemPrompt,
      messages: [
        {
          role: "user",
          content: `Generate the ${params.memoType} memo based on the following context:\n\n${contextSummary}`,
        },
      ],
    });

    const textBlock = response.content.find((block) => block.type === "text");
    const markdown = textBlock && textBlock.type === "text" ? textBlock.text : "";

    const tokensUsed =
      (response.usage.input_tokens ?? 0) + (response.usage.output_tokens ?? 0);

    return {
      markdown,
      tokensUsed,
      durationMs: Date.now() - start,
      model: this.model,
    };
  }
}
