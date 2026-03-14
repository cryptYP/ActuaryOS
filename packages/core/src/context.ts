import type { Env, FeatureFlags } from '@actuaryos/config';
import type {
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
import type { Adapters } from '@actuaryos/adapters';
import type { AiOrchestrator } from '@actuaryos/ai';

export interface Repositories {
  pool: PoolRepository;
  policy: PolicyRepository;
  claims: ClaimsRepository;
  reserve: ReserveRepository;
  wallet: WalletRepository;
  ai: AiRepository;
  audit: AuditRepository;
  user: UserRepository;
  dashboard: DashboardRepository;
}

export interface ServiceContext {
  env: Env;
  flags: FeatureFlags;
  repos: Repositories;
  adapters: Adapters;
  ai: AiOrchestrator;
}
