import { NextRequest, NextResponse } from 'next/server';
import { apiHandler, parseSearchParams } from '@/lib/server/api-helpers';
import { getAuditService } from '@/lib/server/services';

export const GET = apiHandler(async (req: NextRequest) => {
  const params = parseSearchParams(req);
  const { ctx, service } = getAuditService();
  const logs = await service.query(ctx, {
    eventType: params.eventType,
    entityType: params.entityType,
    entityId: params.entityId,
    correlationId: params.correlationId,
    limit: params.limit ? parseInt(params.limit) : 100,
    offset: params.offset ? parseInt(params.offset) : 0,
  });
  return NextResponse.json({ logs, total: logs.length });
});
