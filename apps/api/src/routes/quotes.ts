import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse, CoverageType } from '@actuaryos/types';
import { QuoteService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function quoteRoutes(app: FastifyInstance) {
  const quoteService = new QuoteService(app.ctx);

  app.post('/quotes', {
    schema: {
      body: z.object({
        poolId: z.string(),
        coverageType: z.nativeEnum(CoverageType),
        coverageAmount: z.number().positive(),
        inputData: z.record(z.unknown()),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const quote = await quoteService.generateQuote(request.body as any, userId);
      return reply.status(201).send(successResponse(quote));
    },
  });

  app.get('/quotes/:id', async (request) => {
    const { id } = request.params as { id: string };
    const quote = await quoteService.getQuote(id);
    if (!quote) return errorResponse('Quote not found');
    return successResponse(quote);
  });
}
