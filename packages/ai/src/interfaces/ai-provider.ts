import type { AiRequest, AiResponse, AiStructuredRequest, AiStructuredResponse } from './types.js';

export interface IAiProvider {
  name: string;
  generateText(request: AiRequest): Promise<AiResponse>;
  generateStructured<T>(request: AiStructuredRequest<T>): Promise<AiStructuredResponse<T>>;
}
