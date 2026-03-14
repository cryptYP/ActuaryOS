# ActuaryOS Testing Plan

## Overview

ActuaryOS uses Vitest as the test runner across all packages. Tests are organized into three layers: unit tests for the actuarial engine, conformance tests for adapter interfaces, and a smoke test for the full API.

Total test count: **120+ test cases** across 10 test files.

---

## Layer 1: Actuarial Engine Unit Tests

**Package**: `packages/actuarial`
**Runner**: `vitest` via `pnpm --filter @actuaryos/actuarial test`
**Config**: `packages/actuarial/vitest.config.ts`

These tests validate the pure mathematical functions that form the core pricing and risk logic. They have zero dependencies on databases, adapters, or external services.

### pricing.test.ts

Tests for `calculateExpectedLoss` and `calculatePremium`:

- Basic multiplication (P * Payout = Expected Loss)
- Zero probability returns zero expected loss
- Zero payout returns zero expected loss
- High probability (0.95) computation
- Fractional value precision (5 decimal places)
- Full premium build-up for a standard case (EL + RL + ExL + BL)
- Buffer load from reserve deficit contribution
- Zero risk load factor (premium = EL + ExpenseLoad only)
- Zero probability (premium equals buffer load only)
- Maximum risk load factor (0.40)
- Result object contains all required fields
- Premium equals sum of all components (invariant check)

### reserve.test.ts

Tests for `calculateLossRatio`, `calculateReserveSufficiency`, and `assessReserveImpact`:

- Loss ratio: basic computation, zero claims, zero premium (returns 0), non-zero claims with zero premium (returns Infinity)
- Reserve sufficiency: basic ratio, zero liabilities (returns Infinity), equal values (returns 1.0)
- Reserve impact: verifies before/after sufficiency and solvency buffer calculations, ensures new liabilities include full payout exposure, validates available balance decreases by expected loss

### solvency.test.ts

Tests for `calculateSolvencyBuffer`, `calculateScenarioStress`, and `runScenarioAnalysis`:

- Solvency buffer: positive (solvent), zero (breakeven), negative (insolvent)
- Scenario stress: each severity multiplier (1.0x, 1.5x, 2.5x, 4.0x)
- Scenario analysis: returns all 4 scenarios, verifies worst-case buffer is the minimum, verifies `isSolventUnderAllScenarios` flag
- Edge case: large reserves (solvent under all scenarios)
- Edge case: small reserves (insolvent under severe/black swan)

### concentration.test.ts

Tests for `calculateConcentrationScore`:

- Empty portfolio returns score 0
- Single matching policy (route, airline, date all match)
- Mixed portfolio with partial matches
- Date proximity scoring (+/- 1 day = 0.5 weight)
- Weather corridor contribution (when provided on both sides)
- Warning generation thresholds (route > 50%, airline > 50%, date > 50%, overall > 70%)
- Score capping at 1.0
- Dimension weight verification (route 0.35, airline 0.30, date 0.25, weather 0.10)

### flight-risk.test.ts

Tests for `assessFlightRisk`:

- Base case: moderate historical rate, neutral weather, standard airline
- Seasonal amplification: December (1.30x) vs May (0.95x)
- Airline factors: UA (1.15x) vs DL (0.90x) vs unknown (1.0x)
- Weather amplification: high weather risk (1.0 score = 2.0x multiplier)
- Probability cap at 0.95
- Confidence band derivation: high (moderate rate, low weather), low (very low rate), low (very high weather)
- Risk driver generation: seasonal elevation, airline above-average, weather amplification, cap reached
- Combined factors multiplication

### underwriting.test.ts

Tests for `assembleUnderwritingResult` and decision logic:

- Approve case: good reserves, low probability, low concentration
- Decline case: reserve sufficiency after < 1.0
- Decline case: premium > 50% of requested payout
- Review case: borderline metrics (between approve and decline thresholds)
- Warning generation: reserve sufficiency below 1.5 target
- Warning generation: high delay probability (> 50%)
- Memo generation: contains recommendation, premium build-up, reserve impact
- Result object: all fields populated correctly
- Concentration warnings forwarded to result

---

## Layer 2: Adapter Conformance Tests

**Package**: `packages/adapters`
**Runner**: `vitest` via `pnpm --filter @actuaryos/adapters test`

These tests verify that each adapter (mock or live) correctly implements its interface contract. They catch interface drift and ensure mock behavior matches the expected API shape.

### xrpl.conformance.test.ts

Tests for `MockXrplAdapter`:

- `createPaymentIntent`: returns result with txHash, ledgerIndex, fromAddress, toAddress, amount, currency, status, explorerUrl
- `sendPayment`: returns `tesSUCCESS` status
- `createPayoutIntent`: returns payoutIntentId containing the claimId
- `executePayout`: returns valid result for a previously created payout intent
- `executePayout` with unknown ID: throws error
- `createEscrow`: returns escrowId, txHash, ledgerIndex, status
- `releaseEscrow`: returns result for a previously created escrow
- `releaseEscrow` with unknown ID: throws error
- `getTransactionStatus`: returns status, ledgerIndex, finalizedAt
- `getAccountInfo`: returns address, balance, currency, sequence, ownerCount
- `getAccountTransactions`: returns up to the requested limit
- `connect` / `disconnect` / `isConnected` / `getNetwork`: lifecycle methods work correctly

