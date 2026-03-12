# gethr Payment Systems Architecture

Complete transaction lifecycle for every asset type, combined payment flows, escrow mechanics, lending positions, stablecoin issuance, and settlement finality.

---

## Table of Contents

1. [Payment System Overview](#1-payment-system-overview)
2. [Transaction Lifecycle (Universal)](#2-transaction-lifecycle-universal)
3. [Cash Payments](#3-cash-payments)
4. [Crypto Payments](#4-crypto-payments)
5. [Stock / Brokerage Payments](#5-stock--brokerage-payments)
6. [Bank (ACH/Wire) Payments](#6-bank-achwire-payments)
7. [RWA Token Payments](#7-rwa-token-payments)
8. [Combined / Multi-Rail Payments](#8-combined--multi-rail-payments)
9. [Escrow System](#9-escrow-system)
10. [Lending & Credit Positions](#10-lending--credit-positions)
11. [gUSD Stablecoin Issuance](#11-gusd-stablecoin-issuance)
12. [Interest Accrual](#12-interest-accrual)
13. [Liquidation](#13-liquidation)
14. [Fee Structure](#14-fee-structure)
15. [Settlement Finality](#15-settlement-finality)
16. [Webhook & Card Network Integration](#16-webhook--card-network-integration)
17. [Cross-Chain Settlement](#17-cross-chain-settlement)

---

## 1. Payment System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         USER TAPS CARD                              │
│                    (NFC / Apple Pay / Google Pay)                    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               v
┌─────────────────────────────────────────────────────────────────────┐
│                    CARD NETWORK (Stripe Issuing)                    │
│         issuing_authorization.request webhook → FastAPI             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ < 2 seconds
                               v
┌─────────────────────────────────────────────────────────────────────┐
│                   AUTHORIZATION PIPELINE (10 steps)                 │
│                                                                     │
│  1. Card valid?              6. Card controls (limits, categories)  │
│  2. Card not frozen?         7. Risk scoring (0-100)                │
│  3. Compliance clear?        8. Spending power calculation          │
│  4. KYC verified?            9. Route selection (waterfall)         │
│  5. Amount within limits?   10. Reserve collateral on-chain         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                    ┌──────────┼──────────┐
                    │          │          │
                    v          v          v
              ┌─────────┐ ┌────────┐ ┌──────────┐
              │  CASH   │ │ CRYPTO │ │  HYBRID  │
              │  ROUTE  │ │ ROUTE  │ │  ROUTE   │
              └────┬────┘ └───┬────┘ └────┬─────┘
                   │          │           │
                   v          v           v
┌─────────────────────────────────────────────────────────────────────┐
│                         SETTLEMENT                                  │
│                                                                     │
│  Cash: Ledger debit → BIN sponsor → Merchant (T+1)                 │
│  Crypto: Escrow → Jupiter swap → USDC → Merchant (T+0)             │
│  Stock: Escrow → Alpaca order → T+1 throughput → Merchant (T+2)    │
│  Bank: ACH hold → Plaid transfer → Column → Merchant (T+1-3)       │
│  RWA: Token lock → Ondo redeem → USDC → Merchant (T+1-3)           │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               v
┌─────────────────────────────────────────────────────────────────────┐
│                    CREDIT POSITION (if non-cash)                    │
│                                                                     │
│  Create position → Mint gUSD → Interest accrues daily               │
│  User repays → Burn gUSD → Release collateral → Close position      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. Transaction Lifecycle (Universal)

Every gethr transaction follows this 7-phase lifecycle regardless of asset type:

```
Phase 1: WEBHOOK RECEIPT
    Stripe Issuing → FastAPI webhook_handler
    │
    ├── Verify HMAC-SHA256 signature
    ├── Check replay protection (5-minute window)
    ├── Deduplicate via idempotency key
    └── Parse: user_id, card_id, amount_cents, merchant_info, auth_id

Phase 2: AUTHORIZATION (< 2 seconds)
    FastAPI payment_engine → blockchain bridge
    │
    ├── Check spending power across all 5 rails
    ├── Select route: cash → crypto → hybrid → stock → bank → RWA → decline
    ├── Calculate fees per rail
    └── Return APPROVE or DECLINE to Stripe

Phase 3: COLLATERAL RESERVATION
    unified_collateral.reserve_collateral()
    │
    ├── Waterfall allocation (11 tiers, see Section 8)
    ├── On-chain: gethr_escrow::reserve_collateral
    │   └── SPL token transfer: user ATA → program vault
    ├── Off-chain: ledger hold (cash, bank, stock)
    └── Persist: payment_authorizations + collateral_reservations tables

Phase 4: SETTLEMENT
    settlement_engine.settle()
    │
    ├── Cash: debit USD ledger
    ├── Crypto: Jupiter swap → USDC → merchant transfer
    ├── Stock: Alpaca equity escrow → T+1 value throughput
    ├── Bank: Plaid ACH → Column transfer
    └── RWA: Ondo/Centrifuge redemption → USDC

Phase 5: CREDIT POSITION (non-cash only)
    lending_bridge.create_position()
    │
    ├── On-chain: gethr_lending::create_position
    ├── Mint gUSD: gethr_stablecoin::mint_gusd
    ├── Set due_at: now + config.DUE_DAYS (default 30)
    └── Persist: credit_positions table

Phase 6: REPAYMENT
    lending_bridge.repay()
    │
    ├── Calculate accrued interest
    ├── Apply payment: interest first, then principal
    ├── On-chain: gethr_lending::repay
    ├── Burn gUSD: gethr_stablecoin::burn_gusd
    ├── If fully repaid: release all collateral
    └── Persist: repayments table + ledger journal

Phase 7: POSITION CLOSE
    lending_bridge.close_position()
    │
    ├── Verify outstanding = $0
    ├── On-chain: gethr_lending::close_position
    ├── On-chain: gethr_escrow::release_collateral
    │   └── SPL token transfer: program vault → user ATA
    └── Persist: update credit_positions.status = 'closed'
```

---

## 3. Cash Payments

The simplest path. No blockchain involved. No fees to user.

```
USER TAPS CARD ($50.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ spending_power_engine:                  │
│   cash_balance = $200.00                │
│   $200 >= $50 ✓                         │
│   route = "cash_only"                   │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: Ledger Hold                     │
│                                         │
│ ledger_v2_service.post_journal:         │
│   DEBIT  user_wallet:cash    $50.00     │
│   CREDIT platform:auth_hold  $50.00     │
│                                         │
│ User available balance: $150.00         │
│ Hold expires: 7 days                    │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: Clearing (T+0 to T+1)          │
│                                         │
│ Stripe sends clearing webhook           │
│   settled_amount may differ from auth   │
│                                         │
│ ledger_v2_service.post_journal:         │
│   DEBIT  platform:auth_hold  $50.00     │  ← reverse hold
│   CREDIT user_wallet:cash    $50.00     │
│                                         │
│   DEBIT  user_wallet:cash    $50.00     │  ← actual charge
│   CREDIT platform:settlement $50.00     │
│                                         │
│ BIN sponsor settles with merchant       │
└─────────────────┬───────────────────────┘
                  │
                  v
        MERCHANT RECEIVES $50.00

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $0.00               │
│ Interchange:        ~$0.50 (merchant)   │
│ Auth latency:       < 100ms             │
│ Settlement:         T+1                 │
│ On-chain txs:       0                   │
│ Collateral locked:  None                │
│ Credit position:    None                │
│ gUSD minted:        None                │
└─────────────────────────────────────────┘
```

---

## 4. Crypto Payments

### 4A. Stablecoin (USDC) — Direct Transfer

No DEX swap needed. Fastest crypto path.

```
USER TAPS CARD ($200.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ spending_power_engine:                  │
│   cash_balance = $0                     │
│   USDC holdings = 500 USDC             │
│   USDC LTV = 95% → $475 spendable      │
│   - reserve buffer (5%) = $23.75        │
│   = $451.25 crypto spending power       │
│   $451.25 >= $200 ✓                     │
│   route = "crypto_backed"               │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: On-Chain Collateral Reservation │
│                                         │
│ gethr_escrow::reserve_collateral        │
│   user ATA (USDC) ──$210.53──> vault    │
│   ($200 + $200*0.95 overcollateral)     │
│                                         │
│ PDA: [b"reservation", user, auth_id]    │
│ Status: Reserved                        │
│ LTV: 9500 bps (95%)                     │
│                                         │
│ Solana tx: compute budget (200K CU)     │
│            + reserve_collateral ix      │
│ Confirmation: WebSocket subscription    │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: Settlement (T+0, < 5 seconds)  │
│                                         │
│ settlement_engine._settle_crypto_fast:  │
│   Asset is USDC → skip Jupiter swap     │
│   Direct SPL transfer to merchant       │
│                                         │
│ gethr_settlement::settle_payment        │
│   vault ──$197.00──> merchant ATA       │
│   vault ──$3.00───> treasury (1.5% fee) │
│                                         │
│ OR via x402 protocol:                   │
│   Challenge: merchant returns 402       │
│   Response: sign SPL transfer           │
│   Verify: merchant confirms receipt     │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 4: Credit Position Created         │
│                                         │
│ gethr_lending::create_position          │
│   principal: $200.00                    │
│   collateral_value: $210.53             │
│   ltv_bps: 9500                         │
│   due_at: now + 30 days                 │
│                                         │
│ gethr_stablecoin::mint_gusd             │
│   Mint 200 gUSD to user                 │
│   MintRecord linked to position PDA     │
│                                         │
│ Interest starts after 7-day grace       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 5: Repayment (user-initiated)      │
│                                         │
│ User repays $200 + $0.82 interest       │
│ (5% APR, 30 days, after 7-day grace)    │
│                                         │
│ Interest: $200 × 500/10000 × 23/365     │
│         = $0.63                         │
│                                         │
│ gethr_stablecoin::burn_gusd(200)        │
│ gethr_lending::repay($200.63)           │
│ gethr_escrow::release_collateral        │
│   vault ──$210.53──> user ATA           │
│                                         │
│ Position closed. Collateral returned.   │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $3.00 (1.5%)        │
│ Interest:           $0.63 (5% APR)      │
│ Auth latency:       < 500ms             │
│ Settlement:         T+0 (< 5 seconds)   │
│ On-chain txs:       3 (reserve, settle, │
│                     create_position)     │
│ Collateral locked:  210.53 USDC         │
│ gUSD minted:        200                 │
│ Solana cost:        ~$0.003             │
└─────────────────────────────────────────┘
```

### 4B. Volatile Crypto (BTC/ETH/SOL) — Jupiter Swap

Requires DEX swap to convert to USDC for merchant payment.

```
USER TAPS CARD ($500.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ spending_power_engine:                  │
│   BTC holdings = 0.05 BTC @ $80,000    │
│   BTC value = $4,000                    │
│   BTC LTV = 65% → $2,600 spendable     │
│   - reserve buffer (5%) = $130          │
│   = $2,470 crypto spending power        │
│   $2,470 >= $500 ✓                      │
│   route = "crypto_backed"               │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: On-Chain Collateral Reservation │
│                                         │
│ gethr_escrow::reserve_collateral        │
│   user ATA (wBTC) ──0.0096 BTC──> vault │
│   ($500 / 0.65 LTV = $769.23 worth)     │
│                                         │
│ PDA: [b"reservation", user, auth_id]    │
│ Status: Reserved                        │
│ LTV: 6500 bps (65%)                     │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: Jupiter Swap (T+0, 5-15 sec)   │
│                                         │
│ crypto_rail.execute_swap():             │
│                                         │
│ Step 3a: Get quote                      │
│   GET jupiter.ag/v6/quote              │
│   inputMint: wBTC                       │
│   outputMint: USDC                      │
│   amount: 960000 (0.0096 BTC)           │
│   slippageBps: 50 (0.5%)               │
│                                         │
│ Step 3b: Check price impact             │
│   priceImpactPct: 0.03% ✓ (< 1%)       │
│   If > 5%: REJECT swap                  │
│   If > 1%: LOG WARNING                  │
│                                         │
│ Step 3c: Get swap transaction           │
│   POST jupiter.ag/v6/swap              │
│   Returns: base64 VersionedTransaction  │
│                                         │
│ Step 3d: Submit to Solana               │
│   Deserialize VersionedTransaction      │
│   Sign with authority keypair           │
│   send_raw_transaction()                │
│   Confirm via WebSocket                 │
│                                         │
│ Result: 0.0096 wBTC → 507.50 USDC      │
│ (includes 0.05% DEX spread)             │
│                                         │
│ If privacy layer enabled:               │
│   Route through Jito private mempool    │
│   MEV protection via bundle             │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 4: USDC Settlement                 │
│                                         │
│ gethr_settlement::settle_payment        │
│   USDC vault ──$500.00──> merchant      │
│   USDC vault ──$7.50───> treasury       │
│   (1.5% fee on $500)                    │
│                                         │
│ Swap surplus returned to user:          │
│   507.50 - 500.00 - 7.50 = $0.00       │
│   (spread absorbed by fee)              │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 5: Credit Position + gUSD          │
│                                         │
│ gethr_lending::create_position          │
│   principal: $500                       │
│   collateral_value: $769.23 (wBTC)      │
│   ltv_bps: 6500                         │
│                                         │
│ gethr_stablecoin::mint_gusd(500)        │
│ Interest: 5% APR after 7-day grace      │
│                                         │
│ Chainlink price_monitor watches BTC     │
│ If BTC drops → LTV rises → margin call  │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $7.50 (1.5%)        │
│ DEX spread:         ~$0.25 (0.05%)      │
│ DEX slippage:       ~$0.25 (0.05%)      │
│ Solana tx cost:     ~$0.006 (3 txs)     │
│ Auth latency:       < 500ms             │
│ Settlement:         T+0 (5-15 seconds)  │
│ On-chain txs:       4 (reserve, swap,   │
│                     settle, position)    │
│ Collateral locked:  0.0096 BTC          │
│ gUSD minted:        500                 │
│ Price risk:         BTC volatility       │
└─────────────────────────────────────────┘
```

### 4C. USDT — Stablecoin with Swap

USDT requires a small swap to USDC (USDC is the settlement currency).

```
USER TAPS CARD ($100.00)
      │
      v
┌─────────────────────────────────────────┐
│ Authorization: USDT LTV = 95%           │
│ Reserve: 105.26 USDT locked in vault    │
│                                         │
│ Jupiter swap: USDT → USDC              │
│   Near 1:1 (< 0.01% slippage)          │
│   Fee: 0.5% (lower than volatile)       │
│                                         │
│ settle_payment: $100 USDC → merchant    │
│ Fee: $0.50 (0.5% for stablecoin swap)   │
│                                         │
│ Credit position: $100, 95% LTV          │
│ gUSD minted: 100                        │
└─────────────────────────────────────────┘
```

---

## 5. Stock / Brokerage Payments

Equities are escrowed, not sold. Value throughput via T+1 settlement.

```
USER TAPS CARD ($1,000.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ spending_power_engine:                  │
│   AAPL holdings = 10 shares @ $200     │
│   AAPL value = $2,000                   │
│   Stock LTV = 70% → $1,400 spendable   │
│   Tech sector bonus: +5% → 75%         │
│   Blue chip (AAPL): +5% → 80%          │
│   Effective LTV: 80% → $1,600          │
│   - reserve buffer (5%) = $80           │
│   = $1,520 stock spending power         │
│   $1,520 >= $1,000 ✓                    │
│                                         │
│ Market hours check:                     │
│   Mon-Fri 9:30-16:00 ET ✓              │
│   After hours: -5% haircut             │
│   Weekend/holiday: DECLINE              │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: Equity Escrow (NOT a sale)      │
│                                         │
│ brokerage_rail.reserve():               │
│   Mark 6.25 AAPL shares as pledged      │
│   ($1,000 / 80% LTV = $1,250 collateral)│
│   In-memory reservation + Supabase      │
│                                         │
│ Note: shares are NOT sold at this point │
│ They are escrowed as collateral         │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: Settlement via Equity Escrow    │
│                                         │
│ settlement_engine._settle_brokerage():  │
│                                         │
│ Step 3a: Alpaca equity escrow order     │
│   POST /v2/orders                       │
│   symbol: AAPL                          │
│   notional: $1,015 ($1K + 1.5% fee)     │
│   side: sell                            │
│   type: market                          │
│   time_in_force: day                    │
│                                         │
│ Step 3b: Poll for fill (max 30 seconds) │
│   GET /v2/orders/{order_id}             │
│   Poll every 500ms                      │
│   Handle partial fills                  │
│                                         │
│ Step 3c: Order filled                   │
│   filled_qty: 5.075 shares              │
│   filled_avg_price: $200.00             │
│   fill_price * qty = $1,015.00          │
│                                         │
│ Note: This is VALUE THROUGHPUT          │
│ We escrow equity value, we do not       │
│ "sell" the user's stocks.               │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 4: T+1 Settlement                  │
│                                         │
│ Day 0: Order fills, proceeds pending    │
│ Day 1: Alpaca settles proceeds          │
│   ACH/wire from Alpaca → gethr FBO     │
│                                         │
│ gethr stages $1,000 for BIN sponsor     │
│                                         │
│ Day 1-2: BIN sponsor settles with       │
│ merchant acquirer                       │
│                                         │
│ MERCHANT RECEIVES $1,000.00             │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 5: Credit Position                  │
│                                         │
│ lending_bridge.create_position()        │
│   principal: $1,000                     │
│   collateral_type: "stock"              │
│   collateral_value: $1,250 (AAPL)       │
│   settlement_type: "T+1"                │
│                                         │
│ gUSD minted: 1,000                      │
│ Interest: 5% APR after grace period     │
│                                         │
│ Margin monitoring:                      │
│   Chainlink CRE polls AAPL price        │
│   If AAPL drops > 20%: margin call      │
│   Only during market hours              │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $15.00 (1.5%)       │
│ Alpaca commission:  $0.00               │
│ Auth latency:       < 500ms             │
│ Order fill:         1-30 seconds        │
│ Settlement:         T+2 (stock T+1 +    │
│                     merchant T+1)        │
│ On-chain txs:       1 (create_position) │
│ Collateral locked:  6.25 AAPL shares    │
│ gUSD minted:        1,000               │
│ Limitation:         Market hours only    │
└─────────────────────────────────────────┘
```

---

## 6. Bank (ACH/Wire) Payments

```
USER TAPS CARD ($2,000.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ Bank balance (via Plaid): $5,000        │
│ Bank LTV = 90% → $4,500 spendable      │
│ $4,500 >= $2,000 ✓                      │
│ route = "bank_only"                     │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: Plaid Transfer Authorization    │
│                                         │
│ bank_rail.reserve():                    │
│   POST plaid.com/transfer/              │
│         authorization/create            │
│   amount: $2,000                        │
│   type: debit                           │
│   network: ach                          │
│   account_id: user's linked account     │
│                                         │
│ Plaid returns: authorization_id         │
│ Status: authorized                      │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: ACH Transfer Initiation         │
│                                         │
│ bank_rail.settle():                     │
│   POST plaid.com/transfer/create        │
│   authorization_id: from step 2         │
│   amount: $2,030 ($2K + 1.5% fee)       │
│   description: "gethr payment"          │
│                                         │
│ OR via Column (if FBO configured):      │
│   POST column.com/transfers             │
│   type: book                            │
│   amount: $2,030                        │
│   from: user's Column sub-account       │
│   to: gethr FBO settlement account      │
│                                         │
│ Status: pending_ach                     │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 4: ACH Settlement (1-3 days)       │
│                                         │
│ Day 0: ACH initiated                    │
│ Day 1: ACH processes through Fed        │
│ Day 1-3: Funds arrive in gethr FBO      │
│                                         │
│ gethr stages $2,000 for BIN sponsor     │
│ BIN sponsor settles with merchant       │
│                                         │
│ MERCHANT RECEIVES $2,000.00             │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $30.00 (1.5%)       │
│ ACH cost:           ~$0.50              │
│ Auth latency:       < 500ms             │
│ Settlement:         T+1 to T+3          │
│ On-chain txs:       0                   │
│ Collateral locked:  $2,000 bank hold    │
│ Risk:               ACH return possible │
└─────────────────────────────────────────┘
```

---

## 7. RWA Token Payments

Real-world asset tokens (Ondo USDY, OUSG, Centrifuge tranches).

```
USER TAPS CARD ($5,000.00)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Authorization                   │
│                                         │
│ RWA holdings:                           │
│   USDY = 6,000 tokens @ $1.05 NAV      │
│   USDY value = $6,300                   │
│   USDY LTV = 90% → $5,670 spendable    │
│   $5,670 >= $5,000 ✓                    │
│   route = "rwa_backed"                  │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: RWA Token Lock                   │
│                                         │
│ rwa_rail.reserve():                     │
│   Lock 5,291 USDY tokens               │
│   ($5,000 / 90% LTV = $5,556 worth)     │
│   Record in collateral_reservations     │
│                                         │
│ Price source: Ondo API (get_price)      │
│   GET ondo.finance/api/v1/prices/USDY   │
│   NAV: $1.0504 per token                │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 3: Redemption (T+1 to T+3)         │
│                                         │
│ rwa_rail.settle():                      │
│   POST ondo.finance/api/v1/redemptions  │
│   token: USDY                           │
│   amount: 5,291 tokens                  │
│   destination: gethr USDC wallet        │
│                                         │
│ Ondo processes redemption:              │
│   T+0: Redemption request accepted      │
│   T+1: Tokens burned, USDC transferred  │
│                                         │
│ Centrifuge (if tranche tokens):         │
│   Epoch-based settlement                │
│   May take 1-7 days depending on pool   │
│                                         │
│ Result: $5,556 USDC received            │
│ Fee deducted: $75.00 (1.5%)             │
│ Merchant payment staged: $5,000         │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ SUMMARY                                │
│                                         │
│ Fee to user:        $75.00 (1.5%)       │
│ Auth latency:       < 500ms             │
│ Settlement:         T+1 to T+3          │
│ On-chain txs:       1 (EVM redemption)  │
│ Collateral locked:  5,291 USDY          │
│ gUSD minted:        5,000               │
│ Risk:               NAV fluctuation      │
│                                         │
│ RWA LTV by type:                        │
│   USDY:     90% (yield-bearing stable)  │
│   OUSG:     85% (US treasuries)         │
│   Senior:   80% (first-loss protection) │
│   Junior:   50% (higher risk tranche)   │
└─────────────────────────────────────────┘
```

---

## 8. Combined / Multi-Rail Payments

### Waterfall Allocation (11 Tiers)

When a single rail can't cover the payment, the system allocates across rails in priority order:

```
┌─────────────────────────────────────────┐
│ TIER  │ RAIL             │ FEE   │ WHY  │
├───────┼──────────────────┼───────┼──────┤
│  1    │ Cash (USD)       │ 0%    │ Free │
│  2    │ Bank (ACH)       │ 1.5%  │ Fast │
│  3    │ USDC             │ 0%    │ Peg  │
│  4    │ USDY/OUSG        │ 0%    │ Peg  │
│  5    │ BTC/ETH          │ 1.5%  │ Liq  │
│  6    │ Blue chip stocks │ 1.5%  │ Liq  │
│  7    │ RWA credit       │ 1.5%  │ Med  │
│  8    │ SOL/mid crypto   │ 1.5%  │ Vol  │
│  9    │ Sector stocks    │ 1.5%  │ Vol  │
│ 10    │ RWA junior       │ 1.5%  │ Risk │
│ 11    │ Alt crypto       │ 1.5%  │ Risk │
└─────────────────────────────────────────┘
```

### Example: 3-Rail Payment ($10,000)

```
USER TAPS CARD ($10,000.00)
      │
      v
┌─────────────────────────────────────────┐
│ WATERFALL ALLOCATION                    │
│                                         │
│ Tier 1 — Cash: $2,000 available         │
│   Allocate: $2,000 (fee: $0)            │
│   Remaining: $8,000                     │
│                                         │
│ Tier 3 — USDC: 3,000 USDC available     │
│   LTV 95% → $2,850 spendable           │
│   Allocate: $2,850 (fee: $0)            │
│   Remaining: $5,150                     │
│                                         │
│ Tier 5 — BTC: 0.1 BTC @ $80K = $8,000  │
│   LTV 65% → $5,200 spendable           │
│   Allocate: $5,150 (fee: $77.25)        │
│   Remaining: $0 → FULLY COVERED        │
│                                         │
│ Decision: APPROVE                       │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ PARALLEL SETTLEMENT (asyncio.gather)    │
│                                         │
│ Leg 1 — Cash (instant):                 │
│   Debit $2,000 from USD ledger          │
│   No on-chain transaction               │
│                                         │
│ Leg 2 — USDC (< 5 seconds):            │
│   gethr_escrow::reserve(3,000 USDC)     │
│   Direct USDC transfer to settlement    │
│   No Jupiter swap needed                │
│                                         │
│ Leg 3 — BTC (5-15 seconds):            │
│   gethr_escrow::reserve(0.0992 BTC)     │
│   Jupiter swap: BTC → $5,227.25 USDC    │
│   (includes 1.5% fee + DEX spread)      │
│   Transfer to settlement wallet         │
│                                         │
│ All 3 legs execute in parallel           │
│ Total settlement time: max(legs) ≈ 15s  │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ CREDIT POSITIONS (2 created)            │
│                                         │
│ Position A: USDC-backed                 │
│   principal: $2,850                     │
│   collateral: 3,000 USDC               │
│   ltv: 95%                              │
│   gUSD minted: 2,850                    │
│                                         │
│ Position B: BTC-backed                  │
│   principal: $5,150                     │
│   collateral: 0.0992 BTC               │
│   ltv: 65%                              │
│   gUSD minted: 5,150                    │
│                                         │
│ Cash leg: no position (prefunded)       │
│                                         │
│ Total gUSD minted: 8,000                │
│ Total fee: $77.25 (0.77% blended)       │
└─────────────────────────────────────────┘
```

### Example: 5-Rail Payment ($50,000)

```
USER TAPS CARD ($50,000.00)
      │
      v
┌─────────────────────────────────────────────────┐
│ 5-RAIL WATERFALL                                │
│                                                 │
│ Cash:     $5,000  → fee: $0        (instant)    │
│ USDC:     $9,500  → fee: $0        (< 5s)       │
│ BTC:     $15,000  → fee: $225      (5-15s)      │
│ AAPL:   $10,000  → fee: $150      (T+1)        │
│ Bank:   $10,500  → fee: $157.50   (T+1-3)      │
│                                                 │
│ Total:  $50,000  → fee: $532.50   (1.065%)      │
│                                                 │
│ Settlement phases:                              │
│   T+0:  Cash + USDC + BTC legs complete ($29.5K)│
│   T+1:  Stock escrow settles ($10K)             │
│   T+1-3: Bank ACH settles ($10.5K)              │
│                                                 │
│ BIN sponsor stages partial → full as legs close │
│ Merchant receives $50,000 by T+3                │
│                                                 │
│ Positions created: 4 (no position for cash)     │
│ gUSD minted: 45,000                             │
│ On-chain txs: 6                                 │
└─────────────────────────────────────────────────┘
```

---

## 9. Escrow System

### On-Chain Escrow (gethr_escrow program)

```
┌─────────────────────────────────────────┐
│ ESCROW ACCOUNT STRUCTURE                │
│                                         │
│ CollateralReservation (PDA):            │
│   seeds: [b"reservation", user, auth_id]│
│                                         │
│   user:           Pubkey                │
│   auth_id:        u64 (sha256 of UUID)  │
│   asset_mint:     Pubkey                │
│   quantity:       u64                   │
│   value_usd:      u64 (cents)           │
│   ltv_bps:        u16                   │
│   status:         u8                    │
│     0 = Pending                         │
│     1 = Reserved                        │
│     2 = Settled                         │
│     3 = Released                        │
│     4 = Liquidated                      │
│     5 = Expired                         │
│     6 = Cancelled                       │
│     7 = PartiallyLiquidated             │
│   created_at:     i64                   │
│   bump:           u8                    │
└─────────────────────────────────────────┘

ESCROW LIFECYCLE:

  reserve_collateral          settle_collateral
  ┌──────────┐               ┌──────────┐
  │ User ATA │──── tokens ──>│  Vault   │
  │          │               │  PDA     │
  └──────────┘               └──────────┘
      ▲                           │
      │    release_collateral     │    liquidate_collateral
      │   ┌──────────┐           │   ┌──────────┐
      └───│  Vault   │<── OR ────┘──>│ Treasury │
          │  PDA     │               │  Wallet  │
          └──────────┘               └──────────┘

  Normal flow:  reserve → settle → (repay) → release
  Liquidation:  reserve → settle → (default) → liquidate
  Cancellation: reserve → release (auth voided)
```

### Off-Chain Escrow (cash, bank, stock)

```
Cash:    Ledger hold (debit user, credit auth_hold)
Bank:    Plaid transfer authorization (hold on bank account)
Stock:   In-memory reservation (shares marked as pledged)
RWA:     Token lock record in collateral_reservations table
```

---

## 10. Lending & Credit Positions

### Position Lifecycle

```
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  CREATED ──────> ACTIVE ──────> PARTIALLY ──────> REPAID ──> CLOSED
│     │               │           REPAID              │
│     │               │              │                │
│     │               v              v                v
│     │          DEFAULTED ───> LIQUIDATED       (collateral
│     │                                           released)
│     v
│  REVERSED (auth voided before settlement)
│
└──────────────────────────────────────────────────────────────────┘

On-chain state (gethr_lending):
  CreditPosition PDA: [b"position", user, position_id]

  user:               Pubkey
  position_id:        u64
  auth_id:            u64
  amount:             u64  (original principal in cents)
  outstanding_amount: u64  (remaining to repay)
  collateral_value:   u64  (locked collateral value)
  ltv_bps:            u16
  status:             u8   (Active/Repaid/Defaulted/Reversed/Closed/PartiallyRepaid)
  created_at:         i64
  due_at:             i64  (created_at + DUE_DAYS * 86400)
  total_repayments:   u32
  bump:               u8
```

### Repayment Flow

```
User initiates repayment ($500 against $1,000 position)
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Calculate interest              │
│                                         │
│ Days since creation: 25                 │
│ Grace period: 7 days                    │
│ Billable days: 18                       │
│                                         │
│ Interest = $1,000 × 500/10000 × 18/365 │
│          = $2.47                        │
│                                         │
│ Total owed: $1,000 + $2.47 = $1,002.47 │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: Apply payment                   │
│                                         │
│ Payment: $500                           │
│ Interest portion: $2.47 (paid first)    │
│ Principal portion: $497.53              │
│                                         │
│ New outstanding: $502.47                │
│ Status: PartiallyRepaid                │
│                                         │
│ gethr_lending::repay on-chain           │
│ gethr_stablecoin::burn_gusd(497)        │
│ Ledger journal:                         │
│   DEBIT  user:cash       $500.00       │
│   CREDIT platform:loan   $497.53       │
│   CREDIT platform:revenue $2.47        │
└─────────────────────────────────────────┘
```

---

## 11. gUSD Stablecoin Issuance

### Mint/Burn Lifecycle

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                 │
│   CARD TAP (non-cash)                                           │
│        │                                                        │
│        v                                                        │
│   Create credit position ($500)                                 │
│        │                                                        │
│        v                                                        │
│   ┌──────────────────────────────────────────┐                  │
│   │ gethr_stablecoin::mint_gusd              │                  │
│   │                                          │                  │
│   │ Authority (bridge) calls mint            │                  │
│   │ gUSD mint PDA signs as mint authority    │                  │
│   │ 500 gUSD minted to user's ATA           │                  │
│   │                                          │                  │
│   │ MintRecord PDA created:                  │                  │
│   │   seeds: [b"mint_record", position_pda]  │                  │
│   │   amount_minted: 500                     │                  │
│   │   interest_accrued: 0                    │                  │
│   │   last_accrual_ts: now                   │                  │
│   │   status: Active                         │                  │
│   │                                          │                  │
│   │ Config updated:                          │                  │
│   │   total_minted += 500                    │                  │
│   └──────────────────────────────────────────┘                  │
│        │                                                        │
│        │  ... time passes, interest accrues ...                  │
│        │                                                        │
│        v                                                        │
│   User repays $500 + $2.47 interest                             │
│        │                                                        │
│        v                                                        │
│   ┌──────────────────────────────────────────┐                  │
│   │ gethr_stablecoin::burn_gusd              │                  │
│   │                                          │                  │
│   │ User's gUSD burned from their ATA       │                  │
│   │ amount: 500 gUSD                         │                  │
│   │                                          │                  │
│   │ MintRecord updated:                      │                  │
│   │   amount_minted: 0                       │                  │
│   │   status: Repaid                         │                  │
│   │                                          │                  │
│   │ Config updated:                          │                  │
│   │   total_burned += 500                    │                  │
│   └──────────────────────────────────────────┘                  │
│        │                                                        │
│        v                                                        │
│   Collateral released. Position closed.                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘

gUSD BACKING GUARANTEE:

  total_minted - total_burned = circulating gUSD

  Every circulating gUSD is backed by:
    1. An active credit position (on-chain)
    2. Overcollateralized escrow (min 120% ratio)
    3. If collateral drops < 120%: interest accrual covers gap
    4. If collateral drops < 100%: auto-liquidation triggers

  gUSD ≈ $1.00 because:
    - Always redeemable for $1 of collateral
    - Overcollateralized (can't be underbacked)
    - Interest revenue provides additional backing
    - Liquidation prevents insolvency
```

### Modular Configuration (StablecoinConfig)

```
┌──────────────────────────────────────────┐
│ CONFIGURABLE VALUES                      │
│ (update via update_config instruction)   │
│                                          │
│ accrual_rate_bps:          500           │
│   → 5% annual interest rate              │
│   → Change to 300 for 3%, 1000 for 10%  │
│                                          │
│ min_collateral_ratio_bps:  12000         │
│   → 120% minimum collateralization       │
│   → Change to 15000 for 150%            │
│                                          │
│ max_mint_per_position:     1_000_000     │
│   → Max $1M gUSD per position            │
│   → Change for higher/lower limits       │
│                                          │
│ paused:                    false         │
│   → Emergency kill switch                │
│   → Set true to halt all minting         │
│                                          │
│ authority:                 Pubkey        │
│   → Can be transferred to multisig       │
│                                          │
│ treasury:                  Pubkey        │
│   → Where fees accumulate                │
└──────────────────────────────────────────┘
```

---

## 12. Interest Accrual

### Calculation

```
On-chain (gethr_stablecoin::accrue_interest):
  interest = principal × rate_bps × elapsed_seconds
             ────────────────────────────────────────
                     10,000 × 31,536,000

  Uses u128 intermediate math to prevent overflow.
  Permissionless — anyone can crank this instruction.

Off-chain (lending_bridge.calculate_accrued_interest):
  billable_days = max(0, days_elapsed - GRACE_PERIOD_DAYS)
  interest = principal × INTEREST_RATE_BPS / 10000 × billable_days / 365

Configuration (bridge/config.py):
  INTEREST_RATE_BPS = 500            # 5% annual — CHANGE THIS
  INTEREST_GRACE_PERIOD_DAYS = 7     # No interest first 7 days
  INTEREST_COMPOUND_FREQUENCY = "daily"  # daily / weekly / monthly
```

### Interest Timeline Example

```
Day 0:   Card tap $1,000. Position created. Grace period starts.
Day 1-7: Grace period. Interest = $0.
Day 8:   Interest begins. Daily: $1,000 × 5% / 365 = $0.137/day
Day 15:  7 billable days. Accrued: $0.96
Day 30:  23 billable days. Accrued: $3.15
Day 60:  53 billable days. Accrued: $7.26
Day 90:  83 billable days. Accrued: $11.37

On repayment: interest paid first, remainder reduces principal.
```

---

## 13. Liquidation

### Chainlink CRE Margin Enforcement

```
┌─────────────────────────────────────────────────┐
│ CHAINLINK CRE PRICE MONITOR (every 60 seconds)  │
│                                                 │
│ For each active position with crypto collateral: │
│                                                 │
│ 1. Fetch current price from Chainlink feed      │
│ 2. Calculate current LTV:                       │
│    current_ltv = debt / collateral_value         │
│                                                 │
│ 3. Classify event:                              │
│                                                 │
│    LTV < 80%:  HEALTHY                          │
│      → No action                                │
│                                                 │
│    LTV 80-84%: MARGIN CALL                      │
│      → POST /webhooks/blockchain/liquidate       │
│      → event_type: "margin_call"                 │
│      → User receives push notification           │
│      → "Add collateral or repay to avoid         │
│         liquidation"                             │
│                                                 │
│    LTV 85-89%: MARGIN WARNING                   │
│      → POST /webhooks/blockchain/liquidate       │
│      → event_type: "margin_warning"              │
│      → Urgent notification                       │
│      → "Liquidation imminent"                    │
│                                                 │
│    LTV >= 90%: LIQUIDATION                      │
│      → POST /webhooks/blockchain/liquidate       │
│      → event_type: "liquidation"                 │
│      → Calculate min collateral to release       │
│        to restore health to 80%:                 │
│        liquidation_usd = debt - (collateral×0.8) │
│      → Execute forced liquidation on-chain       │
│                                                 │
│ Webhook payload:                                │
│ {                                               │
│   "ok": true,                                   │
│   "data": {                                     │
│     "event_type": "liquidation",                │
│     "user_pubkey": "...",                        │
│     "position_id": 12345,                        │
│     "current_ltv_bps": 9200,                    │
│     "liquidation_amount_usd": 500,               │
│     "current_price": 65000.00,                   │
│     "target_ltv_bps": 8000                       │
│   }                                             │
│ }                                               │
│ Signed: HMAC-SHA256 in X-Webhook-Signature      │
└─────────────────────────────────────────────────┘
```

### Liquidation Execution

```
Chainlink detects LTV = 92% on BTC position
      │
      v
┌─────────────────────────────────────────┐
│ STEP 1: Calculate liquidation amount     │
│                                         │
│ Debt: $5,000                            │
│ BTC collateral: 0.08 BTC @ $65,000     │
│ Collateral value: $5,200                │
│ Current LTV: 96.2%                      │
│                                         │
│ Target LTV: 80%                         │
│ Target collateral = $5,000 / 0.80       │
│                   = $6,250              │
│ Need to add: $6,250 - $5,200 = $1,050  │
│ OR liquidate: $5,000 - ($5,200 × 0.80) │
│             = $840 of debt              │
└─────────────────┬───────────────────────┘
                  │
                  v
┌─────────────────────────────────────────┐
│ STEP 2: On-chain liquidation             │
│                                         │
│ gethr_escrow::liquidate_collateral      │
│   Release 0.0129 BTC ($840 worth)       │
│   from vault → treasury wallet          │
│                                         │
│ gethr_lending: update position          │
│   outstanding -= $840                   │
│   collateral_value -= $840              │
│   status = PartiallyLiquidated          │
│                                         │
│ gethr_stablecoin::burn_gusd(840)        │
│                                         │
│ New LTV: $4,160 / $4,360 = 95.4%       │
│ Wait... still above 90%?                │
│ → Liquidate more on next cycle          │
└─────────────────────────────────────────┘
```

---

## 14. Fee Structure

```
┌──────────────────────────────────────────────────────────────────┐
│ ASSET TYPE          │ TRANSACTION FEE │ INTEREST  │ NOTES        │
├─────────────────────┼─────────────────┼───────────┼──────────────┤
│ Cash (USD)          │ 0%              │ N/A       │ No position  │
│ USDC                │ 0%              │ 5% APR    │ No swap      │
│ USDY/OUSG           │ 0%              │ 5% APR    │ Yield-bearing│
│ USDT                │ 0.5%            │ 5% APR    │ Small swap   │
│ BTC/ETH/SOL         │ 1.5%            │ 5% APR    │ DEX swap     │
│ Stocks              │ 1.5%            │ 5% APR    │ Equity escrow│
│ Bank (ACH)          │ 1.5%            │ 5% APR    │ Transfer fee │
│ RWA (non-stable)    │ 1.5%            │ 5% APR    │ Redemption   │
│ Alt crypto          │ 1.5%            │ 5% APR    │ Higher risk  │
├─────────────────────┼─────────────────┼───────────┼──────────────┤
│ DEX spread capture  │ ~0.05%          │ —         │ Pure margin  │
│ Interchange share   │ ~0.3%           │ —         │ From merchant│
│ Solana tx cost      │ ~$0.001-0.006   │ —         │ Per tx       │
└──────────────────────────────────────────────────────────────────┘

All fees configurable via:
  config.py: MERCHANT_FEE_BPS = 150 (change to adjust)
  config.py: INTEREST_RATE_BPS = 500 (change to adjust)

Premium tier overrides:
  Plus ($9.99/mo):  1.0% transaction fee
  Pro ($29.99/mo):  0.75% transaction fee
```

---

## 15. Settlement Finality

```
┌──────────────────────────────────────────────────┐
│ RAIL        │ BLOCKCHAIN │ FINALITY    │ RISK    │
├─────────────┼────────────┼─────────────┼─────────┤
│ Cash        │ None       │ Instant     │ None    │
│ USDC        │ Solana     │ ~5 seconds  │ Minimal │
│ USDT→USDC   │ Solana     │ ~5 seconds  │ Low     │
│ BTC→USDC    │ Solana     │ 5-15 sec    │ Low     │
│ ETH→USDC    │ Solana     │ 5-15 sec    │ Low     │
│ SOL→USDC    │ Solana     │ 5-15 sec    │ Low     │
│ Stock       │ None       │ T+1         │ Medium  │
│ Bank ACH    │ None       │ T+1 to T+3  │ Medium  │
│ Bank Wire   │ None       │ T+0 to T+1  │ Low     │
│ RWA USDY    │ EVM        │ T+1         │ Low     │
│ RWA OUSG    │ EVM        │ T+1 to T+3  │ Low     │
│ RWA Tranche │ EVM        │ T+1 to T+7  │ Medium  │
├─────────────┼────────────┼─────────────┼─────────┤
│ Cross-chain │ Solana→EVM │ 5-20 min    │ Low     │
│ (Wormhole)  │ via CCTP   │             │         │
└──────────────────────────────────────────────────┘
```

---

## 16. Webhook & Card Network Integration

```
┌───────────┐     ┌──────────┐     ┌──────────────┐     ┌──────────┐
│   User    │────>│  Stripe  │────>│  FastAPI      │────>│Blockchain│
│ taps card │     │ Issuing  │     │  Backend      │     │  Bridge  │
└───────────┘     └──────────┘     └──────────────┘     └──────────┘
                       │                  │                    │
              issuing_authorization       │                    │
              .request webhook            │                    │
                       │                  │                    │
                       └────────────────>│                    │
                                   HMAC verify                │
                                   replay check               │
                                   dedup check                │
                                         │                    │
                                   POST /blockchain/          │
                                        reserve ─────────────>│
                                         │              reserve on
                                         │              Solana
                                         │<────────────────────
                                   approve/decline             │
                       <─────────────────│                    │
                  respond to Stripe       │                    │
                       │                  │                    │
              issuing_transaction         │                    │
              .created webhook            │                    │
                       │                  │                    │
                       └────────────────>│                    │
                                   POST /blockchain/          │
                                        settle ──────────────>│
                                         │              Jupiter swap
                                         │              settle payment
                                         │              create position
                                         │              mint gUSD
                                         │<────────────────────
                                   update ledger              │
                                   store transaction          │
                                         │                    │

Stripe Issuing Event Mapping:
  issuing_authorization.request    → handle_authorization()
  issuing_authorization.created    → log (already approved)
  issuing_transaction.created      → handle_clearing()
  issuing_dispute.created          → handle_reversal()
  issuing_authorization.updated    → handle_reversal() (if voided)
```

---

## 17. Cross-Chain Settlement

For merchants on EVM chains (Ethereum, Polygon, Base, Arbitrum):

```
SOLANA SETTLEMENT ──> WORMHOLE CCTP ──> EVM MERCHANT

Step 1: Settle payment on Solana (get USDC)
Step 2: Burn USDC on Solana via Circle TokenMessenger
Step 3: Wormhole relays burn attestation
Step 4: Circle attests the burn
Step 5: Mint USDC on destination EVM chain
Step 6: Transfer to merchant's EVM address

Timeline: 5-20 minutes total
Cost: ~$0.01 (Solana) + ~$2-5 (EVM gas)

Fallback: Chainlink CCIP (when Solana support ships)
```

---

## Appendix: Quick Reference

### LTV Ratios by Asset

| Asset | LTV | Over-collateral needed for $100 |
|-------|-----|-------------------------------|
| Cash | 100% | $0 (prefunded) |
| USDC | 95% | $5.26 |
| USDY | 90% | $11.11 |
| OUSG | 85% | $17.65 |
| BTC | 65% | $53.85 |
| ETH | 65% | $53.85 |
| SOL | 65% | $53.85 |
| Blue chip stock | 75-80% | $25-33 |
| Sector stock | 70% | $42.86 |
| RWA senior | 80% | $25.00 |
| RWA junior | 50% | $100.00 |
| Alt crypto | 40% | $150.00 |

### Transaction Costs to User (per $100 spent)

| Route | Fee | Interest (30d) | Solana | Total |
|-------|-----|----------------|--------|-------|
| Cash only | $0 | $0 | $0 | **$0** |
| USDC only | $0 | $0.32 | $0.003 | **$0.32** |
| BTC swap | $1.50 | $0.32 | $0.006 | **$1.83** |
| Stock escrow | $1.50 | $0.32 | $0.001 | **$1.82** |
| Bank ACH | $1.50 | $0.32 | $0 | **$1.82** |
| 3-rail hybrid | ~$0.77 | $0.32 | $0.004 | **$1.09** |
