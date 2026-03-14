// ---------------------------------------------------------------------------
// Premium Calculation Engine
// Pure actuarial pricing: Premium = ExpectedLoss + RiskLoad + ExpenseLoad + BufferLoad
// ---------------------------------------------------------------------------

export interface PremiumInput {
  /** Probability that the trigger condition fires, 0-1 */
  probabilityOfTrigger: number;
  /** Maximum payout amount in RLUSD */
  expectedPayout: number;
  /** Risk load factor, 0.15-0.40 — scales with uncertainty */
  riskLoadFactor: number;
  /** Expense ratio, default 0.08 */
  expenseRatio: number;
  /** Additional reserve-deficit contribution, >= 0 */
  reserveDeficitContribution: number;
}

export interface PremiumResult {
  expectedLoss: number;
  riskLoad: number;
  expenseLoad: number;
  bufferLoad: number;
  premium: number;
}

/**
 * ExpectedLoss = probability * expectedPayout
 * The pure-math expected cost of covering a single policy.
 */
export function calculateExpectedLoss(
  probability: number,
  expectedPayout: number,
): number {
  return probability * expectedPayout;
}

/**
 * Full premium build-up:
 *   ExpectedLoss  = P(trigger) * Payout
 *   RiskLoad      = ExpectedLoss * riskLoadFactor
 *   ExpenseLoad   = (ExpectedLoss + RiskLoad) * expenseRatio
 *   BufferLoad    = reserveDeficitContribution   (pass-through)
 *   Premium       = ExpectedLoss + RiskLoad + ExpenseLoad + BufferLoad
 */
export function calculatePremium(input: PremiumInput): PremiumResult {
  const {
    probabilityOfTrigger,
    expectedPayout,
    riskLoadFactor,
    expenseRatio,
    reserveDeficitContribution,
  } = input;

  const expectedLoss = calculateExpectedLoss(probabilityOfTrigger, expectedPayout);
  const riskLoad = expectedLoss * riskLoadFactor;
  const expenseLoad = (expectedLoss + riskLoad) * expenseRatio;
  const bufferLoad = reserveDeficitContribution;
  const premium = expectedLoss + riskLoad + expenseLoad + bufferLoad;

  return {
    expectedLoss,
    riskLoad,
    expenseLoad,
    bufferLoad,
    premium,
  };
}
