import { GoogleGenerativeAI } from '@google/generative-ai';
import type { IAiProvider } from '../interfaces/ai-provider.js';
import type { AiRequest, AiResponse, AiStructuredRequest, AiStructuredResponse } from '../interfaces/types.js';

export class GeminiProvider implements IAiProvider {
  name = 'gemini';
  private genAI: GoogleGenerativeAI;
  private model = 'gemini-2.0-flash';

  constructor(apiKey: string) {
    this.genAI = new GoogleGenerativeAI(apiKey);
  }

  async generateText(request: AiRequest): Promise<AiResponse> {
    const start = Date.now();
    const model = this.genAI.getGenerativeModel({ model: this.model });

    const prompt = request.systemPrompt
      ? `${request.systemPrompt}\n\n${request.prompt}`
      : request.prompt;

    const result = await model.generateContent(prompt);
    const response = result.response;
    const content = response.text();

    return {
      content,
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
  const codeBlockMatch = text.match(/```(?:json)?\s*([\s\S]*?)```/);
  if (codeBlockMatch) return codeBlockMatch[1].trim();
  const jsonMatch = text.match(/\{[\s\S]*\}/);
  if (jsonMatch) return jsonMatch[0];
  return text.trim();
}
