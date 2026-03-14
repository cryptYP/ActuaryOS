import { NextRequest, NextResponse } from 'next/server';
import { ReserveQuoteRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getLiquidReserveService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = ReserveQuoteRequestSchema.parse(body);
  const { ctx, service } = getLiquidReserveService();

  let result;
  if (input.action === 'unwind') {
    result = await service.quoteUnwind(ctx, input);
  } else {
    result = await service.quoteDeployment(ctx, input);
  }

  return NextResponse.json(result, { status: 201 });
});
