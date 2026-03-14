/**
 * Risk Load: additional charge for volatility/uncertainty.
 * RiskLoad = ExpectedLoss x (riskLoadPercent / 100)
 * Higher risk load for higher uncertainty or thin data.
 */
export function computeRiskLoad(expectedLoss: number, riskLoadPercent: number): number {
  if (riskLoadPercent < 0 || riskLoadPercent > 100) {
    throw new Error(`Risk load percent must be between 0 and 100, got ${riskLoadPercent}`);
  }
  return expectedLoss * (riskLoadPercent / 100);
}
