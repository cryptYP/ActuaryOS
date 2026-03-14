# Sponsor Integration Map

## Ripple / XRPL

### Adapter Interface

`XrplAdapter` (defined in `packages/types/src/adapters.ts`) provides 13 methods across 4 categories:

**Payments:**
- `createPaymentIntent(params)` -- Creates a payment record without submitting to the ledger. Used for premium tracking in dev.
- `sendPayment(params)` -- Signs, submits, and waits for a Payment transaction on XRPL. Used in the live adapter.

**Payouts:**
- `createPayoutIntent(params)` -- Creates a payout intent (pending state) linked to a claim ID.
- `executePayout(payoutIntentId)` -- Executes the payout by calling `sendPayment` with the intent's parameters.

**Escrow:**
- `createEscrow(params)` -- Creates an EscrowCreate transaction with condition and cancel-after timestamp. For reserve locking.
- `releaseEscrow(params)` -- Creates an EscrowFinish transaction with fulfillment to release escrowed funds.

**Account Queries:**
- `getTransactionStatus(txHash)` -- Looks up a transaction by hash. Returns status, ledger index, and finalization time.
- `getAccountInfo(address)` -- Returns balance, currency, sequence number, and owner count.
- `getAccountTransactions(address, limit)` -- Returns recent transactions for an account.

**Connection:**
- `connect()` / `disconnect()` / `isConnected()` / `getNetwork()`

### What's Live vs Mocked

| Operation | Mock (`MockXrplAdapter`) | Live (`XrplLiveAdapter`) |
|-----------|------------------------|-------------------------|
| `createPaymentIntent` | Returns deterministic `MOCK_TX_XXXXXX` hash | Creates intent ID without ledger submission |
| `sendPayment` | Returns `tesSUCCESS` with mock hash | Signs, autofills, submits via `xrpl` SDK, waits for validation |
| `createPayoutIntent` | Returns `PAYOUT_{claimId}_{counter}` | Creates intent ID linked to claim |
| `executePayout` | Returns mock `tesSUCCESS` | Calls `sendPayment` with claim memo |
| `createEscrow` | Returns mock `ESCROW_{counter}` | Submits `EscrowCreate` tx on ledger |
| `releaseEscrow` | Returns mock result | Submits `EscrowFinish` tx on ledger |
| `getTransactionStatus` | Returns hardcoded `tesSUCCESS` | Calls `tx` command on XRPL |
| `getAccountInfo` | Returns mock balance (10000 XRP) | Calls `account_info` command |
| `getAccountTransactions` | Returns 3 mock transactions | Calls `account_tx` command |

### Where XRPL is Called

1. **Premium collection** (`PolicyService.issuePolicy`): Creates a payment intent when a policy is issued. Non-critical in dev -- catches and ignores errors.

2. **Capital deposit tracking** (`ReserveService.recordDeposit`): Creates a payment intent to record on-chain deposit. Non-critical.

3. **Claim payout** (`SettlementService.settleOnChain`): Creates a payout intent and executes it. This is the critical path -- creates a `ChainTransaction` record and `SettlementEvent` in the database. The payout intent is linked to the claim.

4. **Payout execution** (`PayoutService.executePayout`): Orchestrates the full settlement flow through `SettlementService`.

### Live Adapter Configuration

```
XRPL_ADAPTER=live
XRPL_NETWORK=testnet
XRPL_WSS_URL=wss://s.altnet.rippletest.net:51233
XRPL_OPERATOR_SEED=<wallet seed>
XRPL_RLUSD_ISSUER=<issuer address>
```

The live adapter uses `xrpl` v4.4.0 (official XRPL SDK). It connects via WebSocket, creates a `Wallet` from the seed, and uses `client.autofill` + `wallet.sign` + `client.submitAndWait` for transaction submission.

---

## Liquid Network (Blockstream)

### Adapter Interface

`LiquidAdapter` (defined in `packages/types/src/adapters.ts`) provides 6 methods:

- `quoteReserveDeployment(params)` -- Returns a quote with notional, estimated cost, slippage, yield, liquidity warning, and expiry time. Accepts strategy parameter (conservative/balanced/aggressive).
- `executeReserveDeployment(quoteId)` -- Executes a quoted deployment. Returns executed notional, actual cost/slippage, status, and tx hash.
- `quoteReserveUnwind(params)` -- Returns a quote for unwinding a deployed position. Includes estimated proceeds and slippage.
- `executeReserveUnwind(quoteId)` -- Executes a quoted unwind.
- `getExecutionStatus(executionId)` -- Returns current status of an execution.
- `getMarketSnapshot()` -- Returns current market data: total/available liquidity, utilization rate, yield, volatility.

### Mock Adapter Design

`MockLiquidAdapter` simulates realistic Liquid Network behavior:

**Cost Model:**
- Deployment cost: 0.2% of notional
- Deployment slippage: 0.1% of notional
- Unwind slippage: 0.15% of notional
- Execution variance: cost actual = estimate * 1.01, slippage actual = estimate * 0.98 (slight real-world variance)

**Yield by Strategy:**
- Conservative: 3.5% annualized
- Balanced: 6.2% annualized
- Aggressive: 11.8% annualized

**Liquidity Warnings:**
- Notional > $50,000 triggers "High notional may exceed available liquidity" warning
- Unwind > $50,000 triggers "High unwind may impact pool liquidity" warning

**Market Snapshot (fixed fixture):**
- Total liquidity: $1,000,000
- Available liquidity: $750,000
- Utilization rate: 25%
- Current yield: 5.2%
- Volatility: 8%

### Where Liquid is Used

