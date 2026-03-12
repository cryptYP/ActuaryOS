# gethr Blockchain File Tags

Each file is tagged with:
- **Network**: The blockchain network it targets
- **Layer**: Architecture layer (on-chain, bridge, oracle, test, config, docs, scripts)
- **Language**: Programming language

---

## On-Chain Programs (Solana/Anchor)

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `programs/gethr_escrow/src/lib.rs` | `solana-mainnet` | `on-chain` | `rust` | Escrow program entry point |
| `programs/gethr_escrow/src/state.rs` | `solana-mainnet` | `on-chain` | `rust` | Escrow account state definitions |
| `programs/gethr_escrow/src/errors.rs` | `solana-mainnet` | `on-chain` | `rust` | Escrow error codes |
| `programs/gethr_escrow/src/instructions/mod.rs` | `solana-mainnet` | `on-chain` | `rust` | Escrow instruction router |
| `programs/gethr_escrow/src/instructions/initialize.rs` | `solana-mainnet` | `on-chain` | `rust` | Escrow program initialization |
| `programs/gethr_escrow/src/instructions/reserve_collateral.rs` | `solana-mainnet` | `on-chain` | `rust` | Collateral reservation (lock tokens) |
| `programs/gethr_escrow/src/instructions/release_collateral.rs` | `solana-mainnet` | `on-chain` | `rust` | Collateral release (unlock tokens) |
| `programs/gethr_escrow/src/instructions/settle_collateral.rs` | `solana-mainnet` | `on-chain` | `rust` | Collateral settlement (bind to position) |
| `programs/gethr_escrow/src/instructions/liquidate_collateral.rs` | `solana-mainnet` | `on-chain` | `rust` | Forced collateral liquidation |
| `programs/gethr_escrow/Cargo.toml` | `solana-mainnet` | `on-chain` | `toml` | Escrow program dependencies |
| `programs/gethr_lending/src/lib.rs` | `solana-mainnet` | `on-chain` | `rust` | Lending program entry point |
| `programs/gethr_lending/src/state.rs` | `solana-mainnet` | `on-chain` | `rust` | Lending account state (positions, repayments) |
| `programs/gethr_lending/src/errors.rs` | `solana-mainnet` | `on-chain` | `rust` | Lending error codes |
| `programs/gethr_lending/src/instructions/mod.rs` | `solana-mainnet` | `on-chain` | `rust` | Lending instruction router |
| `programs/gethr_lending/src/instructions/initialize.rs` | `solana-mainnet` | `on-chain` | `rust` | Lending program initialization |
| `programs/gethr_lending/src/instructions/create_position.rs` | `solana-mainnet` | `on-chain` | `rust` | Create LTV credit position |
| `programs/gethr_lending/src/instructions/repay.rs` | `solana-mainnet` | `on-chain` | `rust` | Repayment against position |
| `programs/gethr_lending/src/instructions/close_position.rs` | `solana-mainnet` | `on-chain` | `rust` | Close fully-repaid position |
| `programs/gethr_lending/src/instructions/default_position.rs` | `solana-mainnet` | `on-chain` | `rust` | Mark position as defaulted |
| `programs/gethr_lending/Cargo.toml` | `solana-mainnet` | `on-chain` | `toml` | Lending program dependencies |
| `programs/gethr_settlement/src/lib.rs` | `solana-mainnet` | `on-chain` | `rust` | Settlement program entry point |
| `programs/gethr_settlement/src/state.rs` | `solana-mainnet` | `on-chain` | `rust` | Settlement account state |
| `programs/gethr_settlement/src/errors.rs` | `solana-mainnet` | `on-chain` | `rust` | Settlement error codes |
| `programs/gethr_settlement/src/instructions/mod.rs` | `solana-mainnet` | `on-chain` | `rust` | Settlement instruction router |
| `programs/gethr_settlement/src/instructions/initialize.rs` | `solana-mainnet` | `on-chain` | `rust` | Settlement program initialization |
| `programs/gethr_settlement/src/instructions/settle_payment.rs` | `solana-mainnet` | `on-chain` | `rust` | Execute merchant settlement |
| `programs/gethr_settlement/src/instructions/reverse_settlement.rs` | `solana-mainnet` | `on-chain` | `rust` | Reverse/refund settlement |
| `programs/gethr_settlement/Cargo.toml` | `solana-mainnet` | `on-chain` | `toml` | Settlement program dependencies |
| `programs/gethr_kyc_gate/src/lib.rs` | `solana-mainnet` | `on-chain` | `rust` | KYC gate program entry point |
| `programs/gethr_kyc_gate/src/state.rs` | `solana-mainnet` | `on-chain` | `rust` | KYC attestation state |
| `programs/gethr_kyc_gate/src/errors.rs` | `solana-mainnet` | `on-chain` | `rust` | KYC error codes |
| `programs/gethr_kyc_gate/src/instructions/mod.rs` | `solana-mainnet` | `on-chain` | `rust` | KYC instruction router |
| `programs/gethr_kyc_gate/src/instructions/initialize.rs` | `solana-mainnet` | `on-chain` | `rust` | KYC program initialization |
| `programs/gethr_kyc_gate/src/instructions/verify_kyc.rs` | `solana-mainnet` | `on-chain` | `rust` | Create KYC attestation |
| `programs/gethr_kyc_gate/src/instructions/revoke_kyc.rs` | `solana-mainnet` | `on-chain` | `rust` | Revoke KYC attestation |
| `programs/gethr_kyc_gate/Cargo.toml` | `solana-mainnet` | `on-chain` | `toml` | KYC program dependencies |
| `programs/gethr_stablecoin/src/lib.rs` | `solana-mainnet` | `on-chain` | `rust` | gUSD stablecoin program entry point |
| `programs/gethr_stablecoin/src/state.rs` | `solana-mainnet` | `on-chain` | `rust` | gUSD config and mint state definitions |
| `programs/gethr_stablecoin/src/errors.rs` | `solana-mainnet` | `on-chain` | `rust` | gUSD stablecoin error codes |
| `programs/gethr_stablecoin/src/instructions/mod.rs` | `solana-mainnet` | `on-chain` | `rust` | gUSD instruction router |
| `programs/gethr_stablecoin/src/instructions/initialize.rs` | `solana-mainnet` | `on-chain` | `rust` | gUSD program initialization |
| `programs/gethr_stablecoin/src/instructions/mint_gusd.rs` | `solana-mainnet` | `on-chain` | `rust` | Mint gUSD against collateral |
| `programs/gethr_stablecoin/src/instructions/burn_gusd.rs` | `solana-mainnet` | `on-chain` | `rust` | Burn gUSD and release collateral |
| `programs/gethr_stablecoin/src/instructions/accrue_interest.rs` | `solana-mainnet` | `on-chain` | `rust` | Permissionless interest accrual crank |
| `programs/gethr_stablecoin/src/instructions/update_config.rs` | `solana-mainnet` | `on-chain` | `rust` | Update gUSD configuration parameters |
| `programs/gethr_stablecoin/Cargo.toml` | `solana-mainnet` | `on-chain` | `toml` | gUSD stablecoin program dependencies |

