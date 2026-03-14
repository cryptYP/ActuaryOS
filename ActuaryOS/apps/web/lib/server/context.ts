import { getDb } from '@actuaryos/data';
import { createAdapterRegistry } from '@actuaryos/config';
import { InMemoryEventBus, AuditService } from '@actuaryos/core';
import type { ServiceContext } from '@actuaryos/core';

let _ctx: ServiceContext | null = null;

export function getServiceContext(): ServiceContext {
  if (!_ctx) {
    const db = getDb();
    const registry = createAdapterRegistry();
    const eventBus = new InMemoryEventBus();
    // Use Object.create to preserve lazy getters — do NOT spread
    const adapters = Object.create(registry, {
      eventBus: { value: eventBus, enumerable: true },
    });
    _ctx = { db, adapters, eventBus };
    AuditService.setupEventListener(_ctx);
  }
  return _ctx;
}
