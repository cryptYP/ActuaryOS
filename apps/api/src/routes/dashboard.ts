import type { FastifyInstance } from 'fastify';
import { successResponse, errorResponse } from '@actuaryos/types';
import { DashboardService } from '@actuaryos/core';

export async function dashboardRoutes(app: FastifyInstance) {
  const dashboardService = new DashboardService(app.ctx);

  app.get('/dashboard/summary', async (request) => {
    const { poolId } = request.query as { poolId?: string };
    if (!poolId) return errorResponse('poolId query parameter required');
    const summary = await dashboardService.getSummary(poolId);
    return successResponse(summary);
  });
}
