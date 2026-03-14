import { z } from 'zod';

export const PricingInputSchema = z.object({
  delayProbability: z.number().min(0).max(1),
  expectedPayoutAmount: z.number().positive(),
  coverageAmount: z.number().positive(),
  riskLoadPercent: z.number().min(0).max(100),
  expenseLoadPercent: z.number().min(0).max(100),
  bufferLoadPercent: z.number().min(0).max(100),
  concentrationScore: z.number().min(0).max(1).default(0),
});

export type PricingInput = z.infer<typeof PricingInputSchema>;

export const PricingOutputSchema = z.object({
  expectedLoss: z.number(),
  riskLoad: z.number(),
  expenseLoad: z.number(),
  bufferLoad: z.number(),
  concentrationLoad: z.number(),
  grossPremium: z.number(),
  components: z.object({
    baseProbability: z.number(),
    expectedPayoutAmount: z.number(),
    coverageAmount: z.number(),
  }),
});

export type PricingOutput = z.infer<typeof PricingOutputSchema>;

export const FlightDelayFeaturesSchema = z.object({
  airline: z.string(),
  flightNumber: z.string(),
  origin: z.string(),
  destination: z.string(),
  departureDate: z.string(),
  season: z.enum(['winter', 'spring', 'summer', 'fall']),
  route: z.string(),
});

export type FlightDelayFeatures = z.infer<typeof FlightDelayFeaturesSchema>;
