# gethr Blockchain Backend

Solana-based crypto payments, lending, and settlement infrastructure for the gethr fintech platform.

## Architecture

```
                     Card Tap / API Request
                            |
                            v
              +----------------------------+
              |  Ashmit's FastAPI Backend   |
              |  (Cloud Run, Port 8001)    |
              +-------------+--------------+
                            |
                  REST calls to /api/v1/blockchain/*
                            |
                            v
              +----------------------------+
              |  Blockchain Bridge Layer   |
              |  (Python 3.11+)            |
              |                            |
              |  +-- settlement_engine     |
              |  +-- unified_collateral    |
              |  +-- lending_bridge        |
              |  +-- kyc_bridge            |
              |  +-- privacy              |
              |  +-- webhook_handler      |
              |  +-- persistence          |
              |  +-- wallet_manager       |
              +------+-------+------+------+
                     |       |      |
          +----------+   +---+   +--+----------+
          |              |       |              |
          v              v       v              v
  +---------------+ +--------+ +----------+ +----------+
  | Solana        | | Jupiter| | Wormhole | | Chainlink|
  | Programs      | | DEX    | | CCTP     | | CRE      |
  | (Anchor 0.30) | |        | |          | |          |
  +---------------+ +--------+ +----------+ +----------+
  | escrow        |
  | lending       |
  | settlement    |
  | kyc_gate      |
  | stablecoin    |
  +---------------+
          |
          v
    Solana Devnet / Mainnet-Beta
```

## Tech Stack

| Component | Technology |
|-----------|-----------|
| On-chain programs | Solana / Anchor 0.30.1, Rust 2021 edition |
| Bridge layer | Python 3.11+ (asyncio, httpx, websockets) |
| Oracle / Automation | Go (Chainlink CRE workflows) |
| DEX aggregation | Jupiter v6 API |
| Cross-chain | Wormhole CCTP (USDC bridging) |
| Stablecoin | gUSD (interest-backed, SPL token) |
| Database | Supabase Postgres (shared with FastAPI backend) |

## Quick Start

### Prerequisites

- Rust 1.75+ with `solana` and `anchor` CLI tools
- Python 3.11+ with `pip`
- Solana CLI (`solana-install init 1.18.x`)
- Go 1.21+ (for Chainlink workflows)

### Setup

```bash
# 1. Clone and enter the blockchain directory
cd blockchain/

# 2. Configure Solana for devnet
solana config set --url https://api.devnet.solana.com
solana-keygen new --no-bip39-passphrase  # if no wallet exists
solana airdrop 5  # fund your devnet wallet

# 3. Build Anchor programs
anchor build

# 4. Install Python dependencies
pip install -r requirements.txt

# 5. Set environment variables (see Configuration below)
cp .env.example .env  # edit with your keys

# 6. Initialize on-chain programs (idempotent)
python scripts/init_programs.py

# 7. Run tests
pytest tests/ -v --tb=short
```

## Module Overview

### On-Chain Programs (Solana/Anchor)

| Program | Description |
|---------|-------------|
| `gethr_escrow` | Collateral escrow — reserve, release, settle, and liquidate SPL token collateral |
| `gethr_lending` | LTV credit positions — create positions, process repayments, close/default |
| `gethr_settlement` | Merchant settlement — execute and reverse payment settlements |
| `gethr_kyc_gate` | KYC attestations — on-chain identity verification gate |
| `gethr_stablecoin` | gUSD stablecoin — mint/burn interest-backed stablecoins, accrue interest, configure parameters |

### Bridge Layer (Python)

| Module | Description |
|--------|-------------|
| `settlement_engine.py` | 7-path settlement router (x402, Jupiter, Wormhole CCTP, direct SPL, etc.) |
| `unified_collateral.py` | 11-tier waterfall allocation across 5 rails |
| `lending_bridge.py` | Lending program bridge (positions, repay, close, liquidate) |
| `kyc_bridge.py` | KYC attestation bridge (on-chain + off-chain) |
| `privacy.py` | Privacy layer (Jito bundles, log sanitization, order splitting) |
| `webhook_handler.py` | Stripe webhook processing for card authorization/clearing events |
| `persistence.py` | Transaction persistence to Supabase with in-memory fallback |
| `wallet_manager.py` | Multi-chain wallet management |
| `integration.py` | FastAPI endpoint adapters for Ashmit's traditional backend |
| `solana_client.py` | Solana RPC client with compute budget, batching, retry, WebSocket |
| `config.py` | Environment-based configuration for all chains |

