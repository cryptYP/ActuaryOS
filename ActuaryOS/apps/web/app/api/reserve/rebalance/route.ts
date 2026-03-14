import { NextRequest, NextResponse } from 'next/server';
import { ReserveRebalanceRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getLiquidReserveService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = ReserveRebalanceRequestSchema.parse(body);
  const { ctx, service } = getLiquidReserveService();
  const result = await service.executeDeployment(ctx, input.rebalanceIntentId);
  return NextResponse.json(result, { status: 201 });
});
