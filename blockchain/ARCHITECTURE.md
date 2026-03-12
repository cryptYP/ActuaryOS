# gethr Blockchain Architecture

Detailed architecture document for the gethr blockchain backend. For integration with the traditional FastAPI backend, see [docs/INTEGRATED_ARCHITECTURE.md](docs/INTEGRATED_ARCHITECTURE.md).

---

## Table of Contents

1. [On-Chain Program Design](#1-on-chain-program-design)
2. [Bridge Layer Design](#2-bridge-layer-design)
3. [gUSD Stablecoin Mechanics](#3-gusd-stablecoin-mechanics)
4. [DEX Integration](#4-dex-integration)
5. [Cross-Chain Bridging](#5-cross-chain-bridging)
6. [Privacy Layer](#6-privacy-layer)
7. [Webhook Handling](#7-webhook-handling)
8. [Transaction Persistence](#8-transaction-persistence)
9. [Chainlink CRE Integration](#9-chainlink-cre-integration)
10. [Security Model](#10-security-model)
11. [Modular Configuration](#11-modular-configuration)

---

## 1. On-Chain Program Design

### Program Architecture

All five Anchor programs follow a consistent pattern:

```
programs/gethr_<name>/
  src/
    lib.rs              # Program entry point, declare_id!, instruction dispatch
    state.rs            # Account structs (PDA seeds, space calculations)
    errors.rs           # Custom error enum
    instructions/
      mod.rs            # Re-exports all instruction handlers
      initialize.rs     # Program initialization (one-time setup)
      <action>.rs       # Individual instruction handlers
  Cargo.toml            # anchor-lang 0.30.1, anchor-spl 0.30.1
```

### PDA (Program Derived Address) Strategy

Each program uses deterministic PDAs for account discovery:

| Program | PDA Seeds | Description |
|---------|-----------|-------------|
| `gethr_escrow` | `[b"escrow", user.key, mint.key]` | Per-user, per-token escrow vault |
| `gethr_escrow` | `[b"escrow_config"]` | Global escrow configuration |
| `gethr_lending` | `[b"position", user.key, position_id]` | Individual credit position |
| `gethr_lending` | `[b"lending_config"]` | Global lending parameters |
| `gethr_settlement` | `[b"settlement", merchant.key, tx_id]` | Settlement record |
| `gethr_settlement` | `[b"settlement_config"]` | Global settlement config |
| `gethr_kyc_gate` | `[b"kyc", user.key]` | KYC attestation for user |
| `gethr_kyc_gate` | `[b"kyc_config"]` | KYC authority config |
| `gethr_stablecoin` | `[b"gusd_config"]` | gUSD global configuration |
| `gethr_stablecoin` | `[b"gusd_mint"]` | gUSD mint authority PDA |

### Cross-Program Invocations (CPIs)

```
gethr_settlement
  └─ CPI → gethr_escrow (release collateral on settlement)
  └─ CPI → gethr_lending (mark position settled)

gethr_lending
  └─ CPI → gethr_escrow (reserve collateral on position open)
  └─ CPI → gethr_kyc_gate (verify KYC before position creation)

gethr_stablecoin
  └─ CPI → gethr_escrow (verify collateral backing before mint)
```

### Account Structures

**Escrow Vault Account** (gethr_escrow):
- `authority`: Pubkey — escrow owner
- `mint`: Pubkey — SPL token mint
- `amount_reserved`: u64 — currently locked amount
- `amount_available`: u64 — available for new reservations
- `status`: enum (Active, Frozen, Liquidating)
- `created_at`: i64 — Unix timestamp
- `bump`: u8 — PDA bump seed

**Credit Position** (gethr_lending):
- `borrower`: Pubkey — position owner
- `original_amount`: u64 — initial loan amount (lamports)
- `outstanding_amount`: u64 — remaining balance
- `interest_rate_bps`: u16 — annual rate in basis points
- `accrued_interest`: u64 — accumulated interest
- `collateral_value`: u64 — collateral USD value at open
- `ltv_at_open`: u16 — LTV ratio in basis points
- `status`: enum (Active, Repaid, Defaulted)
- `opened_at`: i64
- `due_at`: i64
- `last_interest_accrual`: i64

**gUSD Config** (gethr_stablecoin):
- `authority`: Pubkey — admin authority
- `mint`: Pubkey — gUSD SPL mint address
- `total_supply`: u64 — total gUSD minted
- `total_backing`: u64 — total collateral backing (USD value)
- `interest_rate_bps`: u16 — annual interest rate
- `last_accrual`: i64 — last interest accrual timestamp
- `min_collateral_ratio`: u16 — minimum collateral ratio (basis points)
- `is_paused`: bool — emergency pause flag

---

## 2. Bridge Layer Design

### Rail Architecture

The bridge layer abstracts five asset rails behind a unified interface:

```
unified_collateral.py
  │
  ├── cash_rail.py        ── USD ledger entries (Supabase)
  ├── bank_rail.py        ── Plaid balance check + Column ACH/wire
  ├── crypto_rail.py      ── SPL token balances + Jupiter swaps
  ├── brokerage_rail.py   ── Alpaca equity positions
  └── rwa_rail.py         ── Ondo USDY/OUSG + Centrifuge tokens
```

### Waterfall Allocation

When a card tap requires collateral, the `unified_collateral.py` module allocates across rails in priority order (11 tiers):

1. Cash balance (USD)
2. USDC stablecoin balance
3. USDT stablecoin balance
4. gUSD balance
5. Other stablecoins (DAI, FRAX)
6. SOL (at 50% LTV)
7. BTC (at 60% LTV)
8. ETH (at 55% LTV)
9. Blue-chip equities (at 40% LTV)
10. RWA tokens (at 30% LTV)
11. Alt-coins (at 20% LTV)

Each tier has a configurable LTV ratio. The engine stops once the required amount is fully covered.

### Settlement Engine

`settlement_engine.py` selects the optimal settlement path based on:

- **Token type**: Same-chain vs cross-chain
- **Amount**: Micro (<$1) vs standard vs large (>$10k)
- **Merchant preference**: Fiat vs crypto settlement
- **Cost optimization**: Gas + slippage + bridge fees
- **Latency requirement**: Instant vs batched

The 7 paths are evaluated and scored. The engine picks the lowest-cost path that meets the latency constraint.

---

## 3. gUSD Stablecoin Mechanics

### Overview

gUSD is an interest-backed stablecoin minted on Solana as an SPL token. It is not a reserve-backed stablecoin — it is backed by the interest revenue generated from gethr's lending positions.

### Mint/Burn Flow

```
Mint:
  1. User deposits collateral (any supported asset)
  2. Bridge calculates USD value via price feeds
  3. If collateral_ratio >= min_collateral_ratio:
     - CPI to gethr_stablecoin::mint_gusd
     - Mint gUSD to user's ATA
     - Update total_supply and total_backing

Burn:
  1. User sends gUSD to burn
  2. CPI to gethr_stablecoin::burn_gusd
  3. Reduce total_supply
  4. Release proportional collateral back to user
```

### Interest Accrual

- Interest accrues continuously based on `interest_rate_bps`
- `accrue_interest` instruction can be called by anyone (permissionless crank)
- Accrued interest increases `total_backing` without minting new gUSD
- This makes each gUSD worth slightly more over time (rebase model)
- Interest source: lending position interest payments flow into backing

### Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `interest_rate_bps` | 500 (5%) | Annual interest rate in basis points |
| `min_collateral_ratio` | 15000 (150%) | Minimum collateral-to-gUSD ratio |
| `is_paused` | false | Emergency pause for mint/burn |

---

## 4. DEX Integration

### Why Jupiter

Jupiter is the primary DEX aggregator for Solana because:

- **Best execution**: Aggregates across Raydium, Orca, Meteora, Lifinity, and 20+ venues
- **Route optimization**: Multi-hop routing for minimal slippage
- **API simplicity**: Single v6 API for quotes + swaps
- **Versioned transactions**: Supports Solana's versioned transaction format
- **Slippage protection**: Built-in slippage limits and price impact warnings

### Swap Flow

```
1. Bridge calls Jupiter v6 /quote endpoint
   - inputMint, outputMint, amount, slippageBps
2. Jupiter returns route with expectedOutput and priceImpact
3. Bridge validates: priceImpact < MAX_PRICE_IMPACT (configurable, default 1%)
4. Bridge calls Jupiter v6 /swap endpoint
   - Receives serialized transaction
5. Bridge signs and submits to Solana
6. On confirmation, bridge updates settlement record
```

### Batch Balance Checking

The `crypto_rail.py` uses `getMultipleAccounts` RPC call to batch-check token balances across all user ATAs in a single request, reducing RPC calls.

---

## 5. Cross-Chain Bridging

### Wormhole CCTP (Current)

Used for cross-chain USDC transfers (Solana <-> EVM chains):

```
Solana → EVM:
  1. Burn USDC on Solana via Circle's CCTP contract
  2. Wormhole guardian network observes and signs attestation
  3. Relay attestation to destination EVM chain
  4. Mint USDC on destination via Circle's MessageTransmitter

EVM → Solana:
  Reverse of above
```

- **Supported chains**: Ethereum, Polygon, Base, Arbitrum, Avalanche
- **Finality**: ~15 minutes (Solana finality + guardian consensus + destination confirmation)
- **Fee**: Circle CCTP is feeless; gas on destination chain is the only cost

### Chainlink CCIP (Future)

Planned for non-USDC cross-chain transfers. Will use Chainlink CCIP for:
- Arbitrary token transfers
- Cross-chain message passing (settlement confirmations)
- Programmable token transfers with data payloads

---

## 6. Privacy Layer

### Jito Bundle Submission

For privacy-sensitive transactions (large settlements, liquidations), the bridge submits transactions as Jito bundles:

- **Bundle submission**: Transactions sent to Jito block engine instead of public mempool
- **MEV protection**: Prevents front-running of large swaps
- **Atomicity**: Bundle either fully executes or fully reverts

### Order Splitting

Large orders (>$50k equivalent) are automatically split:

```
$100k settlement → 5 x $20k transactions
  - Each submitted with random delay (0-500ms)
  - Different fee payers for each
  - Prevents order-book impact detection
```

### Log Sanitization

- Transaction memos never contain user PII
- Settlement amounts are rounded to prevent fingerprinting
- Wallet addresses are hashed in application logs
- Raw Solana transaction data is not stored in Supabase — only settlement references

---

## 7. Webhook Handling

### Stripe Card Webhook Flow

`webhook_handler.py` processes Stripe Issuing webhooks:

```
Stripe → Ashmit's FastAPI /api/v1/webhooks/stripe
  → Signature verification (Stripe signing secret)
  → Event type routing:
     - issuing_authorization.request → authorize_card_tap()
     - issuing_authorization.created → log_authorization()
     - issuing_transaction.created  → process_clearing()
     - issuing_transaction.updated  → update_settlement()
```

### Authorization Flow

```
authorize_card_tap(event):
  1. Extract user_id, amount, merchant from webhook payload
  2. Call unified_collateral.check_spending_power(user_id)
  3. If spending_power >= amount:
     a. Reserve collateral via waterfall
     b. Create credit position if needed
     c. Return {approved: true}
  4. Else:
     Return {approved: false, reason: "insufficient_funds"}
```

### Clearing/Settlement Flow

```
process_clearing(event):
  1. Match to existing authorization by provider_ref
  2. Calculate merchant payout = amount - 1.5% fee
  3. Select settlement path via settlement_engine
  4. Execute settlement
  5. Record via persistence layer
```

---

## 8. Transaction Persistence

### Architecture

`persistence.py` provides a dual-write strategy:

```
PersistenceManager
  ├── SupabasePersistence (primary)
  │   └── Writes to Supabase tables:
  │       - blockchain_transactions
  │       - settlement_records
  │       - collateral_events
  └── InMemoryPersistence (fallback)
      └── Thread-safe dict with TTL eviction
          Used when Supabase is unavailable
```

### Retry Logic

- Failed Supabase writes are queued in-memory
- Background task retries every 30 seconds
- After 5 failures, event is logged to stderr and dropped
- In-memory fallback has a 10,000 entry limit with LRU eviction

### Shared Tables

The persistence layer writes to Supabase tables that Ashmit's backend also reads:
- `blockchain_transactions` — Solana tx signatures, status, amounts
- `settlement_records` — Settlement path used, merchant payout, fees
- `collateral_events` — Reserve/release/liquidation events

---

## 9. Chainlink CRE Integration

### Workflow Overview

Four Go workflows run on Chainlink CRE nodes:

**price_monitor.go**
- Subscribes to Chainlink Data Streams for SOL, BTC, ETH, and top-20 tokens
- Pushes price updates to the bridge layer via webhook
- Triggers margin alerts when collateral value drops below threshold

**margin_enforcer.go**
- Monitors all active credit positions
- When LTV exceeds `max_ltv_ratio` (default 85%):
  1. Sends margin call notification
  2. Waits `margin_call_grace_period` (default 1 hour)
  3. If still breached, triggers auto-liquidation via `gethr_escrow::liquidate_collateral`

**settlement_finalizer.go**
- Monitors pending cross-chain settlements
- Confirms destination chain finality
- Updates settlement status via bridge webhook

**kyc_privacy.go**
- Performs ZK-style KYC verification
- Verifies KYC attestation without revealing PII
- Issues on-chain attestation via `gethr_kyc_gate::verify_kyc`

### Configuration

Chainlink workflows are configured via `chainlink/config/workflow_config.toml`:
- Node URLs, authentication
- Price feed IDs
- Margin thresholds
- Settlement confirmation block counts

---

## 10. Security Model

### Compute Budget Management

All Solana transactions set explicit compute budgets:

| Operation | Compute Units | Priority Fee |
|-----------|--------------|--------------|
| Escrow reserve | 200,000 | Dynamic (median + 20%) |
| Lending create | 300,000 | Dynamic |
| Settlement execute | 400,000 | Dynamic |
| gUSD mint | 250,000 | Dynamic |
| Liquidation | 500,000 | High priority (90th percentile) |

### Retry Logic

```
Solana RPC calls use exponential backoff:
  - Max retries: 5
  - Base delay: 200ms
  - Max delay: 10s
  - Jitter: +/- 50ms
  - Retryable errors: 429, 503, BlockhashNotFound, TransactionExpired
  - Non-retryable: InstructionError, InsufficientFunds, AccountNotFound
```

### RPC Batching

- Balance checks batch up to 100 accounts per `getMultipleAccounts` call
- Transaction submission uses `sendTransaction` with `skipPreflight: false` in production
- WebSocket subscriptions for real-time confirmation instead of polling

### Authority Model

- Each program has a single `authority` (upgrade authority)
- Operational signers are separate from upgrade authority
- Multi-sig planned for mainnet (Squads protocol)
- All config updates require authority signature
- gUSD pause can be triggered by authority only

---

## 11. Modular Configuration

All configurable values are centralized in `bridge/config.py`:

### Solana Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `SOLANA_RPC_URL` | `https://api.devnet.solana.com` | RPC endpoint |
| `SOLANA_WS_URL` | `wss://api.devnet.solana.com` | WebSocket endpoint |
| `SOLANA_COMMITMENT` | `confirmed` | Transaction commitment level |
| `COMPUTE_UNIT_LIMIT` | `400000` | Default compute budget |
| `PRIORITY_FEE_PERCENTILE` | `50` | Fee percentile for dynamic pricing |

### Settlement Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `MERCHANT_FEE_BPS` | `150` | Merchant fee in basis points (1.5%) |
| `MAX_PRICE_IMPACT_BPS` | `100` | Maximum acceptable DEX price impact |
| `SETTLEMENT_TIMEOUT_SECS` | `300` | Settlement execution timeout |
| `ORDER_SPLIT_THRESHOLD` | `50000` | USD amount above which orders are split |
| `JITO_TIP_LAMPORTS` | `10000` | Jito bundle tip amount |

### Lending Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `MAX_LTV_RATIO` | `0.85` | Maximum loan-to-value before liquidation |
| `MARGIN_CALL_LTV` | `0.75` | LTV threshold for margin call |
| `MARGIN_CALL_GRACE_SECS` | `3600` | Grace period before auto-liquidation |
| `DEFAULT_INTEREST_RATE_BPS` | `500` | Default annual interest rate |
| `MAX_POSITION_AMOUNT` | `1000000` | Maximum single position in USD |

### gUSD Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `GUSD_MIN_COLLATERAL_RATIO` | `15000` | Minimum collateral ratio (150%) |
| `GUSD_INTEREST_RATE_BPS` | `500` | Annual interest rate for backing |
| `GUSD_MAX_MINT_AMOUNT` | `1000000` | Maximum single mint in USD |

### Privacy Configuration

| Key | Default | Description |
|-----|---------|-------------|
| `ENABLE_JITO_BUNDLES` | `true` | Use Jito for MEV protection |
| `LOG_SANITIZE_WALLETS` | `true` | Hash wallet addresses in logs |
| `ORDER_SPLIT_ENABLED` | `true` | Enable large order splitting |
| `ORDER_SPLIT_JITTER_MS` | `500` | Max random delay between split orders |
