import { getDb } from '@actuaryos/data';
import { createAdapterRegistry } from '@actuaryos/config';
import { InMemoryEventBus, AuditService } from '@actuaryos/core';
import type { ServiceContext } from '@actuaryos/core';

let _ctx: ServiceContext | null = null;

export function getServiceContext(): ServiceContext {
  if (!_ctx) {
    const db = getDb();
    const adapters = createAdapterRegistry();
    const eventBus = new InMemoryEventBus();
    _ctx = { db, adapters: { ...adapters, eventBus }, eventBus };
    AuditService.setupEventListener(_ctx);
  }
  return _ctx;
}
