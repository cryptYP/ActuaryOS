import type { PricingInput, PricingOutput } from '@actuaryos/types';
import { computeExpectedLoss } from './expected-loss.js';
import { computeRiskLoad } from './risk-load.js';
import { computeConcentrationLoad } from './concentration.js';

/**
 * Full premium calculation:
 * Premium = ExpectedLoss + RiskLoad + ExpenseLoad + BufferLoad + ConcentrationLoad
 *
 * Components:
 * - ExpectedLoss = Probability x ExpectedPayoutAmount
 * - RiskLoad = ExpectedLoss x riskLoadPercent
 * - ExpenseLoad = ExpectedLoss x expenseLoadPercent
 * - BufferLoad = ExpectedLoss x bufferLoadPercent
 * - ConcentrationLoad = (EL + Risk + Expense + Buffer) x concentrationScore
 */
export function computePremium(input: PricingInput): PricingOutput {
  const expectedLoss = computeExpectedLoss(input.delayProbability, input.expectedPayoutAmount);
  const riskLoad = computeRiskLoad(expectedLoss, input.riskLoadPercent);
  const expenseLoad = expectedLoss * (input.expenseLoadPercent / 100);
  const bufferLoad = expectedLoss * (input.bufferLoadPercent / 100);
  const basePremium = expectedLoss + riskLoad + expenseLoad + bufferLoad;
  const concentrationLoad = computeConcentrationLoad(basePremium, input.concentrationScore);
  const grossPremium = basePremium + concentrationLoad;

  return {
    expectedLoss,
    riskLoad,
    expenseLoad,
    bufferLoad,
    concentrationLoad,
    grossPremium,
    components: {
      baseProbability: input.delayProbability,
      expectedPayoutAmount: input.expectedPayoutAmount,
      coverageAmount: input.coverageAmount,
    },
  };
}
