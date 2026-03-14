import type { ServiceContext } from '@actuaryos/core';
import type { Env, FeatureFlags } from '@actuaryos/config';
import { MockXrplAdapter, MockLiquidAdapter, MockFlightDataAdapter } from '@actuaryos/adapters';
import { MockAiProvider } from '@actuaryos/ai';

/**
 * Create a ServiceContext with mock adapters and AI for unit testing.
 * Note: Repositories should be mocked by the caller as they depend on Prisma.
 */
export function createMockContext(repos: ServiceContext['repos']): ServiceContext {
  const env: Env = {
    DATABASE_URL: 'postgresql://test:test@localhost:5432/test',
    REDIS_URL: 'redis://localhost:6379',
    ANTHROPIC_API_KEY: '',
    GEMINI_API_KEY: '',
    XRPL_NETWORK: 'testnet',
    XRPL_WALLET_SEED: '',
    XRPL_RPC_URL: 'wss://localhost',
    LIQUID_API_KEY: '',
    LIQUID_API_URL: '',
    USE_XRPL: false,
    USE_LIQUID: false,
    USE_REAL_AI: false,
    PORT: 3001,
    HOST: '0.0.0.0',
    NODE_ENV: 'test',
    LOG_LEVEL: 'error',
  };

  const flags: FeatureFlags = {
    useXrpl: false,
    useLiquid: false,
    useRealAi: false,
  };

  const mockProvider = new MockAiProvider();

  return {
    env,
    flags,
    repos,
    adapters: {
      xrpl: new MockXrplAdapter(),
      liquid: new MockLiquidAdapter(),
      flightData: new MockFlightDataAdapter(),
    },
    ai: {
      reasoning: mockProvider,
      extraction: mockProvider,
    },
  };
}
