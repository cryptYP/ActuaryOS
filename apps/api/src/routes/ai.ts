import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse } from '@actuaryos/types';
import { AiService } from '@actuaryos/core';

export async function aiRoutes(app: FastifyInstance) {
  const aiService = new AiService(app.ctx);

  app.post('/ai/underwrite', {
    schema: {
      body: z.object({
        quoteId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const { quoteId } = request.body as { quoteId: string };
      const result = await aiService.generateUnderwritingAnalysis(quoteId);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.post('/ai/reserve-memo', {
    schema: {
      body: z.object({
        poolId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const { poolId } = request.body as { poolId: string };
      const result = await aiService.generateReserveAnalysis(poolId);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.get('/ai/runs/:id', async (request) => {
    const { id } = request.params as { id: string };
    const run = await aiService.getAiRun(id);
    if (!run) return errorResponse('AI run not found');
    return successResponse(run);
  });
}
