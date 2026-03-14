import { describe, it, expect, vi } from 'vitest';
import { InMemoryEventBus } from '../events';
import type { DomainEvent } from '@actuaryos/types';

describe('InMemoryEventBus', () => {
  it('emits events to registered handlers', () => {
    const bus = new InMemoryEventBus();
    const handler = vi.fn();
    bus.on('pool.created', handler);

    const event: DomainEvent = {
      type: 'pool.created',
      payload: { poolId: 'pool-1' },
      metadata: { timestamp: new Date().toISOString(), correlationId: 'corr-1' },
    };
    bus.emit(event);

    expect(handler).toHaveBeenCalledWith(event);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it('does not call handlers for different event types', () => {
    const bus = new InMemoryEventBus();
    const handler = vi.fn();
    bus.on('pool.created', handler);

    bus.emit({
      type: 'policy.issued',
      payload: {},
      metadata: { timestamp: new Date().toISOString(), correlationId: 'corr-2' },
    });

    expect(handler).not.toHaveBeenCalled();
  });

  it('supports wildcard listeners', () => {
    const bus = new InMemoryEventBus();
    const handler = vi.fn();
    bus.on('*', handler);

    bus.emit({
      type: 'claim.approved',
      payload: { claimId: 'c-1' },
      metadata: { timestamp: new Date().toISOString(), correlationId: 'corr-3' },
    });

    expect(handler).toHaveBeenCalledTimes(1);
  });

  it('removes handlers with off()', () => {
    const bus = new InMemoryEventBus();
    const handler = vi.fn();
    bus.on('pool.created', handler);
    bus.off('pool.created', handler);

    bus.emit({
      type: 'pool.created',
      payload: {},
      metadata: { timestamp: new Date().toISOString(), correlationId: 'corr-4' },
    });

    expect(handler).not.toHaveBeenCalled();
  });

  it('catches handler errors without breaking other handlers', () => {
    const bus = new InMemoryEventBus();
    const errorHandler = vi.fn(() => { throw new Error('boom'); });
    const goodHandler = vi.fn();

    bus.on('test.event', errorHandler);
    bus.on('test.event', goodHandler);

    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});

    bus.emit({
      type: 'test.event',
      payload: {},
      metadata: { timestamp: new Date().toISOString(), correlationId: 'corr-5' },
    });

    expect(goodHandler).toHaveBeenCalledTimes(1);
    consoleSpy.mockRestore();
  });
});