## Bridge Layer (Off-Chain Python)

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `bridge/solana_client.py` | `solana-mainnet` | `bridge` | `python` | Solana RPC client (compute budget, batching, retry, WebSocket) |
| `bridge/config.py` | `multi-chain` | `bridge` | `python` | Environment-based configuration for all chains |
| `bridge/settlement_engine.py` | `solana-mainnet, evm-multi` | `bridge` | `python` | 7-path settlement router (x402, Wormhole CCTP, Jupiter) |
| `bridge/unified_collateral.py` | `solana-mainnet, tradfi` | `bridge` | `python` | 11-tier waterfall allocation across 5 rails |
| `bridge/lending_bridge.py` | `solana-mainnet` | `bridge` | `python` | Lending program bridge (positions, repay, close, liquidate) |
| `bridge/kyc_bridge.py` | `solana-mainnet` | `bridge` | `python` | KYC attestation bridge (on-chain + off-chain) |
| `bridge/privacy.py` | `solana-mainnet` | `bridge` | `python` | Privacy layer (Jito bundles, log sanitization, order splitting) |
| `bridge/integration.py` | `multi-chain` | `bridge` | `python` | FastAPI integration endpoints for traditional backend |
| `bridge/wallet_manager.py` | `solana-mainnet, evm-multi` | `bridge` | `python` | Multi-chain wallet management |
| `bridge/__init__.py` | `n/a` | `bridge` | `python` | Package init |
| `bridge/webhook_handler.py` | `multi-chain` | `bridge` | `python` | Stripe webhook processing (card auth, clearing, settlement) |
| `bridge/persistence.py` | `multi-chain` | `bridge` | `python` | Transaction persistence (Supabase primary, in-memory fallback) |

## Rails (Off-Chain Python)

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `bridge/rails/crypto_rail.py` | `solana-mainnet` | `bridge-rail` | `python` | Crypto escrow rail (SPL tokens, Jupiter DEX, batch balances) |
| `bridge/rails/cash_rail.py` | `tradfi` | `bridge-rail` | `python` | Cash/USD ledger rail |
| `bridge/rails/bank_rail.py` | `tradfi` | `bridge-rail` | `python` | Bank rail (Plaid + Column ACH/wire) |
| `bridge/rails/brokerage_rail.py` | `tradfi` | `bridge-rail` | `python` | Brokerage rail (Alpaca equity escrow) |
| `bridge/rails/multi_brokerage_rail.py` | `tradfi` | `bridge-rail` | `python` | Multi-brokerage router (Alpaca, Schwab, IBKR) |
| `bridge/rails/rwa_rail.py` | `evm-multi` | `bridge-rail` | `python` | RWA token rail (Ondo USDY/OUSG, Centrifuge) |
| `bridge/rails/__init__.py` | `n/a` | `bridge-rail` | `python` | Package init |

