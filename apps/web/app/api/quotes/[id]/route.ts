import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getQuoteService } from '@/lib/server/services';

export const GET = apiHandler(
  async (_req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const { ctx, service } = getQuoteService();
    const quote = await service.getQuote(ctx, id);
    return NextResponse.json(quote);
  },
) as any;
