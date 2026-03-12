# gethr Integrated Architecture

How the blockchain backend integrates with Ashmit's traditional FastAPI backend.

---

## System Overview

```
+---------------------------+          +---------------------------+
|    Mobile App (Expo)      |          |    Admin Panel (Next.js)  |
|    Port 8081              |          |    Port 3001              |
+----------+----------------+          +----------+----------------+
           |  REST + JWT                          |  REST + JWT
           v                                      v
+-------------------------------------------------------------+
|                Ashmit's FastAPI Backend                      |
|                Port 8001 (Cloud Run)                        |
|                                                             |
|  Routers:  auth, users, cards, transactions, payments,      |
|            webhooks, wallets, credit, compliance, admin      |
|                                                             |
|  Services: spending_power, ledger, payment_authorization,   |
|            settlement, collateral, credit_position          |
|                                                             |
|  Integrations: Stripe Issuing, Plaid, Circle, CoinGecko    |
+----------+--------------------------------------------------+
           |
           |  REST calls to blockchain bridge
           |  (sidecar or internal service)
           v
+-------------------------------------------------------------+
|                Blockchain Bridge Layer (Python)              |
|                                                             |
|  integration.py   — FastAPI endpoint adapters               |
|  webhook_handler.py — Stripe webhook processing             |
|  settlement_engine.py — 7-path settlement router            |
|  unified_collateral.py — Waterfall allocation               |
|  lending_bridge.py — Credit position management             |
|  persistence.py   — Supabase + in-memory fallback           |
+----------+--------------------------------------------------+
           |
           |  RPC / WebSocket
           v
+-------------------------------------------------------------+
|                Solana Programs (Anchor 0.30.1)              |
|                                                             |
|  gethr_escrow | gethr_lending | gethr_settlement            |
|  gethr_kyc_gate | gethr_stablecoin                          |
+-------------------------------------------------------------+
           |                              |
           v                              v
+-------------------+          +-------------------+
| Jupiter DEX (v6)  |          | Chainlink CRE     |
| Wormhole CCTP     |          | (price, margin,   |
|                   |          |  settlement, kyc)  |
+-------------------+          +-------------------+
```

Both backends share a Supabase Postgres database for cross-system data access.

---

## Data Flow: Card Tap to Settlement

```
1. User taps card at merchant
       |
2. Stripe sends issuing_authorization.request webhook
       |
3. Ashmit's FastAPI receives webhook at /api/v1/webhooks/stripe
       |
4. FastAPI calls blockchain bridge: POST /blockchain/authorize
       |
       ├── unified_collateral.check_spending_power(user_id)
       │   └── Queries all 5 rails for available balances
       │
       ├── If sufficient:
       │   ├── unified_collateral.reserve(user_id, amount)
       │   │   └── Waterfall allocation across rails
       │   ├── gethr_escrow::reserve_collateral (on-chain)
       │   ├── gethr_lending::create_position (if credit needed)
       │   └── Return {approved: true, position_id, collateral_ids}
       │
       └── If insufficient:
           └── Return {approved: false, reason, available_amount}
       |
5. FastAPI responds to Stripe with approve/decline
       |
6. [Later] Stripe sends issuing_transaction.created (clearing)
       |
7. FastAPI calls blockchain bridge: POST /blockchain/settle
       |
       ├── settlement_engine.select_path(amount, token, merchant)
       ├── Execute settlement via selected path
       ├── Deduct 1.5% merchant fee
       ├── gethr_settlement::settle_payment (on-chain)
       ├── persistence.record_settlement(...)
       └── Return {settled: true, tx_signature, path_used, fee}
       |
8. FastAPI updates ledger entries in Supabase
```

---

## API Contract Between Backends

### Endpoints the FastAPI Backend Calls

