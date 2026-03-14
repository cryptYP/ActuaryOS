import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse } from '@actuaryos/types';
import { LiquidReserveService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function reserveTerminalRoutes(app: FastifyInstance) {
  const liquidService = new LiquidReserveService(app.ctx);

  app.post('/reserve-terminal/quote', {
    schema: {
      body: z.object({
        poolId: z.string(),
        fromAsset: z.string(),
        toAsset: z.string(),
        amount: z.number().positive(),
        reason: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const result = await liquidService.quoteRebalance(request.body as any);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.post('/reserve-terminal/rebalance', {
    schema: {
      body: z.object({
        rebalanceId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const { rebalanceId } = request.body as { rebalanceId: string };
      const result = await liquidService.executeRebalance(rebalanceId, userId);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.get('/reserve-terminal/executions', async (request) => {
    const { poolId } = request.query as { poolId: string };
    const executions = await liquidService.getExecutions(poolId);
    return successResponse(executions);
  });
}
