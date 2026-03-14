import type { ServiceContext } from '@actuaryos/core';
import { parseEnv, getFeatureFlags } from '@actuaryos/config';
import { getPrismaClient } from '@actuaryos/data';
import {
  PoolRepository,
  PolicyRepository,
  ClaimsRepository,
  ReserveRepository,
  WalletRepository,
  AiRepository,
  AuditRepository,
  UserRepository,
  DashboardRepository,
} from '@actuaryos/data';
import { createAdapters } from '@actuaryos/adapters';
import { createAiOrchestrator } from '@actuaryos/ai';

export async function buildContext(): Promise<ServiceContext> {
  const env = parseEnv();
  const flags = getFeatureFlags(env);
  const prisma = getPrismaClient();

  // Connect adapters
  const adapters = createAdapters(env, flags);
  if (flags.useXrpl) {
    await adapters.xrpl.connect();
  }

  const ai = createAiOrchestrator(flags, env.ANTHROPIC_API_KEY, env.GEMINI_API_KEY);

  const repos = {
    pool: new PoolRepository(prisma),
    policy: new PolicyRepository(prisma),
    claims: new ClaimsRepository(prisma),
    reserve: new ReserveRepository(prisma),
    wallet: new WalletRepository(prisma),
    ai: new AiRepository(prisma),
    audit: new AuditRepository(prisma),
    user: new UserRepository(prisma),
    dashboard: new DashboardRepository(prisma),
  };

  return { env, flags, repos, adapters, ai };
}