| Endpoint | Method | Description | Request Body | Response |
|----------|--------|-------------|--------------|----------|
| `/blockchain/authorize` | POST | Check spending power + reserve collateral | `{user_id, amount, currency, merchant}` | `{approved, spending_power, position_id?, collateral_ids?}` |
| `/blockchain/settle` | POST | Execute merchant settlement | `{user_id, authorization_id, amount, merchant, preferred_path?}` | `{settled, tx_signature, path_used, fee_amount}` |
| `/blockchain/repay` | POST | Process loan repayment | `{user_id, position_id, amount, source_rail}` | `{repaid, remaining_balance, tx_signature}` |
| `/blockchain/position/{id}` | GET | Get credit position details | — | `{position_id, outstanding, interest, collateral, status}` |
| `/blockchain/positions` | GET | List user's positions | `?user_id=&status=` | `{positions: [...]}` |
| `/blockchain/collateral/{user_id}` | GET | Get collateral summary | — | `{total_value, by_rail: {...}, reservations: [...]}` |
| `/blockchain/spending-power/{user_id}` | GET | Calculate real-time spending power | — | `{total, cash, crypto, brokerage, rwa, debt, holds}` |
| `/blockchain/mint-gusd` | POST | Mint gUSD against collateral | `{user_id, amount, collateral_type}` | `{minted, tx_signature, collateral_ratio}` |
| `/blockchain/burn-gusd` | POST | Burn gUSD and release collateral | `{user_id, amount}` | `{burned, collateral_released, tx_signature}` |
| `/blockchain/webhook` | POST | Forward Stripe webhook events | `{event_type, payload}` | `{processed: true}` |
| `/blockchain/health` | GET | Bridge health check | — | `{solana_rpc: ok, programs: ok, jupiter: ok}` |

### Authentication

The blockchain bridge trusts requests from the FastAPI backend via:
- Shared `BRIDGE_API_KEY` header (internal service auth)
- Requests only accepted from Cloud Run internal network or localhost
- No user JWT required — the FastAPI backend has already authenticated the user

---

## Shared Data Model (Supabase)

### Tables Written by Blockchain Bridge, Read by FastAPI

| Table | Writer | Reader | Description |
|-------|--------|--------|-------------|
| `blockchain_transactions` | Bridge | FastAPI | Solana tx signatures, status, block slot |
| `settlement_records` | Bridge | FastAPI | Settlement path, amounts, fees, merchant |
| `collateral_events` | Bridge | FastAPI | Reserve/release/liquidation events |

### Tables Written by FastAPI, Read by Blockchain Bridge

| Table | Writer | Reader | Description |
|-------|--------|--------|-------------|
| `payment_authorizations` | FastAPI | Bridge | Card authorization requests |
| `credit_positions` | FastAPI + Bridge | Both | Credit position lifecycle |
| `asset_positions` | FastAPI | Bridge | User asset holdings for LTV |
| `asset_price_snapshots` | FastAPI | Bridge | Latest asset prices |
| `linked_wallets` | FastAPI | Bridge | User's linked crypto wallets |
| `profiles` | FastAPI | Bridge | User KYC status |
| `kyc_records` | FastAPI | Bridge | KYC attestation data |

### Tables Written by Both (with idempotency)

| Table | Description | Idempotency Key |
|-------|-------------|-----------------|
| `credit_positions` | FastAPI creates, bridge updates status | `position_id` |
| `repayments` | FastAPI initiates, bridge confirms | `idempotency_key` header |
| `collateral_reservations` | FastAPI requests, bridge executes | `reservation_id` |
| `ledger_journals` | Both post entries | `idempotency_key` column |

---

## Webhook Flow

```
Stripe Issuing
     |
     | issuing_authorization.request
     | issuing_transaction.created
     | issuing_transaction.updated
     v
Ashmit's FastAPI (/api/v1/webhooks/stripe)
     |
     | 1. Verify Stripe signature
     | 2. Deduplicate via webhook_events table
     | 3. Route by event type
     |
     ├── Authorization request:
     │   └── POST /blockchain/authorize
     │       └── Reserve collateral, create position
     │
     ├── Transaction clearing:
     │   └── POST /blockchain/settle
     │       └── Execute settlement, record in Supabase
     │
     └── Transaction update:
         └── POST /blockchain/settle (idempotent update)
             └── Update settlement status
```

---

## Collateral Lifecycle (Cross-Backend)

```
                FastAPI                          Blockchain Bridge
                  |                                    |
1. User links     |                                    |
   assets    ───> | Write asset_positions              |
                  |                                    |
2. Card tap  ───> | POST /blockchain/authorize    ───> |
                  |                                    | check_spending_power()
                  |                                    | waterfall_allocate()
                  |                                    | reserve_collateral (on-chain)
                  | <── {approved, collateral_ids} ─── |
                  |                                    |
3. Clearing  ───> | POST /blockchain/settle       ───> |
                  |                                    | select_settlement_path()
                  |                                    | execute_settlement()
                  |                                    | settle_collateral (on-chain)
                  | <── {settled, tx_sig}          ─── |
                  |                                    |
4. Repayment ───> | POST /blockchain/repay        ───> |
                  |                                    | process_repayment()
                  |                                    | release_collateral (on-chain)
                  | <── {repaid, remaining}        ─── |
                  |                                    |
5. Default   ───> | [Chainlink margin_enforcer]   ───> |
                  |                                    | auto_liquidate()
                  |                                    | liquidate_collateral (on-chain)
                  | Write collateral_events        <── |
```

