import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse } from '@actuaryos/types';
import { ReserveService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function depositRoutes(app: FastifyInstance) {
  const reserveService = new ReserveService(app.ctx);

  app.post('/pools/:id/deposits', {
    schema: {
      body: z.object({
        amount: z.number().positive(),
        depositorId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const { id } = request.params as { id: string };
      const userId = getUserId(request);
      const { amount, depositorId } = request.body as { amount: number; depositorId: string };
      const deposit = await reserveService.deposit(id, amount, depositorId, userId);
      return reply.status(201).send(successResponse(deposit));
    },
  });
}
