import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse } from '@actuaryos/types';
import { PayoutService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function payoutRoutes(app: FastifyInstance) {
  const payoutService = new PayoutService(app.ctx);

  app.post('/payouts', {
    schema: {
      body: z.object({
        claimId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const { claimId } = request.body as { claimId: string };
      const payout = await payoutService.createPayout(claimId, userId);
      return reply.status(201).send(successResponse(payout));
    },
  });

  app.get('/payouts/:id', async (request) => {
    const { id } = request.params as { id: string };
    const payout = await payoutService.getPayout(id);
    if (!payout) return errorResponse('Payout not found');
    return successResponse(payout);
  });
}
