import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse } from '@actuaryos/types';
import { TriggerService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function triggerRoutes(app: FastifyInstance) {
  const triggerService = new TriggerService(app.ctx);

  app.post('/triggers/simulate', {
    schema: {
      body: z.object({
        poolId: z.string(),
        eventType: z.string(),
        eventData: z.record(z.unknown()),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const trigger = await triggerService.simulateTrigger(request.body as any, userId);
      return reply.status(201).send(successResponse(trigger));
    },
  });

  app.post('/triggers/ingest', {
    schema: {
      body: z.object({
        poolId: z.string(),
        eventType: z.string(),
        eventData: z.record(z.unknown()),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const trigger = await triggerService.ingestTrigger(request.body as any, userId);
      return reply.status(201).send(successResponse(trigger));
    },
  });
}
