import type { FastifyInstance } from 'fastify';
import { z } from 'zod';
import { successResponse } from '@actuaryos/types';
import { WalletService } from '@actuaryos/core';
import { getUserId } from '../middleware/auth.js';

export async function walletRoutes(app: FastifyInstance) {
  const walletService = new WalletService(app.ctx);

  app.post('/wallet/session', {
    schema: {
      body: z.object({
        provider: z.enum(['XRPL', 'MOCK']),
        address: z.string(),
      }),
    },
    handler: async (request, reply) => {
      const userId = getUserId(request);
      if (!userId) return reply.status(401).send({ success: false, error: 'X-User-Id header required' });
      const { provider, address } = request.body as { provider: string; address: string };
      const wallet = await walletService.createSession(userId, provider, address);
      return reply.status(201).send(successResponse(wallet));
    },
  });

  app.get('/wallet/session', async (request) => {
    const userId = getUserId(request);
    if (!userId) return { success: false, error: 'X-User-Id header required' };
    const wallets = await walletService.getSession(userId);
    return successResponse(wallets);
  });
}
