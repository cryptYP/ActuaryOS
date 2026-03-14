import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse, errorResponse } from '@actuaryos/types';
import { PolicyService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function policyRoutes(app: FastifyInstance) {
  const policyService = new PolicyService(app.ctx);

  app.post('/policies', {
    schema: {
      body: z.object({
        quoteId: z.string(),
        policyholderId: z.string(),
        startDate: z.string().datetime(),
        endDate: z.string().datetime(),
        policyholderName: z.string().optional(),
        policyholderEmail: z.string().email().optional(),
        walletAddress: z.string().optional(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      const policy = await policyService.issuePolicy(request.body as any, userId);
      return reply.status(201).send(successResponse(policy));
    },
  });

  app.get('/policies', async (request) => {
    const { poolId } = request.query as { poolId?: string };
    if (!poolId) return errorResponse('poolId query parameter required');
    const policies = await policyService.listPolicies(poolId);
    return successResponse(policies);
  });

  app.get('/policies/:id', async (request) => {
    const { id } = request.params as { id: string };
    const policy = await policyService.getPolicy(id);
    if (!policy) return errorResponse('Policy not found');
    return successResponse(policy);
  });
}
