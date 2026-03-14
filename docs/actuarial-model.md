# ActuaryOS Actuarial Model

## Overview

The actuarial engine lives in `packages/actuarial/` and contains six pure-function modules. None of them perform I/O, persist state, or call external services. They receive typed inputs and return typed outputs. This design makes the core pricing and risk logic fully unit-testable and deterministic.

The six modules are:
1. **pricing** -- Premium calculation
2. **reserve** -- Reserve sufficiency and impact analysis
3. **solvency** -- Solvency buffer and scenario stress testing
4. **concentration** -- Portfolio concentration risk scoring
5. **flight-risk** -- Flight delay probability estimation
6. **underwriting** -- Result assembly and decision logic

---

## 1. Premium Calculation (`pricing.ts`)

### Expected Loss

```
Expected Loss = P(trigger) * E(payout)
```

Where:
- `P(trigger)` is the estimated probability that the parametric trigger fires (0 to 1)
- `E(payout)` is the expected payout amount (in RLUSD)

This is the actuarially fair price -- the pure mathematical cost of covering a single policy with no margin, expenses, or buffer.

### Full Premium Build-up

```
Premium = Expected Loss + Risk Load + Expense Load + Buffer Load
```

Where:

| Component | Formula | Purpose |
|-----------|---------|---------|
| Expected Loss | `P(trigger) * payout` | Pure cost of risk |
| Risk Load | `Expected Loss * riskLoadFactor` | Margin for model uncertainty. Factor ranges from 0.18 (high confidence) to 0.35 (low confidence) |
| Expense Load | `(Expected Loss + Risk Load) * expenseRatio` | Operational costs. Default ratio: 0.08 (8%) |
| Buffer Load | `reserveDeficitContribution` | Pass-through contribution to shore up reserve deficits. Currently 0 in MVP |

The risk load factor is set dynamically based on the confidence band from the flight risk assessment:
- **high** confidence: 0.18 (low uncertainty, tight margin)
- **medium** confidence: 0.25 (moderate uncertainty)
- **low** confidence: 0.35 (high uncertainty, wide margin)

---

## 2. Reserve Sufficiency (`reserve.ts`)

### Loss Ratio

```
Loss Ratio = Claims Paid / Earned Premium
```

Interpretation:
- `< 0.6`: Very healthy -- the pool is collecting significantly more premium than it pays out
- `0.6 - 0.8`: Normal operating range for parametric products
- `0.8 - 1.0`: Marginal -- approaching breakeven
- `> 1.0`: Unprofitable -- the pool is paying out more than it collects

Returns 0 when both claims and premium are 0. Returns Infinity when premium is 0 but claims exist.

### Reserve Sufficiency Ratio

```
Reserve Sufficiency = Available Reserves / Expected Outstanding Liabilities
```

Interpretation:
- `> 1.5`: Healthy -- more than 150% coverage of expected liabilities
- `1.0 - 1.5`: Warning -- reserves cover liabilities but with thin margin
- `< 1.0`: Critical -- reserves are insufficient to cover expected liabilities

Returns Infinity when liabilities are 0 (fully capitalized pool with no exposure).

### Reserve Impact Assessment

When a new policy is being underwritten, the system projects how issuing that policy would affect reserve metrics:

1. **New liabilities**: `existingLiabilities + newPolicyPayout`
2. **Available after**: `currentAvailable - newPolicyExpectedLoss` (expected loss moves from available to locked)
3. **Sufficiency after**: `availableAfter / newLiabilities`
4. **Solvency before**: `(available + locked) - existingLiabilities`
5. **Solvency after**: `(availableAfter + locked + expectedLoss) - newLiabilities`

The output is a `ReserveImpact` object with before/after sufficiency and solvency buffers, which is included in every quote response.

---

## 3. Solvency Buffer and Scenario Stress (`solvency.ts`)

### Solvency Buffer

