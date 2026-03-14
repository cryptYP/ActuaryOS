import { NextRequest, NextResponse } from 'next/server';
import { CreateDepositRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getReserveService } from '@/lib/server/services';

export const POST = apiHandler(
  async (req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const body = await req.json();
    const input = CreateDepositRequestSchema.parse({ ...body, poolId: id });
    const { ctx, service } = getReserveService();
    const deposit = await service.recordDeposit(ctx, {
      poolId: id,
      userId: body.userId ?? 'system',
      amount: input.amount,
      currency: input.currency,
    });
    return NextResponse.json(deposit, { status: 201 });
  },
) as any;
