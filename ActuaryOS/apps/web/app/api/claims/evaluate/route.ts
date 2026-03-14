import { NextRequest, NextResponse } from 'next/server';
import { EvaluateClaimRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getClaimService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = EvaluateClaimRequestSchema.parse(body);
  const { ctx, service } = getClaimService();
  const result = await service.evaluateClaim(ctx, input);
  return NextResponse.json(result, { status: 201 });
});
