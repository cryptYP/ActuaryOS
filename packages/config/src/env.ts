// ---------------------------------------------------------------------------
// Environment configuration — Zod-validated env parsing
// ---------------------------------------------------------------------------

import { z } from "zod";

const envSchema = z.object({
  DATABASE_URL: z
    .string()
    .default(
      "postgresql://actuaryos:actuaryos@localhost:5432/actuaryos"
    ),
  XRPL_ADAPTER: z.enum(["live", "mock"]).default("mock"),
  LIQUID_ADAPTER: z.enum(["live", "mock"]).default("mock"),
  AI_PROVIDER: z.enum(["live", "mock"]).default("mock"),
  FLIGHT_DATA_ADAPTER: z.enum(["live", "mock"]).default("mock"),
  XRPL_NETWORK: z.enum(["mainnet", "testnet", "devnet"]).default("testnet"),
  XRPL_WSS_URL: z
    .string()
    .default("wss://s.altnet.rippletest.net:51233"),
  XRPL_OPERATOR_SEED: z.string().optional(),
  XRPL_RLUSD_ISSUER: z.string().optional(),
  GEMINI_API_KEY: z.string().optional(),
  ANTHROPIC_API_KEY: z.string().optional(),
  ANTHROPIC_MODEL: z.string().default("claude-sonnet-4-20250514"),
  GEMINI_MODEL: z.string().default("gemini-2.5-flash"),
  NEXT_PUBLIC_APP_URL: z.string().default("http://localhost:3000"),
  NODE_ENV: z
    .enum(["development", "production", "test"])
    .default("development"),
});

export type Env = z.infer<typeof envSchema>;

let _env: Env | null = null;

export function getEnv(): Env {
  if (!_env) {
    _env = envSchema.parse(process.env);
  }
  return _env;
}

export function resetEnv(): void {
  _env = null;
}

export function isLiveXrpl(): boolean {
  return getEnv().XRPL_ADAPTER === "live";
}

export function isLiveAI(): boolean {
  return getEnv().AI_PROVIDER === "live";
}

export function isLiveLiquid(): boolean {
  return getEnv().LIQUID_ADAPTER === "live";
}
