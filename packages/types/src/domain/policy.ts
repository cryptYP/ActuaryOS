import { z } from 'zod';
import { PolicyStatus, QuoteStatus, CoverageType } from '../enums.js';

export const PolicyQuoteSchema = z.object({
  id: z.string(),
  poolId: z.string(),
  policyholderId: z.string().nullable(),
  coverageType: z.nativeEnum(CoverageType),
  status: z.nativeEnum(QuoteStatus),
  inputData: z.record(z.unknown()),
  extractedFeatures: z.record(z.unknown()).nullable(),
  delayProbability: z.number().min(0).max(1).nullable(),
  concentrationScore: z.number().min(0).max(1).nullable(),
  expectedLoss: z.number().nullable(),
  riskLoad: z.number().nullable(),
  premium: z.number().nullable(),
  coverageAmount: z.number().positive(),
  recommendation: z.nativeEnum(QuoteStatus).nullable(),
  reserveImpact: z.record(z.unknown()).nullable(),
  memoId: z.string().nullable(),
  expiresAt: z.date().nullable(),
  createdAt: z.date(),
});

export type PolicyQuote = z.infer<typeof PolicyQuoteSchema>;

export const PolicySchema = z.object({
  id: z.string(),
  quoteId: z.string(),
  poolId: z.string(),
  policyholderId: z.string(),
  coverageType: z.nativeEnum(CoverageType),
  status: z.nativeEnum(PolicyStatus),
  premium: z.number().positive(),
  coverageAmount: z.number().positive(),
  lockedReserve: z.number().nonnegative(),
  startDate: z.date(),
  endDate: z.date(),
  policyData: z.record(z.unknown()),
  createdAt: z.date(),
  updatedAt: z.date(),
});

export type Policy = z.infer<typeof PolicySchema>;

export const PolicyholderSchema = z.object({
  id: z.string(),
  userId: z.string().nullable(),
  externalId: z.string().nullable(),
  name: z.string().min(1),
  email: z.string().email().nullable(),
  walletAddress: z.string().nullable(),
  createdAt: z.date(),
});

export type Policyholder = z.infer<typeof PolicyholderSchema>;

export const UnderwritingDecisionSchema = z.object({
  id: z.string(),
  quoteId: z.string(),
  decision: z.nativeEnum(QuoteStatus),
  reasoning: z.string(),
  overriddenBy: z.string().nullable(),
  overrideReason: z.string().nullable(),
  createdAt: z.date(),
});

export type UnderwritingDecision = z.infer<typeof UnderwritingDecisionSchema>;
