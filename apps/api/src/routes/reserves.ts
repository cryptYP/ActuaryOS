import type { FastifyInstance } from 'fastify';
import { successResponse } from '@actuaryos/types';
import { ReserveService } from '@actuaryos/core';

export async function reserveRoutes(app: FastifyInstance) {
  const reserveService = new ReserveService(app.ctx);

  app.get('/pools/:id/reserves', async (request) => {
    const { id } = request.params as { id: string };
    const state = await reserveService.getState(id);
    return successResponse(state);
  });

  app.get('/pools/:id/snapshots', async (request) => {
    const { id } = request.params as { id: string };
    const snapshots = await reserveService.getSnapshots(id);
    return successResponse(snapshots);
  });
}