### liquid.conformance.test.ts

Tests for `MockLiquidAdapter`:

- `quoteReserveDeployment`: returns quoteId, notional, estimatedCost, estimatedSlippage, estimatedYield, liquidityWarning, expiresAt
- `quoteReserveDeployment` with high notional: triggers liquidity warning
- `executeReserveDeployment`: returns executedNotional, actualCost, actualSlippage, status (completed), txHash
- `executeReserveDeployment` with unknown quoteId: throws error
- `quoteReserveUnwind`: returns estimatedProceeds, estimatedSlippage
- `executeReserveUnwind`: returns result with completed status
- `getExecutionStatus`: returns status for a completed execution
- `getExecutionStatus` with unknown ID: throws error
- `getMarketSnapshot`: returns totalLiquidity, availableLiquidity, utilizationRate, currentYield, volatility
- Strategy-based yield: conservative < balanced < aggressive

### flight.conformance.test.ts

Tests for `MockFlightDataAdapter`:

- `getFlightStatus` for UA: returns 45-minute delay, "departed" status
- `getFlightStatus` for DL: returns 0-minute delay
- `getFlightStatus` for SW: returns "cancelled" status
- `getFlightStatus` for unknown airline: returns default fixture (15-minute delay)
- `getHistoricalDelayRate` for UA: returns 0.22 delay probability, 15000 sample size
- `getHistoricalDelayRate`: returns byMonth data for all 12 months
- `getWeatherRisk` in winter: returns riskScore 0.4, winter-related factors
- `getWeatherRisk` in summer: returns riskScore 0.3, thunderstorm factors
- `getWeatherRisk` in shoulder months: returns riskScore 0.15

---

## Layer 3: AI Provider Tests

**Package**: `packages/ai`
**Runner**: `vitest` via `pnpm --filter @actuaryos/ai test`

### mock-provider.test.ts

Tests for `MockAIProvider`:

- `generateStructured`: returns data, tokensUsed, durationMs, model
- `generateText`: returns text, tokensUsed, durationMs, model
- `generateMemo`: returns markdown, tokensUsed, durationMs, model
- Provider name matches constructor argument
- All methods resolve (no rejections)

---

## Layer 4: End-to-End Smoke Test

**Script**: `scripts/smoke-test.ts`
**Runner**: `pnpm smoke` (via `tsx scripts/smoke-test.ts`)

The smoke test runs against a live API server and exercises the full lifecycle:

1. Create a pool
2. Activate the pool
3. Deposit capital
4. Generate a quote (triggers actuarial engine + AI)
5. Accept the quote
6. Issue a policy (triggers XRPL payment intent + reserve earmarking)
7. Simulate a trigger event (triggers policy matching)
8. Evaluate a claim (triggers AI claims memo + payout intent creation)
9. Verify claim status
10. Get reserve balance (verify earmarking)
11. Get pool details (verify state)

Each step prints its result and the IDs of created entities. If any step fails, the script exits with a non-zero code and prints the error.

### Prerequisites

- Database must be running (`docker compose up -d`)
- Migrations must be applied (`pnpm db:migrate`)
- API server must be running (`pnpm dev`)

---

## Test Coverage by Domain

| Domain | Tests | Coverage |
|--------|-------|----------|
| Premium pricing | 12 | Expected loss, premium build-up, edge cases, component addition invariant |
| Reserve management | 10 | Loss ratio, sufficiency, impact assessment |
| Solvency analysis | 12 | Buffer calculation, stress multipliers, scenario analysis, edge cases |
| Concentration risk | 14 | All 4 dimensions, weight verification, warnings, date proximity |
| Flight risk | 16 | Seasonal, airline, weather factors, cap, confidence bands, drivers |
| Underwriting decisions | 12 | Approve/decline/review logic, warnings, memo generation |
| XRPL adapter | 14 | All 13 interface methods + error cases |
| Liquid adapter | 12 | All 6 interface methods + error cases + strategy validation |
| Flight data adapter | 10 | All 3 methods, airline-specific fixtures, seasonal weather |
| AI provider | 8 | All 3 methods, provider name, no rejections |
| **Total** | **120+** | |

---

## Running Tests

```bash
# All tests across all packages
pnpm test

# Actuarial engine only
pnpm --filter @actuaryos/actuarial test

# Adapter conformance only
pnpm --filter @actuaryos/adapters test

# AI provider only
pnpm --filter @actuaryos/ai test

# E2E smoke test (requires running server)
pnpm smoke

# Watch mode for development
pnpm --filter @actuaryos/actuarial test -- --watch
```

---

## What Each Layer Validates

| Layer | What It Tests | External Dependencies |
|-------|--------------|----------------------|
| Unit (actuarial) | Mathematical correctness, decision logic, edge cases | None |
| Conformance (adapters) | Interface contract compliance, mock determinism | None |
| AI (mock provider) | Provider interface shape, async behavior | None |
| Smoke (E2E) | Full API flow, service orchestration, database writes | PostgreSQL, running API server |
