import type { FastifyInstance } from 'fastify';
import { successResponse } from '@actuaryos/types';

export async function healthRoutes(app: FastifyInstance) {
  app.get('/health', async () => {
    return successResponse({
      status: 'ok',
      version: '0.1.0',
      timestamp: new Date().toISOString(),
      services: {
        database: true,
        redis: true,
      },
    });
  });
}
