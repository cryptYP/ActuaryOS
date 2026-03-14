import type { FastifyRequest } from 'fastify';

/**
 * Demo-grade auth: reads X-User-Id header.
 * In production, this would validate JWT/session tokens.
 */
export function getUserId(request: FastifyRequest): string | undefined {
  return request.headers['x-user-id'] as string | undefined;
}
