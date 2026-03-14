import { NextRequest, NextResponse } from 'next/server';
import { AiReserveMemoRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getAiOrchestrationService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = AiReserveMemoRequestSchema.parse(body);
  const { ctx, service } = getAiOrchestrationService();
  const result = await service.generateReserveMemo(ctx, {
    poolId: input.poolId,
    poolName: 'Pool',
    availableReserves: input.quotedNotional,
    lockedReserves: 0,
    reserveSufficiency: 0,
    solvencyBuffer: 0,
    lossRatio: 0,
    activePolicies: 0,
    totalLiabilities: 0,
    scenarioResults: [],
  });
  return NextResponse.json(result, { status: 201 });
});
