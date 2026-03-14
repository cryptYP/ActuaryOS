import { z } from 'zod';
import { PoolStatus, CoverageType } from '../enums.js';

export const PoolSchema = z.object({
  id: z.string(),
  orgId: z.string(),
  name: z.string().min(1).max(200),
  description: z.string().optional(),
  coverageType: z.nativeEnum(CoverageType),
  status: z.nativeEnum(PoolStatus),
  maxCoverage: z.number().positive(),
  riskLoadPercent: z.number().min(0).max(100).default(20),
  expenseLoadPercent: z.number().min(0).max(100).default(10),
  bufferLoadPercent: z.number().min(0).max(100).default(5),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type Pool = z.infer<typeof PoolSchema>;

export const CreatePoolSchema = PoolSchema.pick({
  name: true,
  description: true,
  coverageType: true,
  maxCoverage: true,
  riskLoadPercent: true,
  expenseLoadPercent: true,
  bufferLoadPercent: true,
}).partial({
  description: true,
  riskLoadPercent: true,
  expenseLoadPercent: true,
  bufferLoadPercent: true,
});

export type CreatePool = z.infer<typeof CreatePoolSchema>;

export const UpdatePoolSchema = PoolSchema.pick({
  name: true,
  description: true,
  status: true,
  maxCoverage: true,
  riskLoadPercent: true,
  expenseLoadPercent: true,
  bufferLoadPercent: true,
}).partial();

export type UpdatePool = z.infer<typeof UpdatePoolSchema>;
