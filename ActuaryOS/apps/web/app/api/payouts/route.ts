import { NextRequest, NextResponse } from 'next/server';
import { CreatePayoutRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getPayoutService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = CreatePayoutRequestSchema.parse(body);
  const { ctx, service } = getPayoutService();
  const intent = await service.executePayout(ctx, body.payoutIntentId ?? body.id);
  return NextResponse.json(intent, { status: 201 });
});