### Rails

| Rail | Description |
|------|-------------|
| `cash_rail.py` | USD cash ledger |
| `bank_rail.py` | Plaid + Column ACH/wire transfers |
| `crypto_rail.py` | SPL token escrow via Jupiter DEX |
| `brokerage_rail.py` | Alpaca equity escrow |
| `rwa_rail.py` | RWA tokens (Ondo USDY/OUSG, Centrifuge) |

### Chainlink CRE Workflows (Go)

| Workflow | Description |
|----------|-------------|
| `price_monitor.go` | Real-time price feeds, margin alerts |
| `margin_enforcer.go` | Auto-liquidation on margin breach |
| `settlement_finalizer.go` | Cross-chain settlement finalization |
| `kyc_privacy.go` | Privacy-preserving KYC verification |

## Settlement Paths

The settlement engine supports 7 paths for routing card-tap payments to merchants:

1. **Direct SPL** — Same-token transfer on Solana (fastest, lowest cost)
2. **Jupiter Swap** — On-chain DEX swap via Jupiter aggregator
3. **Wormhole CCTP** — Cross-chain USDC transfer via Circle CCTP
4. **x402 Micropayment** — HTTP-native payment for small amounts
5. **Stablecoin Direct** — USDC/USDT direct settlement
6. **Bank ACH/Wire** — Off-ramp to merchant bank account
7. **Hybrid** — Split across multiple paths for optimal execution

Each path includes the 1.5% merchant fee, computed and deducted at settlement time.

## Integration with Traditional Backend

Ashmit's FastAPI backend calls the blockchain bridge via REST endpoints exposed by `bridge/integration.py`:

```
POST /api/v1/blockchain/authorize    — Check spending power, reserve collateral
POST /api/v1/blockchain/settle       — Execute settlement after card clearing
POST /api/v1/blockchain/repay        — Process loan repayment
GET  /api/v1/blockchain/position     — Get credit position details
GET  /api/v1/blockchain/collateral   — Get collateral status
POST /api/v1/blockchain/webhook      — Receive Stripe webhook events
```

See [docs/INTEGRATED_ARCHITECTURE.md](docs/INTEGRATED_ARCHITECTURE.md) for the full integration guide.

## Configuration

| Environment Variable | Description | Required |
|---------------------|-------------|----------|
| `SOLANA_RPC_URL` | Solana RPC endpoint | Yes |
| `SOLANA_WS_URL` | Solana WebSocket endpoint | Yes |
| `ANCHOR_WALLET` | Path to Solana keypair JSON | Yes |
| `SUPABASE_URL` | Supabase project URL | Yes |
| `SUPABASE_SERVICE_KEY` | Supabase service role key | Yes |
| `JUPITER_API_URL` | Jupiter v6 API endpoint | Yes |
| `JITO_BLOCK_ENGINE_URL` | Jito block engine for private txs | No |
| `CHAINLINK_NODE_URL` | Chainlink CRE node endpoint | No |
| `WORMHOLE_RPC_URL` | Wormhole guardian RPC | No |
| `STRIPE_WEBHOOK_SECRET` | Stripe webhook signing secret | For webhooks |
| `GEMINI_API_KEY` | Gemini API key (risk scoring) | No |

## Testing

```bash
# Run all tests
pytest tests/ -v --tb=short

# Run specific test suites
pytest tests/test_e2e_transactions.py -v          # 20 end-to-end scenarios
pytest tests/test_settlement_paths.py -v           # Settlement path unit tests
pytest tests/test_solana_programs.py -v             # On-chain program tests
pytest tests/test_security_attacks.py -v            # 30 security attack vectors
pytest tests/test_stress_integration.py -v          # Stress + throughput tests
pytest tests/test_chainlink_workflows.py -v         # Chainlink CRE tests
pytest tests/test_escrow_lending_pipeline.py -v     # Escrow-to-lending pipeline
pytest tests/test_cross_protocol_speed.py -v        # Cross-protocol latency
```

## File Tags Reference

See [FILETAGS.md](FILETAGS.md) for a complete tagged index of every file in the blockchain backend, with network, layer, and language metadata.

## Repository

- **Blockchain backend**: This directory (`blockchain/`)
- **Traditional backend**: Ashmit's repo ([github.com/Asxhz/gethr](https://github.com/Asxhz/gethr), branch: `blockchain`)
- **Team**: Yash (blockchain), Ashmit (FastAPI + mobile + admin)
