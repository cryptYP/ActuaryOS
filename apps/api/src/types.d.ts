import type { ServiceContext } from '@actuaryos/core';

declare module 'fastify' {
  interface FastifyInstance {
    ctx: ServiceContext;
  }
}
