// ---------------------------------------------------------------------------
// InMemoryEventBus — lightweight pub/sub for domain events
// ---------------------------------------------------------------------------

import type { EventBus, EventHandler, DomainEvent, DomainEventType } from '@actuaryos/types';

export class InMemoryEventBus implements EventBus {
  private handlers = new Map<string, Set<EventHandler>>();

  async emit<TPayload = unknown>(event: DomainEvent<TPayload>): Promise<void> {
    // Emit to type-specific listeners
    const typeHandlers = this.handlers.get(event.type);
    if (typeHandlers) {
      for (const h of typeHandlers) {
        try {
          await h(event as DomainEvent);
        } catch (e) {
          console.error(`Event handler error for ${event.type}:`, e);
        }
      }
    }

    // Emit to wildcard listeners
    const wildcardHandlers = this.handlers.get('*');
    if (wildcardHandlers) {
      for (const h of wildcardHandlers) {
        try {
          await h(event as DomainEvent);
        } catch (e) {
          console.error('Wildcard handler error:', e);
        }
      }
    }
  }

  on<TPayload = unknown>(
    eventType: DomainEventType,
    handler: EventHandler<TPayload>,
  ): void {
    const key = eventType as string;
    if (!this.handlers.has(key)) this.handlers.set(key, new Set());
    this.handlers.get(key)!.add(handler as EventHandler);
  }

  off<TPayload = unknown>(
    eventType: DomainEventType,
    handler: EventHandler<TPayload>,
  ): void {
    this.handlers.get(eventType as string)?.delete(handler as EventHandler);
  }

  /**
   * Subscribe to all events (wildcard). Used by AuditService.
   */
  onAll(handler: EventHandler): void {
    if (!this.handlers.has('*')) this.handlers.set('*', new Set());
    this.handlers.get('*')!.add(handler);
  }

  offAll(handler: EventHandler): void {
    this.handlers.get('*')?.delete(handler);
  }
}
