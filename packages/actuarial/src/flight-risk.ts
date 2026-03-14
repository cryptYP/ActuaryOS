// ---------------------------------------------------------------------------
// Flight Delay Probability Estimator
// Combines historical rate, seasonal factors, weather risk, and airline
// reliability into a single adjusted delay probability.
// ---------------------------------------------------------------------------

import type { ConfidenceBand } from "@actuaryos/types";

export interface FlightRiskInput {
  airline: string;
  route: string; // "JFK-LAX" format
  departureDate: string; // ISO date string
  historicalDelayRate: number; // 0-1 from flight data adapter
  weatherRiskScore: number; // 0-1 from weather adapter
}

export interface FlightRiskAssessment {
  probabilityOfDelay: number;
  seasonalFactor: number;
  weatherFactor: number;
  airlineFactor: number;
  adjustedRate: number;
  confidenceBand: ConfidenceBand;
  drivers: string[];
}

// ---------------------------------------------------------------------------
// Lookup Tables
// ---------------------------------------------------------------------------

/** Month index (0-11) to seasonal multiplier */
const SEASONAL_FACTORS: Record<number, number> = {
  0: 1.25, // January  — winter storms
  1: 1.15, // February
  2: 1.05, // March
  3: 1.00, // April
  4: 0.95, // May
  5: 1.10, // June     — summer thunderstorms
  6: 1.15, // July     — summer thunderstorms
  7: 1.05, // August
  8: 1.00, // September
  9: 1.00, // October
  10: 1.10, // November — early winter / holidays
  11: 1.30, // December — winter storms + holiday volume
};

/** Airline IATA code to reliability multiplier (>1 = less reliable) */
const AIRLINE_FACTORS: Record<string, number> = {
  UA: 1.15, // United — higher delay rate
  AA: 1.05, // American — slightly above average
  DL: 0.90, // Delta — best on-time performance
  SW: 1.10, // Southwest — weather-exposed network
  WN: 1.10, // Southwest (IATA)
  B6: 1.08, // JetBlue
  NK: 1.12, // Spirit
  F9: 1.10, // Frontier
};

const DEFAULT_AIRLINE_FACTOR = 1.0;
const PROBABILITY_CAP = 0.95;

/**
 * Weather factor: maps the 0-1 weather risk score to a multiplier.
 * 0 weather risk => 1.0x, 1.0 weather risk => 2.0x (linear interpolation).
 */
function weatherMultiplier(weatherRiskScore: number): number {
  return 1.0 + weatherRiskScore;
}

/**
 * Estimate the probability that a flight will be delayed enough to trigger.
 *
 * adjustedRate = historicalRate * seasonalFactor * airlineFactor * weatherFactor
 * probabilityOfDelay = min(adjustedRate, 0.95)
 */
export function assessFlightRisk(input: FlightRiskInput): FlightRiskAssessment {
  const { airline, departureDate, historicalDelayRate, weatherRiskScore } = input;

  // Seasonal factor
  const month = new Date(departureDate).getMonth();
  const seasonalFactor = SEASONAL_FACTORS[month] ?? 1.0;

  // Airline factor
  const airlineUpper = airline.toUpperCase();
  const airlineFactor = AIRLINE_FACTORS[airlineUpper] ?? DEFAULT_AIRLINE_FACTOR;

  // Weather factor
  const weatherFactor = weatherMultiplier(weatherRiskScore);

  // Combined adjusted rate
  const adjustedRate = historicalDelayRate * seasonalFactor * airlineFactor * weatherFactor;

  // Cap at 0.95
  const probabilityOfDelay = Math.min(adjustedRate, PROBABILITY_CAP);

  // Confidence band based on data quality heuristic
  const confidenceBand = deriveConfidenceBand(historicalDelayRate, weatherRiskScore);

  // Build driver explanations
  const drivers: string[] = [];
  if (seasonalFactor > 1.1) {
    drivers.push(`Seasonal risk elevated (month ${month + 1}, factor ${seasonalFactor})`);
  }
  if (airlineFactor > 1.05) {
    drivers.push(`Airline ${airline} has above-average delay rate (factor ${airlineFactor})`);
  } else if (airlineFactor < 0.95) {
    drivers.push(`Airline ${airline} has strong on-time record (factor ${airlineFactor})`);
  }
  if (weatherRiskScore > 0.3) {
    drivers.push(`Weather risk score ${weatherRiskScore.toFixed(2)} amplifies delay probability`);
  }
  if (probabilityOfDelay >= PROBABILITY_CAP) {
    drivers.push("Probability capped at 0.95 maximum");
  }

  return {
    probabilityOfDelay,
    seasonalFactor,
    weatherFactor,
    airlineFactor,
    adjustedRate,
    confidenceBand,
    drivers,
  };
}

/**
 * Confidence band heuristic:
 *  - "high" if historical rate is moderate (0.05-0.5) and weather score is moderate
 *  - "low" if historical rate is very low (<0.02) or very high (>0.7)
 *  - "medium" otherwise
 */
function deriveConfidenceBand(
  historicalRate: number,
  weatherScore: number,
): ConfidenceBand {
  if (historicalRate < 0.02 || historicalRate > 0.7) return "low";
  if (weatherScore > 0.8) return "low";
  if (historicalRate >= 0.05 && historicalRate <= 0.5 && weatherScore <= 0.5) {
    return "high";
  }
  return "medium";
}
