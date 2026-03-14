import { NextRequest, NextResponse } from 'next/server';
import { CreateQuoteRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getQuoteService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = CreateQuoteRequestSchema.parse(body);
  const { ctx, service } = getQuoteService();
  const result = await service.generateQuote(ctx, input);
  return NextResponse.json(result, { status: 201 });
});
