import { NextRequest, NextResponse } from 'next/server';
import { IngestTriggerRequestSchema } from '@actuaryos/types';
import { apiHandler } from '@/lib/server/api-helpers';
import { getTriggerService } from '@/lib/server/services';

export const POST = apiHandler(async (req: NextRequest) => {
  const body = await req.json();
  const input = IngestTriggerRequestSchema.parse(body);
  const { ctx, service } = getTriggerService();
  const result = await service.ingestEvent(ctx, input);
  return NextResponse.json({
    id: result.triggerEvent.id,
    flightNumber: result.triggerEvent.flightNumber,
    departureDate: result.triggerEvent.departureDate,
    actualDelayMinutes: result.triggerEvent.actualDelayMinutes,
    outcome: result.triggerEvent.outcome,
    source: result.triggerEvent.source,
    createdAt: result.triggerEvent.createdAt,
  });
});