```
Solvency Buffer = Available Reserves - Stress-Scenario Liabilities
```

A positive buffer means the pool can absorb losses at the given stress level. Zero or negative means insolvency under that scenario.

### Stress Multipliers

| Scenario | Multiplier | Meaning |
|----------|-----------|---------|
| Normal | 1.0x | Expected loss with no amplification |
| Moderate | 1.5x | Elevated loss from correlated events (e.g., widespread weather system) |
| Severe | 2.5x | Major disruption (e.g., volcanic ash cloud, ATC system failure) |
| Black Swan | 4.0x | Extreme tail event (e.g., pandemic-level grounding, infrastructure collapse) |

### Scenario Stress Calculation

```
Stressed Loss = Base Expected Loss * Stress Multiplier
Total Stressed Liabilities = Existing Liabilities + Stressed Loss
Solvency Buffer = Available Reserves - Total Stressed Liabilities
```

The `runScenarioAnalysis` function runs all four scenarios and returns:
- Individual scenario results (stressed loss, total liabilities, buffer, is solvent)
- Worst-case solvency buffer (the minimum across all scenarios)
- Whether the pool is solvent under all scenarios

---

## 4. Concentration Risk Scoring (`concentration.ts`)

Concentration risk measures how correlated a new policy is with the existing portfolio. High concentration means a single event (airline outage, weather system, route disruption) could trigger many policies simultaneously.

### Four Dimensions

| Dimension | Weight | Calculation |
|-----------|--------|-------------|
| Route | 0.35 | Fraction of existing policies on the same origin-destination pair |
| Airline | 0.30 | Fraction of existing policies on the same airline |
| Date | 0.25 | Date proximity scoring: exact match = 1.0, within +/- 1 day = 0.5, else 0 |
| Weather Corridor | 0.10 | Fraction of existing policies in the same weather corridor (optional) |

### Composite Score

```
Concentration Score = (Route * 0.35) + (Airline * 0.30) + (Date * 0.25) + (Weather * 0.10)
```

The score ranges from 0 (no concentration) to 1 (maximum concentration). Capped at 1.0.

### Warning Thresholds

- Route concentration > 50%: Warning emitted
- Airline concentration > 50%: Warning emitted
- Date concentration > 50%: Warning emitted
- Overall score > 70%: High concentration warning

These warnings are included in the quote response and the underwriting memo.

---

## 5. Flight Risk Assessment (`flight-risk.ts`)

### Adjusted Delay Probability

The probability that a flight will be delayed enough to trigger a payout is estimated by combining four factors:

```
Adjusted Rate = Historical Rate * Seasonal Factor * Airline Factor * Weather Factor
Probability of Delay = min(Adjusted Rate, 0.95)
```

The probability is capped at 0.95 to prevent extreme pricing.

### Seasonal Factors (by month)

| Month | Factor | Rationale |
|-------|--------|-----------|
| January | 1.25 | Winter storms |
| February | 1.15 | Late winter |
| March | 1.05 | Transition |
| April | 1.00 | Baseline |
| May | 0.95 | Low-risk |
| June | 1.10 | Summer thunderstorms |
| July | 1.15 | Peak thunderstorm season |
| August | 1.05 | Late summer |
| September | 1.00 | Baseline |
| October | 1.00 | Baseline |
| November | 1.10 | Early winter / holidays |
| December | 1.30 | Winter storms + holiday volume |

### Airline Reliability Factors

| Airline | IATA | Factor | Note |
|---------|------|--------|------|
| United | UA | 1.15 | Higher delay rate |
| American | AA | 1.05 | Slightly above average |
| Delta | DL | 0.90 | Best on-time performance |
| Southwest | SW/WN | 1.10 | Weather-exposed network |
| JetBlue | B6 | 1.08 | Northeast hub exposure |
| Spirit | NK | 1.12 | Tight turnaround schedules |
| Frontier | F9 | 1.10 | Budget carrier patterns |
| Default | -- | 1.00 | Unknown airlines get neutral factor |

