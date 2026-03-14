import type { ServiceContext } from '@actuaryos/core';
import {
  PoolService,
  QuoteService,
  PolicyService,
  TriggerService,
  ClaimService,
  PayoutService,
  ReserveService,
  LiquidReserveService,
  DashboardService,
  AuditService,
  AiOrchestrationService,
} from '@actuaryos/core';
import { getServiceContext } from './context';

type SvcPair<S> = { ctx: ServiceContext; service: S };

export function getPoolService(): SvcPair<typeof PoolService> {
  return { ctx: getServiceContext(), service: PoolService };
}

export function getQuoteService(): SvcPair<typeof QuoteService> {
  return { ctx: getServiceContext(), service: QuoteService };
}

export function getPolicyService(): SvcPair<typeof PolicyService> {
  return { ctx: getServiceContext(), service: PolicyService };
}

export function getTriggerService(): SvcPair<typeof TriggerService> {
  return { ctx: getServiceContext(), service: TriggerService };
}

export function getClaimService(): SvcPair<typeof ClaimService> {
  return { ctx: getServiceContext(), service: ClaimService };
}

export function getPayoutService(): SvcPair<typeof PayoutService> {
  return { ctx: getServiceContext(), service: PayoutService };
}

export function getReserveService(): SvcPair<typeof ReserveService> {
  return { ctx: getServiceContext(), service: ReserveService };
}

export function getLiquidReserveService(): SvcPair<typeof LiquidReserveService> {
  return { ctx: getServiceContext(), service: LiquidReserveService };
}

export function getDashboardService(): SvcPair<typeof DashboardService> {
  return { ctx: getServiceContext(), service: DashboardService };
}

export function getAuditService(): SvcPair<typeof AuditService> {
  return { ctx: getServiceContext(), service: AuditService };
}

export function getAiOrchestrationService(): SvcPair<typeof AiOrchestrationService> {
  return { ctx: getServiceContext(), service: AiOrchestrationService };
}
