"""
Blockchain bridge configuration.

All settings are loaded from environment variables with the GETHR_BLOCKCHAIN_ prefix.
"""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings


class BlockchainConfig(BaseSettings):
    """Central configuration for all blockchain bridge components."""

    model_config = {"env_prefix": "GETHR_BLOCKCHAIN_"}

    # ── Solana RPC ──────────────────────────────────────────────────────
    SOLANA_RPC_URL: str = "https://api.devnet.solana.com"
    SOLANA_WS_URL: str = "wss://api.devnet.solana.com"
    SOLANA_AUTHORITY_KEYPAIR: str = Field(
        default="",
        description="Base-58 encoded authority keypair or path to JSON file",
    )

    # ── Program IDs (must match Anchor.toml) ────────────────────────────
    ESCROW_PROGRAM_ID: str = "Esc1111111111111111111111111111111111111111"
    LENDING_PROGRAM_ID: str = "Lnd1111111111111111111111111111111111111111"
    SETTLEMENT_PROGRAM_ID: str = "Set1111111111111111111111111111111111111111"
    KYC_GATE_PROGRAM_ID: str = "Kyc1111111111111111111111111111111111111111"

    # ── Token Mints (devnet defaults) ───────────────────────────────────
    USDC_MINT: str = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    USDT_MINT: str = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
    WBTC_MINT: str = "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh"
    WSOL_MINT: str = "So11111111111111111111111111111111111111112"
    WETH_MINT: str = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"

    # ── Jupiter DEX ─────────────────────────────────────────────────────
    JUPITER_API_URL: str = "https://quote-api.jup.ag/v6"

    # ── Chainlink ───────────────────────────────────────────────────────
    CHAINLINK_CRE_ENDPOINT: str = ""
    CHAINLINK_CCIP_ROUTER: str = ""

    # ── Wormhole CCTP (primary cross-chain bridge for Solana) ─────────
    WORMHOLE_CCTP_PROGRAM: str = ""  # Solana program ID for Wormhole CCTP
    WORMHOLE_CORE_BRIDGE: str = ""
    WORMHOLE_API_URL: str = "https://api.wormholescan.io"
    CIRCLE_CCTP_DOMAIN_SOLANA: int = 5
    CIRCLE_TOKEN_MESSENGER: str = ""  # Solana program for Circle TokenMessenger
    CIRCLE_ATTESTATION_API: str = "https://iris-api.circle.com"

    # ── x402 (Coinbase pay-per-call) ────────────────────────────────────
    X402_ENDPOINT: str = ""
    X402_API_KEY: str = ""

    # ── Alpaca Markets (brokerage rail) ─────────────────────────────────
    ALPACA_API_KEY: str = ""
    ALPACA_API_SECRET: str = ""
    ALPACA_BASE_URL: str = "https://paper-api.alpaca.markets"

    # ── Schwab (Charles Schwab API) ───────────────────────────────────────
    SCHWAB_CLIENT_ID: str = ""
    SCHWAB_CLIENT_SECRET: str = ""
    SCHWAB_REDIRECT_URI: str = ""

    # ── Interactive Brokers ───────────────────────────────────────────────
    IBKR_GATEWAY_URL: str = ""
    IBKR_ACCOUNT_ID: str = ""
    IBKR_CA_BUNDLE: str = ""  # Path to CA bundle for IBKR gateway, empty = system default

    # ── Plaid Investments (read-only brokerage aggregation) ───────────────
    USE_PLAID_INVESTMENTS: bool = False

    # ── Multi-brokerage ───────────────────────────────────────────────────
    USE_MULTI_BROKERAGE: bool = False

    # ── Plaid (bank account linking) ──────────────────────────────────────
    PLAID_CLIENT_ID: str = ""
    PLAID_SECRET: str = ""
    PLAID_ENV: str = "sandbox"  # sandbox, development, production
    PLAID_PRODUCTS: str = "auth,transactions,transfer,balance"

    # ── Column (FBO bank accounts) ────────────────────────────────────────
    COLUMN_API_KEY: str = ""
    COLUMN_ENV: str = "sandbox"  # sandbox, production
    COLUMN_FBO_ACCOUNT_ID: str = ""

    # ── RWA Token Collateral (accept existing RWA tokens) ─────────────────
    ONDO_API_URL: str = "https://api.ondo.finance"
    ONDO_API_KEY: str = ""
    USDY_CONTRACT: str = ""  # EVM address for USDY
    OUSG_CONTRACT: str = ""  # EVM address for OUSG
    CENTRIFUGE_API_URL: str = "https://api.centrifuge.io"
    CENTRIFUGE_API_KEY: str = ""
    USE_RWA_RAIL: bool = False

    # ── Fee schedule ────────────────────────────────────────────────────
    MERCHANT_FEE_BPS: int = 150  # 1.5% — under credit card's 2-3.3%

    # ── Feature flags ───────────────────────────────────────────────────
    BLOCKCHAIN_ENABLED: bool = False
    USE_ONCHAIN_ESCROW: bool = False
    USE_ONCHAIN_LENDING: bool = False
    USE_ONCHAIN_SETTLEMENT: bool = False
    USE_ZK_KYC: bool = False
    USE_BROKERAGE_RAIL: bool = False
    USE_BANK_RAIL: bool = False

    # ── Privacy ──────────────────────────────────────────────────────────
    PRIVACY_ENABLED: bool = True
    JITO_BUNDLE_URL: str = "https://mainnet.block-engine.jito.wtf/api/v1/bundles"
    JITO_TIP_LAMPORTS: int = 1_000_000  # 0.001 SOL per bundle
    TRADE_SPLIT_THRESHOLD_CENTS: int = 1_000_000  # $10K — split orders above this
    WEBHOOK_HMAC_SECRET: str = ""
    LOG_SANITIZATION_ENABLED: bool = True

    # ── Wallet ────────────────────────────────────────────────────────────
    WALLETCONNECT_PROJECT_ID: str = ""
    SUPPORTED_EVM_CHAINS: str = "1,137,8453,42161"  # mainnet, polygon, base, arbitrum
    USE_WALLET_VERIFICATION: bool = False
