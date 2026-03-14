// ---------------------------------------------------------------------------
// Concentration Risk Scoring
// Measures how correlated a new policy is with the existing portfolio.
// ---------------------------------------------------------------------------

export interface PolicyConcentrationInput {
  route: string;
  airline: string;
  departureDate: string;
  weatherCorridor?: string;
}

export interface ConcentrationResult {
  /** Overall concentration score, 0-1 (higher = more concentrated) */
  score: number;
  routeConcentration: number;
  airlineConcentration: number;
  dateConcentration: number;
  warnings: string[];
}

// Dimension weights
const WEIGHT_ROUTE = 0.35;
const WEIGHT_AIRLINE = 0.30;
const WEIGHT_DATE = 0.25;
const WEIGHT_WEATHER = 0.10;

/**
 * Fraction of existing policies that match `value` on a given dimension.
 */
function dimensionConcentration(
  existing: string[],
  value: string,
): number {
  if (existing.length === 0) return 0;
  const matches = existing.filter((v) => v === value).length;
  return matches / existing.length;
}

/**
 * Date proximity concentration: policies within +/- 1 day also count as
 * partial matches (0.5 weight) to capture temporal clustering.
 */
function dateConcentration(
  existingDates: string[],
  newDate: string,
): number {
  if (existingDates.length === 0) return 0;

  const target = new Date(newDate).getTime();
  const ONE_DAY_MS = 86_400_000;

  let weighted = 0;
  for (const d of existingDates) {
    const t = new Date(d).getTime();
    const diff = Math.abs(t - target);
    if (diff === 0) {
      weighted += 1.0;
    } else if (diff <= ONE_DAY_MS) {
      weighted += 0.5;
    }
  }

  return Math.min(weighted / existingDates.length, 1.0);
}

/**
 * Calculate concentration score for adding `newPolicy` to a portfolio of
 * `existingPolicies`. Returns 0 when the portfolio is empty.
 */
export function calculateConcentrationScore(
  existingPolicies: PolicyConcentrationInput[],
  newPolicy: PolicyConcentrationInput,
): ConcentrationResult {
  const warnings: string[] = [];

  if (existingPolicies.length === 0) {
    return {
      score: 0,
      routeConcentration: 0,
      airlineConcentration: 0,
      dateConcentration: 0,
      warnings: [],
    };
  }

  const routeConc = dimensionConcentration(
    existingPolicies.map((p) => p.route),
    newPolicy.route,
  );
  const airlineConc = dimensionConcentration(
    existingPolicies.map((p) => p.airline),
    newPolicy.airline,
  );
  const dateConc = dateConcentration(
    existingPolicies.map((p) => p.departureDate),
    newPolicy.departureDate,
  );

  // Weather corridor: only contributes if provided on both sides
  let weatherConc = 0;
  if (newPolicy.weatherCorridor) {
    const existingCorridors = existingPolicies
      .filter((p) => p.weatherCorridor !== undefined)
      .map((p) => p.weatherCorridor as string);
    if (existingCorridors.length > 0) {
      weatherConc = dimensionConcentration(existingCorridors, newPolicy.weatherCorridor);
    }
  }

  const score =
    routeConc * WEIGHT_ROUTE +
    airlineConc * WEIGHT_AIRLINE +
    dateConc * WEIGHT_DATE +
    weatherConc * WEIGHT_WEATHER;

  // Generate warnings for high concentration dimensions
  if (routeConc > 0.5) {
    warnings.push(
      `High route concentration: ${(routeConc * 100).toFixed(0)}% of portfolio on ${newPolicy.route}`,
    );
  }
  if (airlineConc > 0.5) {
    warnings.push(
      `High airline concentration: ${(airlineConc * 100).toFixed(0)}% of portfolio on ${newPolicy.airline}`,
    );
  }
  if (dateConc > 0.5) {
    warnings.push(
      `High date concentration: ${(dateConc * 100).toFixed(0)}% of policies near ${newPolicy.departureDate}`,
    );
  }
  if (score > 0.7) {
    warnings.push("Overall concentration exceeds 70% threshold");
  }

  return {
    score: Math.min(score, 1.0),
    routeConcentration: routeConc,
    airlineConcentration: airlineConc,
    dateConcentration: dateConc,
    warnings,
  };
}
