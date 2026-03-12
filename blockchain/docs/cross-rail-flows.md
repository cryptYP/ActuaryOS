# gethr Cross-Rail Settlement Flows

All 7 settlement paths from card tap to merchant payment.

---

## Path A: Pure Cash

User has USD cash balance in their gethr account.

```
USER TAPS CARD ($50.00)
      |
      v
[Auth] Check USD balance >= $50.00 -----> APPROVE
      |
      v
[Settle T+0] Debit gethr USD ledger
      |
      v
[Settle T+1] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $50.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $0.00 (no crypto involved) |
| Interchange | ~$0.50 (merchant pays, split with BIN sponsor) |
| Latency (auth) | < 500ms |
| Settlement | T+1 |
| Risk | None (prefunded) |

---

## Path B: Crypto Direct USDC

User's collateral is already USDC. No swap needed.

```
USER TAPS CARD ($50.00)
      |
      v
[Auth] Check USDC collateral reservation >= $62.50 (80% LTV) ---> APPROVE
      |
      v
[Settle T+0] SettlementFinalizer: transfer_usdc
      |
      +---> Solana: gethr_settlement::transfer_usdc
      |         From: user's collateral ATA
      |         To:   gethr settlement wallet
      |         Amount: $50.75 ($50 + $0.75 fee)
      |
      v
[Settle T+0] gethr stages USD for BIN sponsor
      |
      v
[Settle T+1] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $50.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $0.75 (1.5%) |
| Solana tx cost | ~$0.001 |
| Latency (auth) | < 500ms |
| Settlement (crypto) | < 5 seconds |
| Settlement (merchant) | T+1 |
| Risk | Minimal (USDC = $1 peg) |

---

## Path C: Crypto -> DEX Swap -> USDC -> Merchant

User's collateral is non-USDC crypto (BTC, ETH, SOL). Requires Jupiter swap.

```
USER TAPS CARD ($50.00)
      |
      v
[Auth] Check collateral value >= $62.50 via PriceMonitor LTV ---> APPROVE
      |
      v
[Settle T+0, Step 1] SettlementFinalizer: jupiter swap
      |
      +---> Jupiter Aggregator (Solana)
      |         Input:  X SOL (worth ~$50.80)
      |         Output: $50.75 USDC
      |         Slippage: 0.5% max
      |         Route: SOL -> USDC (direct) or SOL -> wETH -> USDC (multi-hop)
      |
      v
[Settle T+0, Step 2] Transfer USDC to settlement wallet
      |
      +---> Solana: gethr_settlement::transfer_usdc
      |         Amount: $50.75
      |
      v
[Settle T+0] gethr stages USD for BIN sponsor
      |
      v
[Settle T+1] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $50.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $0.75 (1.5% gethr fee) |
| DEX spread | ~$0.025 (0.05%, captured by gethr) |
| DEX slippage | ~$0.05 (absorbed by user) |
| Solana tx cost | ~$0.002 (2 transactions) |
| Latency (auth) | < 500ms |
| Settlement (swap + transfer) | 5-15 seconds |
| Settlement (merchant) | T+1 |
| Risk | Price movement between auth and swap (~0.1% in 60s) |

---

## Path D: Stock -> Escrow -> T+1 -> Value Throughput -> Merchant

User's collateral includes equities held via Alpaca.

```
USER TAPS CARD ($50.00)
      |
      v
[Auth] Check stock collateral value >= $62.50 ---> APPROVE
      |    (uses Alpaca latest quote, checked by PriceMonitor)
      |
      v
[Settle T+0] MarginEnforcer (or SettlementFinalizer): Alpaca equity escrow
      |
      +---> Alpaca API: POST /v2/orders
      |         Symbol: AAPL
      |         Notional: $50.80
      |         Side: sell  (Alpaca API parameter)
      |         Type: market
      |         Time in force: day
      |
      v
[Settle T+0] Order fills (~1-30 seconds during market hours)
      |
      v
[Settle T+1] Alpaca settles escrow proceeds
      |
      +---> ACH or wire from Alpaca to gethr's FBO account
      |
      v
[Settle T+1/T+2] gethr stages USD for BIN sponsor
      |
      v
[Settle T+2] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $50.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $0.75 (1.5% gethr fee) |
| Alpaca commission | $0.00 (commission-free) |
| Latency (auth) | < 500ms |
| Settlement (equity escrow) | T+1 (equities standard) |
| Settlement (merchant) | T+2 |
| Risk | Market hours only; after-hours = extended settlement |
| Limitation | Cannot escrow stocks on weekends/holidays |

**Note:** Stock collateral has a lower effective LTV (70%) to account for the T+1 settlement delay and market-hours-only constraint.

---

## Path E: Hybrid Cash + Crypto

User wants to split: pay part from cash balance, part from crypto collateral.

```
USER TAPS CARD ($100.00)
      |
      v
[Auth] User config: 50% cash, 50% crypto
      |    Check: USD balance >= $50, crypto collateral >= $62.50
      |    ---> APPROVE
      |
      v
[Settle T+0, Leg 1: Cash]
      |    Debit gethr USD ledger: $50.00
      |
      v
[Settle T+0, Leg 2: Crypto]
      |    SettlementFinalizer: Jupiter swap + transfer
      |         SOL -> $50.75 USDC (including 1.5% fee on crypto portion)
      |
      v
[Settle T+0] Both legs complete. Stage USD for BIN sponsor.
      |
      v
[Settle T+1] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $100.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $0.75 (1.5% on crypto portion only) |
| Cash portion fee | $0.00 |
| Effective blended fee | 0.75% |
| Latency (auth) | < 500ms |
| Settlement (both legs) | < 15 seconds |
| Settlement (merchant) | T+1 |
| Risk | Only on crypto leg (price movement) |

---

## Path F: Hybrid Cash + Crypto + Stock

All three rails used. Waterfall priority: cash first, then crypto, then stock.

```
USER TAPS CARD ($200.00)
      |
      v
