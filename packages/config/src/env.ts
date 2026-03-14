import { z } from 'zod';

const booleanString = z
  .enum(['true', 'false'])
  .transform((v) => v === 'true')
  .default('false');

export const envSchema = z.object({
  // Database
  DATABASE_URL: z.string().url().default('postgresql://actuaryos:actuaryos@localhost:5432/actuaryos?schema=public'),

  // Redis
  REDIS_URL: z.string().default('redis://localhost:6379'),

  // AI Providers
  ANTHROPIC_API_KEY: z.string().default(''),
  GEMINI_API_KEY: z.string().default(''),

  // XRPL
  XRPL_NETWORK: z.enum(['mainnet', 'testnet', 'devnet']).default('testnet'),
  XRPL_WALLET_SEED: z.string().default(''),
  XRPL_RPC_URL: z.string().default('wss://s.altnet.rippletest.net:51233'),

  // Liquid
  LIQUID_API_KEY: z.string().default(''),
  LIQUID_API_URL: z.string().default(''),

  // Feature Flags
  USE_XRPL: booleanString,
  USE_LIQUID: booleanString,
  USE_REAL_AI: booleanString,

  // Server
  PORT: z.coerce.number().default(3001),
  HOST: z.string().default('0.0.0.0'),
  NODE_ENV: z.enum(['development', 'production', 'test']).default('development'),
  LOG_LEVEL: z.enum(['fatal', 'error', 'warn', 'info', 'debug', 'trace']).default('info'),
});

export type Env = z.infer<typeof envSchema>;

let cachedEnv: Env | null = null;

export function parseEnv(env: Record<string, string | undefined> = process.env): Env {
  if (cachedEnv) return cachedEnv;

  const result = envSchema.safeParse(env);
  if (!result.success) {
    console.error('Invalid environment variables:');
    for (const issue of result.error.issues) {
      console.error(`  ${issue.path.join('.')}: ${issue.message}`);
    }
    throw new Error('Invalid environment configuration. See errors above.');
  }
  cachedEnv = result.data;
  return cachedEnv;
}

export function resetEnvCache(): void {
  cachedEnv = null;
}
