import { describe, it, expect } from 'vitest';
import { MockFlightDataAdapter } from '../src/flight-data/mock-flight-data.js';

describe('MockFlightDataAdapter', () => {
  const adapter = new MockFlightDataAdapter();

  it('returns delay probability for known route', async () => {
    const prob = await adapter.getDelayProbability('JFK-LAX', 'AA', 'spring');
    expect(prob).toBeCloseTo(0.22, 1);
  });

  it('applies season modifier', async () => {
    const winter = await adapter.getDelayProbability('JFK-LAX', 'AA', 'winter');
    const spring = await adapter.getDelayProbability('JFK-LAX', 'AA', 'spring');
    expect(winter).toBeGreaterThan(spring);
  });

  it('returns default for unknown route', async () => {
    const prob = await adapter.getDelayProbability('XYZ-ABC', 'ZZ', 'spring');
    expect(prob).toBeCloseTo(0.20, 1);
  });

  it('returns flight status', async () => {
    const status = await adapter.getFlightStatus('AA100', '2026-04-15');
    expect(status.flightNumber).toBe('AA100');
    expect(status.airline).toBeTruthy();
    expect(status.delayMinutes).toBeGreaterThanOrEqual(0);
  });
});