---

## Credit Position Lifecycle (Cross-Backend)

| State | Triggered By | FastAPI Action | Bridge Action |
|-------|-------------|----------------|---------------|
| **Created** | Card tap exceeds cash | Create `credit_positions` row | `gethr_lending::create_position` on-chain |
| **Active** | Authorization approved | Update `payment_authorizations` | Monitor via Chainlink `price_monitor` |
| **Margin Call** | LTV > 75% | Send push notification | Chainlink `margin_enforcer` sends alert |
| **Partial Repay** | User repays | Update `repayments` table | `gethr_lending::repay` on-chain |
| **Fully Repaid** | Balance reaches 0 | Update status to `repaid` | `gethr_lending::close_position` on-chain |
| **Defaulted** | LTV > 85% after grace | Update status to `defaulted` | `gethr_escrow::liquidate_collateral` on-chain |
| **Written Off** | Admin decision | Post write-off journal entry | Release remaining collateral |

---

## gUSD Mint/Burn Flow (Triggered by Payment Engine)

### Mint (user wants to hold gUSD)

```
FastAPI: POST /blockchain/mint-gusd
  {user_id, amount: 1000, collateral_type: "USDC"}
     |
Bridge:
  1. Verify user KYC (kyc_bridge.check_attestation)
  2. Check collateral: user must have >= 1500 USDC (150% ratio)
  3. Reserve collateral: gethr_escrow::reserve_collateral
  4. Mint gUSD: gethr_stablecoin::mint_gusd
  5. Transfer gUSD to user's ATA
  6. Record in persistence layer
     |
Response: {minted: 1000, tx_signature, collateral_ratio: 1.5}
```

### Burn (user redeems gUSD)

```
FastAPI: POST /blockchain/burn-gusd
  {user_id, amount: 500}
     |
Bridge:
  1. Verify user holds >= 500 gUSD
  2. Burn gUSD: gethr_stablecoin::burn_gusd
  3. Calculate proportional collateral to release
  4. Release collateral: gethr_escrow::release_collateral
  5. Transfer collateral back to user
  6. Record in persistence layer
     |
Response: {burned: 500, collateral_released: 750, tx_signature}
```

---

## Environment Configuration

### FastAPI Backend Needs

| Variable | Description |
|----------|-------------|
| `BLOCKCHAIN_BRIDGE_URL` | URL of the blockchain bridge service (e.g., `http://localhost:8002`) |
| `BRIDGE_API_KEY` | Shared secret for bridge authentication |
| `SUPABASE_URL` | Supabase project URL (shared) |
| `SUPABASE_SERVICE_KEY` | Supabase service role key (shared) |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signing secret |

### Blockchain Bridge Needs

| Variable | Description |
|----------|-------------|
| `SOLANA_RPC_URL` | Solana RPC endpoint |
| `SOLANA_WS_URL` | Solana WebSocket endpoint |
| `ANCHOR_WALLET` | Path to Solana keypair |
| `SUPABASE_URL` | Supabase project URL (shared) |
| `SUPABASE_SERVICE_KEY` | Supabase service role key (shared) |
| `JUPITER_API_URL` | Jupiter v6 API |
| `BRIDGE_API_KEY` | Shared secret (must match FastAPI's) |
| `CHAINLINK_NODE_URL` | Chainlink CRE node |

---

## Deployment Topology

```
Google Cloud Run
├── gethr-api (Ashmit's FastAPI)
│   ├── Container: python:3.12-slim
│   ├── Port: 8001
│   ├── Memory: 1Gi
│   ├── CPU: 2
│   ├── Min instances: 1
│   └── Max instances: 10
│
├── gethr-blockchain-bridge (sidecar)
│   ├── Container: python:3.11-slim
│   ├── Port: 8002
│   ├── Memory: 512Mi
│   ├── CPU: 1
│   ├── Min instances: 1
│   └── Max instances: 5
│   └── Internal traffic only (no public ingress)
│
└── Shared:
    ├── Supabase Postgres (managed)
    ├── Upstash Redis (managed)
    └── Solana RPC (Helius/QuickNode)

Chainlink CRE Workflows
├── Deployed to Chainlink node operator
├── Connected to Solana RPC
└── Webhooks back to bridge service
```

### Network Configuration

- FastAPI and bridge communicate over Cloud Run's internal network
- Bridge has no public endpoint — only reachable from FastAPI service
- Solana RPC calls go through Helius or QuickNode (rate-limited, authenticated)
- Chainlink CRE nodes connect to bridge via authenticated webhook endpoints
