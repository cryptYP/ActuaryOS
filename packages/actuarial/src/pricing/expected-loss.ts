/**
 * Expected Loss = Probability x Expected Payout Amount
 * This is the actuarial pure premium - the amount needed to cover expected claims.
 */
export function computeExpectedLoss(probability: number, expectedPayoutAmount: number): number {
  if (probability < 0 || probability > 1) {
    throw new Error(`Probability must be between 0 and 1, got ${probability}`);
  }
  if (expectedPayoutAmount < 0) {
    throw new Error(`Expected payout amount must be non-negative, got ${expectedPayoutAmount}`);
  }
  return probability * expectedPayoutAmount;
}
