export interface AiRequest {
  prompt: string;
  systemPrompt?: string;
  maxTokens?: number;
  temperature?: number;
}

export interface AiResponse {
  content: string;
  inputTokens?: number;
  outputTokens?: number;
  model: string;
  provider: string;
  durationMs: number;
}

export interface AiStructuredRequest<T> extends AiRequest {
  schema: import('zod').ZodType<T>;
}

export interface AiStructuredResponse<T> extends AiResponse {
  data: T;
}
