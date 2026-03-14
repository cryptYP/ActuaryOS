import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse, CoverageType } from '@actuaryos/types';
import { PoolService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function poolRoutes(app: FastifyInstance) {
  const poolService = new PoolService(app.ctx);

  app.post('/pools', {
    schema: {
      body: z.object({
        name: z.string().min(1).max(200),
        description: z.string().optional(),
        coverageType: z.nativeEnum(CoverageType),
        maxCoverage: z.number().positive(),
        riskLoadPercent: z.number().min(0).max(100).optional(),
        expenseLoadPercent: z.number().min(0).max(100).optional(),
        bufferLoadPercent: z.number().min(0).max(100).optional(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      if (!userId) {
        return reply.status(401).send(errorResponse('X-User-Id header is required'));
      }
      const user = await app.ctx.repos.user.findById(userId);
      if (!user) {
        return reply.status(401).send(errorResponse('User not found'));
      }
      const body = request.body as any;
      const pool = await poolService.createPool({
        orgId: user.orgId,
        ...body,
      }, userId);
      return reply.status(201).send(successResponse(pool));
    },
  });

  app.get('/pools', async () => {
    const pools = await poolService.listPools();
    return successResponse(pools);
  });

  app.get('/pools/:id', async (request) => {
    const { id } = request.params as { id: string };
    const pool = await poolService.getPool(id);
    if (!pool) return errorResponse('Pool not found');
    return successResponse(pool);
  });

  app.patch('/pools/:id', {
    schema: {
      body: z.object({
        name: z.string().min(1).max(200).optional(),
        description: z.string().optional(),
        status: z.enum(['ACTIVE', 'PAUSED', 'CLOSED']).optional(),
        maxCoverage: z.number().positive().optional(),
      }),
    },
    handler: async (request) => {
      const { id } = request.params as { id: string };
      const userId = getUserId(request);
      const pool = await poolService.updatePool(id, request.body as any, userId);
      return successResponse(pool);
    },
  });
}
