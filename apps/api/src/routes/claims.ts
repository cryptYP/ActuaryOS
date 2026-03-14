import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse } from '@actuaryos/types';
import { ClaimService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function claimRoutes(app: FastifyInstance) {
  const claimService = new ClaimService(app.ctx);

  app.post('/claims/evaluate', {
    schema: {
      body: z.object({
        triggerId: z.string(),
        policyId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const claim = await claimService.evaluateClaim(request.body as any, userId);
      return reply.status(201).send(successResponse(claim));
    },
  });

  app.get('/claims', async (request) => {
    const { poolId } = request.query as { poolId?: string };
    if (!poolId) return errorResponse('poolId query parameter required');
    const claims = await claimService.listClaims(poolId);
    return successResponse(claims);
  });

  app.get('/claims/:id', async (request) => {
    const { id } = request.params as { id: string };
    const claim = await claimService.getClaim(id);
    if (!claim) return errorResponse('Claim not found');
    return successResponse(claim);
  });
}
