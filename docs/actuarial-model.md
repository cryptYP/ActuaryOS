# ActuaryOS Actuarial Model

## Premium Pricing

### Formula
```
Premium = ExpectedLoss + RiskLoad + ExpenseLoad + BufferLoad + ConcentrationLoad
```

### Components

**Expected Loss (Pure Premium)**
```
ExpectedLoss = P(event) × ExpectedPayoutAmount
```
For flight delay: P(delay > threshold) looked up by route/airline/season.

**Risk Load**
```
RiskLoad = ExpectedLoss × RiskLoadPercent
```
Default: 20%. Compensates for volatility and parameter uncertainty.

**Expense Load**
```
ExpenseLoad = ExpectedLoss × ExpenseLoadPercent
```
Default: 10%. Covers operational costs.

**Buffer Load**
```
BufferLoad = ExpectedLoss × BufferLoadPercent
```
Default: 5%. Additional safety margin.

**Concentration Load**
```
ConcentrationScore = WeightedAvg(routeRatio × 0.5, airlineRatio × 0.3, dayRatio × 0.2) × 0.3
ConcentrationLoad = BasePremium × ConcentrationScore
```
Penalizes over-concentration on single routes, airlines, or departure days.

## Reserve Management

### Sufficiency Ratio
```
SufficiencyRatio = AvailableReserves / OutstandingLiabilities
```
- ≥ 2.0: Healthy
- ≥ 1.5: Adequate
- ≥ 1.0: Warning
- < 1.0: Critical

### Solvency Buffer
```
SolvencyBuffer = AvailableReserves - StressLiabilities
```

## Stress Testing

| Scenario | Claims Multiplier | Severity Multiplier |
|----------|-------------------|---------------------|
| Normal | 1.0x | 1.0x |
| Moderate | 2.0x | 1.5x |
| Severe | 5.0x | 2.0x |
| Black Swan | 20.0x | 3.0x |

## Loss Ratio
```
LossRatio = ClaimsPaid / EarnedPremium
```
- < 0.6: Very Profitable
- 0.6–0.8: Healthy
- 0.8–1.0: Marginal
- > 1.0: Unprofitable

## Flight Delay Model (MVP)

Deterministic lookup table with route base probabilities, seasonal modifiers, and airline adjustments. Routes include JFK-LAX (0.22), ORD-ATL (0.28), SFO-SEA (0.18), LHR-JFK (0.25), with winter adding +8% and summer +3%.
