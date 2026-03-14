import type { IFlightDataAdapter, FlightStatus } from '../interfaces/flight-data.js';

const ROUTE_PROBABILITIES: Record<string, number> = {
  'JFK-LAX': 0.22, 'LAX-JFK': 0.22,
  'ORD-ATL': 0.28, 'ATL-ORD': 0.28,
  'SFO-SEA': 0.18, 'SEA-SFO': 0.18,
  'LHR-JFK': 0.25, 'JFK-LHR': 0.25,
  'DFW-MIA': 0.20, 'MIA-DFW': 0.20,
  'ORD-DEN': 0.24, 'DEN-ORD': 0.24,
  'LAX-SFO': 0.15, 'SFO-LAX': 0.15,
};

const SEASON_MODIFIERS: Record<string, number> = {
  winter: 0.08, spring: 0.0, summer: 0.03, fall: -0.02,
};

const AIRLINE_MAP: Record<string, { name: string; origin: string; dest: string }> = {
  AA: { name: 'American Airlines', origin: 'JFK', dest: 'LAX' },
  UA: { name: 'United Airlines', origin: 'ORD', dest: 'ATL' },
  DL: { name: 'Delta Air Lines', origin: 'ATL', dest: 'ORD' },
  WN: { name: 'Southwest Airlines', origin: 'DFW', dest: 'MIA' },
  B6: { name: 'JetBlue', origin: 'JFK', dest: 'LAX' },
  BA: { name: 'British Airways', origin: 'LHR', dest: 'JFK' },
};

export class MockFlightDataAdapter implements IFlightDataAdapter {
  async getFlightStatus(flightNumber: string, date: string): Promise<FlightStatus> {
    const airlineCode = flightNumber.slice(0, 2).toUpperCase();
    const info = AIRLINE_MAP[airlineCode] ?? { name: 'Unknown Airline', origin: 'JFK', dest: 'LAX' };

    const delayMinutes = Math.floor(Math.random() * 120);
    const status: FlightStatus['status'] = delayMinutes > 60 ? 'delayed' : delayMinutes > 0 ? 'delayed' : 'on_time';

    const scheduled = new Date(`${date}T08:00:00Z`);
    const actual = new Date(scheduled.getTime() + delayMinutes * 60_000);

    return {
      flightNumber,
      airline: info.name,
      origin: info.origin,
      destination: info.dest,
      scheduledDeparture: scheduled,
      actualDeparture: actual,
      delayMinutes,
      status: delayMinutes === 0 ? 'on_time' : status,
    };
  }

  async getDelayProbability(route: string, _airline: string, season: string): Promise<number> {
    const base = ROUTE_PROBABILITIES[route] ?? 0.20;
    const seasonMod = SEASON_MODIFIERS[season] ?? 0;
    return Math.max(0, Math.min(1, base + seasonMod));
  }
}
