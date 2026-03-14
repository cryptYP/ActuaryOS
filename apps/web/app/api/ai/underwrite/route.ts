import { NextRequest, NextResponse } from 'next/server';
import { AiUnderwriteRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getAiOrchestrationService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = AiUnderwriteRequestSchema.parse(body);
  const { ctx, service } = getAiOrchestrationService();
  const result = await service.underwrite(ctx, {
    quoteId: input.quoteId,
    poolId: input.poolId,
    coverageType: input.coverageType,
    flightNumber: input.flightNumber,
    airline: input.airline,
    route: `${input.origin}-${input.destination}`,
    departureDate: input.departureDate,
    probability: 0,
    expectedLoss: 0,
    premium: 0,
    reserveSufficiencyBefore: 0,
    reserveSufficiencyAfter: 0,
    solvencyBufferBefore: 0,
    solvencyBufferAfter: 0,
    concentrationScore: 0,
    drivers: [],
    warnings: [],
    recommendation: 'review',
    confidenceBand: 'medium',
  });
  return NextResponse.json(result, { status: 201 });
});
