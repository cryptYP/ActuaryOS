import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse } from '@actuaryos/types';
import { XrplService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function xrplRoutes(app: FastifyInstance) {
  const xrplService = new XrplService(app.ctx);

  app.post('/xrpl/payment-intent', {
    schema: {
      body: z.object({
        poolId: z.string(),
        amount: z.number().positive(),
        currency: z.string().default('RLUSD'),
        fromAddress: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const result = await xrplService.sendPayment(request.body as any, userId);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.post('/xrpl/payout-intent', {
    schema: {
      body: z.object({
        payoutId: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const { payoutId } = request.body as { payoutId: string };
      const result = await xrplService.sendPayout(payoutId, userId);
      return reply.status(201).send(successResponse(result));
    },
  });

  app.post('/xrpl/webhook/mock', {
    schema: {
      body: z.object({
        txHash: z.string(),
      }),
    },
    handler: async (request) => {
      const { txHash } = request.body as { txHash: string };
      const result = await xrplService.mockWebhook(txHash);
      return successResponse(result);
    },
  });
}
