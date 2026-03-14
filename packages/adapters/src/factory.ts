import type { FeatureFlags, Env } from '@actuaryos/config';
import type { IXrplAdapter } from './interfaces/xrpl-adapter.js';
import type { ILiquidAdapter } from './interfaces/liquid-adapter.js';
import type { IFlightDataAdapter } from './interfaces/flight-data.js';
import { XrplAdapter } from './xrpl/xrpl-adapter.js';
import { MockXrplAdapter } from './xrpl/mock-xrpl-adapter.js';
import { LiquidAdapter } from './liquid/liquid-adapter.js';
import { MockLiquidAdapter } from './liquid/mock-liquid-adapter.js';
import { MockFlightDataAdapter } from './flight-data/mock-flight-data.js';

export interface Adapters {
  xrpl: IXrplAdapter;
  liquid: ILiquidAdapter;
  flightData: IFlightDataAdapter;
}

export function createAdapters(env: Env, flags: FeatureFlags): Adapters {
  const xrpl = flags.useXrpl
    ? new XrplAdapter(env.XRPL_RPC_URL, env.XRPL_WALLET_SEED)
    : new MockXrplAdapter();

  const liquid = flags.useLiquid
    ? new LiquidAdapter(env.LIQUID_API_KEY, env.LIQUID_API_URL)
    : new MockLiquidAdapter();

  const flightData = new MockFlightDataAdapter();

  return { xrpl, liquid, flightData };
}
