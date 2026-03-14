// ---------------------------------------------------------------------------
// ServiceContext — dependency injection container for all services
// ---------------------------------------------------------------------------

import type { Database } from '@actuaryos/data';
import type { AdapterRegistry, EventBus } from '@actuaryos/types';

export interface ServiceContext {
  db: Database;
  adapters: AdapterRegistry;
  eventBus: EventBus;
}
