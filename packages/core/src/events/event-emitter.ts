import type { DomainEvent } from './event-types.js';

type EventHandler = (event: DomainEvent) => void | Promise<void>;

export class DomainEventEmitter {
  private handlers: EventHandler[] = [];

  on(handler: EventHandler): () => void {
    this.handlers.push(handler);
    return () => {
      this.handlers = this.handlers.filter((h) => h !== handler);
    };
  }

  async emit(event: DomainEvent): Promise<void> {
    for (const handler of this.handlers) {
      await handler(event);
    }
  }
}