### Weather Factor

```
Weather Factor = 1.0 + Weather Risk Score
```

Linear interpolation: a weather risk score of 0 produces 1.0x (no amplification), a score of 1.0 produces 2.0x (doubles the delay probability).

### Confidence Band

The confidence band reflects data quality and is used to set the risk load factor:

- **High**: Historical rate is moderate (0.05--0.5) and weather score is moderate (<=0.5). The model has good signal.
- **Low**: Historical rate is very low (<0.02) or very high (>0.7), or weather score exceeds 0.8. The model is operating at its edges.
- **Medium**: Everything else.

### Risk Drivers

The assessment generates human-readable driver explanations:
- Seasonal elevation (when factor > 1.1)
- Airline reliability (above or below average)
- Weather amplification (when risk score > 0.3)
- Probability cap reached (when adjusted rate >= 0.95)

---

## 6. Underwriting Decision Logic (`underwriting.ts`)

### Decision Rules

The `determineRecommendation` function applies three rules in order:

**Hard Declines (evaluated first):**
- Reserve sufficiency after issuance < 1.0: The pool cannot cover this policy's exposure
- Premium exceeds 50% of the requested payout: The risk is so high that the policy is economically unviable for the policyholder

**Approve (all conditions must be true):**
- Reserve sufficiency after issuance > 1.5
- Probability of delay < 0.4
- Concentration score < 0.7

**Review (everything else):**
- Falls between the approve and decline thresholds
- Requires manual actuarial review before binding

### Additional Warnings

Beyond the concentration warnings, the underwriting result includes:
- Reserve sufficiency below 1.5 target (even if above 1.0)
- Delay probability above 50%

### Underwriting Memo

A structured markdown memo is generated with the following sections:
1. Recommendation (APPROVE / REVIEW / DECLINE)
2. Risk Assessment (probability, confidence, concentration score)
3. Premium Build-up (expected loss, risk load, expense load, buffer load, total)
4. Reserve Impact (sufficiency and solvency before/after)
5. Risk Drivers (from flight risk assessment)
6. Concentration Warnings (from concentration scoring)

This memo is generated by the actuarial engine as a baseline. When AI is available, `AiOrchestrationService` replaces it with a more detailed narrative memo from Anthropic.

---

## Limitations and Assumptions

### Model Limitations

1. **Delay probability estimation is multiplicative**: The model assumes seasonal, airline, and weather factors are independent multipliers. In reality, they may interact non-linearly (e.g., a winter storm + a tight-turnaround airline may have a super-linear effect).

2. **Historical rates are point estimates**: The model uses a single delay probability from the flight data adapter. A production system would use the full delay distribution (p50, p90, p95) and compute trigger probability as P(delay >= threshold) from the CDF.

3. **Concentration scoring is portfolio-level only**: The model scores concentration against the current pool portfolio. Cross-pool concentration (if multiple pools cover the same routes) is not considered.

4. **Weather risk is coarse**: The mock adapter returns seasonal weather scores. A production system would use actual forecast data (NWS, ECMWF) with airport-specific risk models.

5. **No dynamic repricing**: Quotes have a fixed 30-minute TTL. The premium does not adjust in real-time based on changing conditions between quote and purchase.

6. **Single-peril model**: Each policy covers one peril (flight delay). Multi-peril or aggregate-excess structures are not supported in the MVP.

### Assumptions

- All monetary values are in RLUSD (Ripple's stablecoin, 1:1 USD peg)
- Reserve accounts are single-currency (no multi-currency hedging)
- Policyholders receive full payout when trigger is met (no tiered payouts in the actuarial engine, though the pool's `payoutRulesJson` supports tiers)
- The expense ratio (8%) is fixed across all pools in the MVP
- The reserve deficit contribution (buffer load) is 0 in the MVP -- future work would compute this based on the pool's distance from its target reserve ratio
