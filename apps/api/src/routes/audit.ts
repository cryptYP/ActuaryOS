import type { FastifyInstance } from 'fastify';
import { successResponse } from '@actuaryos/types';
import { AuditService } from '@actuaryos/core';

export async function auditRoutes(app: FastifyInstance) {
  const auditService = new AuditService(app.ctx);

  app.get('/audit', async (request) => {
    const { limit, offset, action } = request.query as { limit?: string; offset?: string; action?: string };
    const logs = await auditService.getAuditLog({
      limit: limit ? parseInt(limit) : undefined,
      offset: offset ? parseInt(offset) : undefined,
      action,
    });
    return successResponse(logs);
  });
}
