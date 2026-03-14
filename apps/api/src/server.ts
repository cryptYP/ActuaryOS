import Fastify from 'fastify';
import cors from '@fastify/cors';
import { serializerCompiler, validatorCompiler } from 'fastify-type-provider-zod';
import type { ServiceContext } from '@actuaryos/core';
import { healthRoutes } from './routes/health.js';
import { poolRoutes } from './routes/pools.js';
import { depositRoutes } from './routes/deposits.js';
import { reserveRoutes } from './routes/reserves.js';
import { quoteRoutes } from './routes/quotes.js';
import { policyRoutes } from './routes/policies.js';
import { triggerRoutes } from './routes/triggers.js';
import { claimRoutes } from './routes/claims.js';
import { payoutRoutes } from './routes/payouts.js';
import { reserveTerminalRoutes } from './routes/reserve-terminal.js';
import { walletRoutes } from './routes/wallet.js';
import { xrplRoutes } from './routes/xrpl.js';
import { aiRoutes } from './routes/ai.js';
import { auditRoutes } from './routes/audit.js';
import { dashboardRoutes } from './routes/dashboard.js';
import { errorHandler } from './plugins/error-handler.js';

export async function buildServer(ctx: ServiceContext) {
  const app = Fastify({ logger: { level: ctx.env.LOG_LEVEL } });

  // Zod validation
  app.setValidatorCompiler(validatorCompiler);
  app.setSerializerCompiler(serializerCompiler);

  // Plugins
  await app.register(cors, { origin: true });

  // Error handler
  app.setErrorHandler(errorHandler);

  // Decorate with context
  app.decorate('ctx', ctx);

  // Routes
  await app.register(healthRoutes, { prefix: '/api' });
  await app.register(poolRoutes, { prefix: '/api' });
  await app.register(depositRoutes, { prefix: '/api' });
  await app.register(reserveRoutes, { prefix: '/api' });
  await app.register(quoteRoutes, { prefix: '/api' });
  await app.register(policyRoutes, { prefix: '/api' });
  await app.register(triggerRoutes, { prefix: '/api' });
  await app.register(claimRoutes, { prefix: '/api' });
  await app.register(payoutRoutes, { prefix: '/api' });
  await app.register(reserveTerminalRoutes, { prefix: '/api' });
  await app.register(walletRoutes, { prefix: '/api' });
  await app.register(xrplRoutes, { prefix: '/api' });
  await app.register(aiRoutes, { prefix: '/api' });
  await app.register(auditRoutes, { prefix: '/api' });
  await app.register(dashboardRoutes, { prefix: '/api' });

  return app;
}