## Oracle / Automation (Chainlink CRE)

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `chainlink/workflows/price_monitor.go` | `solana-mainnet, chainlink-cre` | `oracle` | `go` | Real-time price monitoring + margin alerts |
| `chainlink/workflows/margin_enforcer.go` | `solana-mainnet, chainlink-cre` | `oracle` | `go` | Auto-liquidation trigger on margin breach |
| `chainlink/workflows/settlement_finalizer.go` | `solana-mainnet, chainlink-cre` | `oracle` | `go` | Cross-chain settlement finalization |
| `chainlink/workflows/kyc_privacy.go` | `solana-mainnet, chainlink-cre` | `oracle` | `go` | Privacy-preserving KYC verification |
| `chainlink/config/workflow_config.toml` | `chainlink-cre` | `oracle` | `toml` | CRE workflow configuration |

## Scripts

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `scripts/init_programs.py` | `solana-mainnet` | `scripts` | `python` | On-chain program initialization (idempotent) |
| `scripts/__init__.py` | `n/a` | `scripts` | `python` | Package init |

## Tests

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `tests/test_e2e_transactions.py` | `solana-devnet` | `test` | `python` | End-to-end transaction flows (20 scenarios, all 5 rails) |
| `tests/test_stress_integration.py` | `solana-devnet` | `test` | `python` | Stress + throughput + fault tolerance (25 tests) |
| `tests/test_security_attacks.py` | `solana-devnet` | `test` | `python` | Security attack vectors (30 tests) |
| `tests/test_backtest.py` | `solana-devnet` | `test` | `python` | Scenario-based backtesting (real-world purchase flows) |
| `tests/test_settlement_paths.py` | `solana-devnet` | `test` | `python` | Settlement path unit tests |
| `tests/test_solana_programs.py` | `solana-devnet` | `test` | `python` | On-chain program unit tests |
| `tests/test_chainlink_workflows.py` | `chainlink-cre` | `test` | `python` | Chainlink CRE workflow tests |
| `tests/test_escrow_lending_pipeline.py` | `solana-devnet` | `test` | `python` | Escrow-to-lending pipeline integration |
| `tests/test_integration.py` | `solana-devnet` | `test` | `python` | Bridge integration tests |
| `tests/test_privacy.py` | `solana-devnet` | `test` | `python` | Privacy layer tests |
| `tests/test_cross_protocol_speed.py` | `solana-devnet` | `test` | `python` | Cross-protocol latency benchmarks |
| `tests/conftest.py` | `n/a` | `test` | `python` | Shared test fixtures |
| `tests/__init__.py` | `n/a` | `test` | `python` | Package init |

## Configuration

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `Anchor.toml` | `solana-mainnet` | `config` | `toml` | Anchor framework configuration |
| `Cargo.toml` | `solana-mainnet` | `config` | `toml` | Rust workspace root |

## Documentation

| File | Network | Layer | Language | Description |
|------|---------|-------|----------|-------------|
| `docs/cross-rail-flows.md` | `multi-chain` | `docs` | `markdown` | All 7 settlement paths (card tap to merchant) |
| `docs/debit-card-tap.md` | `multi-chain` | `docs` | `markdown` | Debit card tap flow architecture |
| `docs/revenue-model.md` | `multi-chain` | `docs` | `markdown` | Revenue model and unit economics |
| `docs/gptt.md` | `multi-chain` | `docs` | `markdown` | gethr Platform system architecture (Ashmit's full-stack reference) |
| `docs/INTEGRATED_ARCHITECTURE.md` | `multi-chain` | `docs` | `markdown` | Cross-backend integration architecture (blockchain + FastAPI) |
| `README.md` | `multi-chain` | `docs` | `markdown` | Blockchain backend overview and quick start |
| `ARCHITECTURE.md` | `multi-chain` | `docs` | `markdown` | Blockchain-specific system architecture |

---

## Tag Legend

| Tag | Meaning |
|-----|---------|
| `solana-mainnet` | Targets Solana mainnet-beta (devnet for testing) |
| `evm-multi` | Targets multiple EVM chains (Ethereum, Polygon, Base, Arbitrum) |
| `chainlink-cre` | Chainlink Runtime Environment workflows |
| `tradfi` | Traditional finance integration (banks, brokerages) |
| `multi-chain` | Operates across multiple networks |
| `on-chain` | Deployed to Solana as Anchor programs |
| `bridge` | Off-chain Python layer connecting on-chain to tradfi |
| `bridge-rail` | Specific asset rail within the bridge |
| `oracle` | Chainlink CRE oracle/automation |
| `test` | Test files (run against devnet/mocks) |
| `config` | Build/deploy configuration |
| `docs` | Documentation |
| `scripts` | Operational scripts |
