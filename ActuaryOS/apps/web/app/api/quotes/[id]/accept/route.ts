import { NextRequest, NextResponse } from 'next/server';
import { apiHandler } from '@/lib/server/api-helpers';
import { getQuoteService } from '@/lib/server/services';

export const POST = apiHandler(
  async (req: NextRequest, { params }: { params: Promise<{ id: string }> }) => {
    const { id } = await params;
    const body = await req.json().catch(() => ({}));
    const { ctx, service } = getQuoteService();
    const quote = await service.acceptQuote(ctx, id, body.policyholderId);
    return NextResponse.json(quote);
  },
) as any;
