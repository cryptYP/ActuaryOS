import type { Env } from './env.js';

export interface FeatureFlags {
  useXrpl: boolean;
  useLiquid: boolean;
  useRealAi: boolean;
}

export function getFeatureFlags(env: Env): FeatureFlags {
  return {
    useXrpl: env.USE_XRPL,
    useLiquid: env.USE_LIQUID,
    useRealAi: env.USE_REAL_AI,
  };
}
