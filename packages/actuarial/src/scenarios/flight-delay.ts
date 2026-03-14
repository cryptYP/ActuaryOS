/**
 * MVP: Deterministic delay probability lookup by route/airline/season.
 * In production, this would be replaced by real historical data analysis.
 */

interface DelayLookupKey {
  route: string;
  airline?: string;
  season?: string;
}

// Base delay probabilities by route
const ROUTE_PROBABILITIES: Record<string, number> = {
  'JFK-LAX': 0.22,
  'LAX-JFK': 0.22,
  'ORD-ATL': 0.28,
  'ATL-ORD': 0.28,
  'SFO-SEA': 0.18,
  'SEA-SFO': 0.18,
  'LHR-JFK': 0.25,
  'JFK-LHR': 0.25,
  'DFW-MIA': 0.20,
  'MIA-DFW': 0.20,
  'ORD-DEN': 0.24,
  'DEN-ORD': 0.24,
  'LAX-SFO': 0.15,
  'SFO-LAX': 0.15,
};

// Season modifiers
const SEASON_MODIFIERS: Record<string, number> = {
  winter: 0.08,
  spring: 0.00,
  summer: 0.03,
  fall: -0.02,
};

// Airline modifiers (relative to average)
const AIRLINE_MODIFIERS: Record<string, number> = {
  AA: 0.02,
  UA: 0.03,
  DL: -0.02,
  WN: 0.01,
  B6: 0.04,
  AS: -0.03,
  BA: 0.01,
  LH: -0.01,
};

const DEFAULT_PROBABILITY = 0.20;

/**
 * Look up delay probability for a flight based on route, airline, and season.
 * Returns a probability between 0 and 1.
 */
export function lookupDelayProbability(input: DelayLookupKey): number {
  const baseProbability = ROUTE_PROBABILITIES[input.route] ?? DEFAULT_PROBABILITY;
  const seasonMod = input.season ? (SEASON_MODIFIERS[input.season] ?? 0) : 0;
  const airlineMod = input.airline ? (AIRLINE_MODIFIERS[input.airline] ?? 0) : 0;

  const probability = baseProbability + seasonMod + airlineMod;
  return Math.max(0, Math.min(1, probability));
}

/**
 * Get the season from a date string (YYYY-MM-DD).
 */
export function getSeasonFromDate(dateStr: string): 'winter' | 'spring' | 'summer' | 'fall' {
  const month = new Date(dateStr).getMonth() + 1;
  if (month >= 3 && month <= 5) return 'spring';
  if (month >= 6 && month <= 8) return 'summer';
  if (month >= 9 && month <= 11) return 'fall';
  return 'winter';
}
