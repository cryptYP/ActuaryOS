import { z } from 'zod';
import { AiRunType, AiRunStatus } from '../enums.js';

export const AiRunSchema = z.object({
  id: z.string(),
  type: z.nativeEnum(AiRunType),
  status: z.nativeEnum(AiRunStatus),
  provider: z.string(),
  model: z.string(),
  inputTokens: z.number().nonnegative().nullable(),
  outputTokens: z.number().nonnegative().nullable(),
  durationMs: z.number().nonnegative().nullable(),
  error: z.string().nullable(),
  createdAt: z.date(),
  completedAt: z.date().nullable(),
});

export type AiRun = z.infer<typeof AiRunSchema>;

export const AiArtifactSchema = z.object({
  id: z.string(),
  aiRunId: z.string(),
  artifactType: z.string(),
  content: z.string(),
  structuredData: z.record(z.unknown()).nullable(),
  createdAt: z.date(),
});

export type AiArtifact = z.infer<typeof AiArtifactSchema>;
