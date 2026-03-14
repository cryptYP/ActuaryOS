// ---------------------------------------------------------------------------
// GeminiProvider — Google Gemini AI provider for structured extraction
// ---------------------------------------------------------------------------

import { GoogleGenAI } from "@google/genai";
import type { ZodSchema } from "zod";
import { zodToJsonSchema } from "zod-to-json-schema";
import type {
  AIProvider,
  AiStructuredParams,
  AiStructuredResult,
  AiTextParams,
  AiTextResult,
  AiMemoParams,
  AiMemoResult,
} from "@actuaryos/types";

export class GeminiProvider implements AIProvider {
  public readonly name: string;
  private readonly client: GoogleGenAI;
  private readonly model: string;

  constructor(apiKey: string, model = "gemini-2.5-flash") {
    this.name = `gemini:${model}`;
    this.client = new GoogleGenAI({ apiKey });
    this.model = model;
  }

  async generateStructured<T = unknown>(
    params: AiStructuredParams<T>
  ): Promise<AiStructuredResult<T>> {
    const start = Date.now();

    const response = await this.client.models.generateContent({
      model: this.model,
      contents: [
        {
          role: "user",
          parts: [{ text: params.prompt }],
        },
      ],
      config: {
        systemInstruction: params.systemPrompt,
        temperature: params.temperature ?? 0.1,
        maxOutputTokens: params.maxTokens ?? 4096,
        responseMimeType: "application/json",
        responseSchema: params.schema as Record<string, unknown>,
      },
    });

    const text = response.text ?? "{}";
    const parsed = JSON.parse(text) as T;

    const tokensUsed =
      (response.usageMetadata?.totalTokenCount as number | undefined) ?? 0;

    return {
      data: parsed,
      tokensUsed,
      durationMs: Date.now() - start,
      model: this.model,
    };
  }

  async generateText(params: AiTextParams): Promise<AiTextResult> {
    const start = Date.now();

    const response = await this.client.models.generateContent({
      model: this.model,
      contents: [
        {
          role: "user",
          parts: [{ text: params.prompt }],
        },
      ],
      config: {
        systemInstruction: params.systemPrompt,
        temperature: params.temperature ?? 0.3,
        maxOutputTokens: params.maxTokens ?? 4096,
      },
    });

    const text = response.text ?? "";
    const tokensUsed =
      (response.usageMetadata?.totalTokenCount as number | undefined) ?? 0;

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

    const response = await this.client.models.generateContent({
      model: this.model,
      contents: [
        {
          role: "user",
          parts: [
            {
              text: `Generate the ${params.memoType} memo based on the following context:\n\n${contextSummary}`,
            },
          ],
        },
      ],
      config: {
        systemInstruction: params.systemPrompt,
        temperature: params.temperature ?? 0.4,
        maxOutputTokens: params.maxTokens ?? 8192,
      },
    });

    const markdown = response.text ?? "";
    const tokensUsed =
      (response.usageMetadata?.totalTokenCount as number | undefined) ?? 0;

    return {
      markdown,
      tokensUsed,
      durationMs: Date.now() - start,
      model: this.model,
    };
  }
}