[Auth] Waterfall allocation:
      |    1. Cash balance: $80.00 available  -> allocate $80.00
      |    2. Crypto (SOL): $150 collateral   -> allocate $90.00 (at 80% LTV)
      |    3. Stock (AAPL): $100 collateral   -> allocate $30.00 (at 70% LTV)
      |    Total coverage: $200.00 ---> APPROVE
      |
      v
[Settle T+0, Leg 1: Cash]
      |    Debit gethr USD ledger: $80.00
      |
      v
[Settle T+0, Leg 2: Crypto]
      |    Jupiter swap: SOL -> $91.35 USDC ($90 + 1.5% fee)
      |    Transfer to settlement wallet
      |
      v
[Settle T+0, Leg 3: Stock] (async, takes longer)
      |    Alpaca equity escrow: $30.45 notional ($30 + 1.5% fee)
      |
      v
[Settle T+0] Cash + crypto legs complete -> partial stage
      |
[Settle T+1] Stock sale settles -> full stage
      |
      v
[Settle T+1/T+2] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $200.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $1.80 (1.5% on $120 non-cash portion) |
| Cash portion fee | $0.00 |
| Effective blended fee | 0.90% |
| Latency (auth) | < 500ms |
| Settlement (cash + crypto) | < 15 seconds |
| Settlement (stock) | T+1 |
| Settlement (merchant) | T+2 (waits for stock leg) |
| Risk | Stock: market hours. Crypto: price movement. |

---

## Path G: Full Waterfall (Maximum Collateral Utilization)

The system exhausts all available rails in priority order. This is the "last resort" path when a single rail cannot cover the full amount.

```
USER TAPS CARD ($500.00)
      |
      v
[Auth] Full waterfall computation:
      |
      |    PRIORITY 1: Cash (zero fee, instant)
      |    Available: $120.00 -> Allocate: $120.00
      |    Remaining: $380.00
      |
      |    PRIORITY 2: USDC (1.5% fee, instant, no swap risk)
      |    Collateral: $200 USDC (at 80% LTV = $160 spendable)
      |    Allocate: $160.00
      |    Remaining: $220.00
      |
      |    PRIORITY 3: Crypto non-USDC (1.5% fee + swap spread, instant)
      |    Collateral: 2 SOL @ $150 = $300 (at 80% LTV = $240 spendable)
      |    Allocate: $220.00
      |    Remaining: $0.00  --> FULLY COVERED
      |
      |    PRIORITY 4: Stock (1.5% fee, T+1 settlement)
      |    Not needed for this transaction.
      |
      |    ---> APPROVE
      |
      v
[Settle T+0]
      |
      |    Leg 1 (Cash):    Debit $120.00 from USD ledger
      |    Leg 2 (USDC):    Transfer $162.40 USDC ($160 + 1.5% fee)
      |    Leg 3 (SOL):     Jupiter swap: SOL -> $223.30 USDC ($220 + 1.5% fee)
      |
      v
[Settle T+0] All legs complete. Stage $500 USD for BIN sponsor.
      |
      v
[Settle T+1] BIN sponsor settles with merchant acquirer
      |
      v
MERCHANT RECEIVES $500.00
```

| Detail | Value |
|--------|-------|
| Fee to user | $5.70 (1.5% on $380 non-cash portion) |
| DEX spread | ~$0.11 (0.05% on SOL swap) |
| Cash portion fee | $0.00 |
| Effective blended fee | 1.14% |
| Solana tx cost | ~$0.004 (4 transactions) |
| Latency (auth) | < 500ms |
| Settlement (all legs) | < 15 seconds |
| Settlement (merchant) | T+1 |

---

## Summary Table

| Path | Rails Used | Fee Rate | Settlement | Risk Level |
|------|-----------|----------|------------|------------|
| A | Cash only | 0% | T+1 | None |
| B | USDC direct | 1.5% | T+1 | Minimal |
| C | Crypto -> DEX -> USDC | 1.5% + spread | T+1 | Low (price movement) |
| D | Stock -> escrow -> throughput | 1.5% | T+2 | Medium (market hours, T+1 delay) |
| E | Cash + Crypto | 0-1.5% blended | T+1 | Low |
| F | Cash + Crypto + Stock | 0-1.5% blended | T+2 | Medium |
| G | Full waterfall | 0-1.5% blended | T+1 or T+2 | Low-Medium |

---

## Waterfall Priority Logic

The settlement engine always follows this priority order to minimize fees and settlement latency for the user:

```
1. Cash (USD balance)     -> $0 fee, instant
2. USDC (stablecoin)      -> 1.5% fee, instant, no swap risk
3. Crypto (BTC/ETH/SOL)   -> 1.5% fee + 0.05% spread, instant, swap risk
4. Stock (equities)       -> 1.5% fee, T+1 delay, market hours only
```

This order optimizes for:
1. **Cost to user** (cash is free)
2. **Settlement speed** (crypto settles in seconds, stocks take a day)
3. **Risk** (USDC has no price risk, SOL does, stocks have the most)

The user can override the priority in their settings (e.g., "always use SOL first" for someone who wants to maintain cash reserves).
