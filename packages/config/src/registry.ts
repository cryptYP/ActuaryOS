// ---------------------------------------------------------------------------
// AdapterRegistry factory — lazy-loading connector layer
// ---------------------------------------------------------------------------

import type { AdapterRegistry } from "@actuaryos/types";
import { getEnv } from "./env";

export function createAdapterRegistry(): AdapterRegistry {
  const env = getEnv();
  const cache = new Map<string, unknown>();

  function getOrCreate<T>(key: string, factory: () => T): T {
    if (!cache.has(key)) {
      cache.set(key, factory());
    }
    return cache.get(key) as T;
  }

  return {
    get xrpl() {
      return getOrCreate("xrpl", () => {
        if (env.XRPL_ADAPTER === "live") {
          // eslint-disable-next-line @typescript-eslint/no-var-requires
          const { XrplLiveAdapter } = require("@actuaryos/adapters/xrpl");
          return new XrplLiveAdapter({
            wssUrl: env.XRPL_WSS_URL,
            network: env.XRPL_NETWORK as "testnet" | "devnet" | "mainnet",
            operatorSeed: env.XRPL_OPERATOR_SEED,
            rlusdIssuer: env.XRPL_RLUSD_ISSUER,
          });
        }
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { MockXrplAdapter } = require("@actuaryos/adapters/xrpl");
        return new MockXrplAdapter();
      });
    },

    get liquid() {
      return getOrCreate("liquid", () => {
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { MockLiquidAdapter } = require("@actuaryos/adapters/liquid");
        return new MockLiquidAdapter();
      });
    },

    get flightData() {
      return getOrCreate("flightData", () => {
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { MockFlightDataAdapter } = require("@actuaryos/adapters/flight");
        return new MockFlightDataAdapter();
      });
    },

    get gemini() {
      return getOrCreate("gemini", () => {
        if (env.AI_PROVIDER === "live" && env.GEMINI_API_KEY) {
          // eslint-disable-next-line @typescript-eslint/no-var-requires
          const { GeminiProvider } = require("@actuaryos/ai");
          return new GeminiProvider(env.GEMINI_API_KEY, env.GEMINI_MODEL);
        }
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { MockAIProvider } = require("@actuaryos/ai");
        return new MockAIProvider("gemini-mock");
      });
    },

    get anthropic() {
      return getOrCreate("anthropic", () => {
        if (env.AI_PROVIDER === "live" && env.ANTHROPIC_API_KEY) {
          // eslint-disable-next-line @typescript-eslint/no-var-requires
          const { AnthropicProvider } = require("@actuaryos/ai");
          return new AnthropicProvider(
            env.ANTHROPIC_API_KEY,
            env.ANTHROPIC_MODEL
          );
        }
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { MockAIProvider } = require("@actuaryos/ai");
        return new MockAIProvider("anthropic-mock");
      });
    },

    get eventBus() {
      return getOrCreate("eventBus", () => {
        // eslint-disable-next-line @typescript-eslint/no-var-requires
        const { InMemoryEventBus } = require("@actuaryos/core/events");
        return new InMemoryEventBus();
      });
    },
  };
}