1. **Reserve Terminal - Quote** (`LiquidReserveService.quoteDeployment`): Calculates surplus capital (available - reserve minimum), validates notional does not exceed surplus, gets a Liquid deployment quote, projects post-action reserve ratio and solvency buffer. Creates a `ReserveRebalanceIntent` record with 5-minute TTL.

2. **Reserve Terminal - Execute** (`LiquidReserveService.executeDeployment`): Validates the intent is pending and not expired, executes via Liquid adapter, deducts from available reserves, creates a `ReserveExecution` record.

3. **Reserve Terminal - Unwind** (`LiquidReserveService.quoteUnwind`): Similar to deployment but in reverse -- estimates proceeds from unwinding a position, projects reserve improvements.

### Reserve Terminal UX

The Reserve Terminal provides an institutional-style interface:
- View current reserve state (available, locked, total deposited, total withdrawn)
- Quote a deployment: select action (deploy/unwind/rebalance), enter notional, see projected metrics
- Review quote details: cost, slippage, yield estimate, liquidity warnings, post-action solvency
- Execute: confirm the quote before TTL expiry
- View execution history

---

## Anthropic (Claude)

### Where Anthropic is Called

`AiOrchestrationService` calls Anthropic for three memo types:

**1. Underwriting Memo** (`AiOrchestrationService.underwrite`)
- **Prompt**: `underwritingMemoPrompt` -- provides flight details, probability, expected loss, premium, reserve sufficiency before/after, solvency buffer before/after, concentration score, risk drivers, warnings, recommendation, and confidence band.
- **System prompt role**: "senior actuarial analyst producing a formal underwriting memo for parametric flight delay insurance"
- **Required sections**: Summary, Key Risk Drivers, Premium Adequacy Analysis, Reserve Impact Assessment, Concentration Risk, Scenario Sensitivity, Recommendation with Rationale, Caveats
- **Settings**: temperature 0.3, max 2000 tokens
- **Output**: Markdown memo stored as `AiArtifact` (type: `underwriting_memo`)

**2. Claims Decision Memo** (`AiOrchestrationService.generateClaimsMemo`)
- **Prompt**: `claimsMemoPrompt` -- provides policy ID, flight number, trigger threshold, actual delay, trigger met (yes/no), payout amount, premium paid, pool loss ratio post-claim.
- **System prompt role**: "senior claims analyst producing a claims decision explanation"
- **Required sections**: Summary, Trigger Evaluation, Payout Determination, Financial Impact, Decision
- **Settings**: temperature 0.3, max 1500 tokens
- **Output**: Markdown memo stored as `AiArtifact` (type: `claims_memo`)

**3. Reserve Health Memo** (`AiOrchestrationService.generateReserveMemo`)
- **Prompt**: `reserveMemoPrompt` -- provides pool name, available/locked reserves, sufficiency ratio, solvency buffer, loss ratio, active policies, total liabilities, and scenario stress results.
- **System prompt role**: "senior actuarial analyst producing a reserve health analysis memo"
- **Required sections**: Summary, Reserve Adequacy, Solvency Analysis, Loss Ratio Commentary, Stress Test Results, Recommendations, Risk Flags
- **Settings**: temperature 0.3, max 2000 tokens
- **Output**: Markdown memo stored as `AiArtifact` (type: `reserve_memo`)

### AI Run Tracking

Every Anthropic call is wrapped in an `AiRun` lifecycle:
1. Create `AiRun` record (status: running, input JSON, provider: anthropic, model)
2. Call the API
3. On success: update status to completed, record tokens used and duration
4. On failure: update status to failed, record error message
5. Create `AiArtifact` with the generated markdown
6. Emit `ai.memo.generated` domain event

### Best-Effort Design

All AI calls are wrapped in try/catch at the service level. If Anthropic fails:
- Quote generation still succeeds with the actuarial engine's baseline memo
- Claim evaluation still succeeds with a basic markdown decision summary
- The system is never blocked by AI availability

---

## Google (Gemini)

### Where Gemini is Called

Gemini is called once during the underwriting flow, before the Anthropic memo generation:

**Feature Extraction** (`AiOrchestrationService.underwrite`)
- **Prompt**: `featureExtractionPrompt` -- passes the raw application data as JSON string
- **System prompt**: "Extract structured features for underwriting analysis."
- **Schema**: Returns `{ riskCategory: string, seasonalRisk: string, routeComplexity: string }`
- **Purpose**: Enriches the application context before passing to Anthropic for narrative generation

### Dual-AI Pipeline

The pipeline is designed for complementary strengths:
1. **Gemini** (fast, structured): Extracts and normalizes structured data. Best for parsing, classification, and feature engineering.
2. **Anthropic** (deep, narrative): Generates human-readable memos with actuarial reasoning. Best for explanation, analysis, and judgment.

Gemini enrichment is optional -- if it fails, the Anthropic memo is still generated with the original application data.

---

## Integration Points Between Sponsors

### XRPL + Liquid
- Reserve management: XRPL tracks capital deposits on-chain, Liquid deploys surplus capital for yield. Both affect the same `reserve_accounts` balances.
- Reserve floor enforcement: `LiquidReserveService.quoteDeployment` validates that deployment notional does not breach the pool's reserve minimum (which is funded via XRPL deposits).

### XRPL + Anthropic
- Settlement + Audit: Every XRPL payout generates a `ChainTransaction` record AND triggers an AI claims memo. The audit trail links the chain transaction hash to the AI-generated decision rationale.
- Explorer URLs: XRPL explorer links are stored alongside AI memos, providing both machine-verifiable and human-readable records.

### Gemini + Anthropic
- Sequential pipeline: Gemini extracts features, Anthropic generates narrative. The Anthropic prompt includes the actuarial engine's quantitative analysis -- Gemini's structured output enriches the context.
