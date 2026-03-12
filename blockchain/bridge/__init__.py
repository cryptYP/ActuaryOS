"""
gethr Blockchain Bridge — unified Python layer between FastAPI backend and Solana programs.

Usage:
    from blockchain.bridge import BlockchainBridge, BlockchainConfig

    config = BlockchainConfig()  # loads from GETHR_BLOCKCHAIN_* env vars
    bridge = BlockchainBridge(config)

    # Reserve collateral across all rails
    result = await bridge.collateral.reserve_collateral(
        user_id="usr_123",
        auth_id="auth_456",
        usd_amount_cents=50000,
        preferred_assets=["USDC", "AAPL"],
        user_wallet="7xKXt...",
    )
"""

from __future__ import annotations

from typing import Any, Optional

import structlog

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.kyc_bridge import KycBridge
from blockchain.bridge.lending_bridge import LendingBridge
from blockchain.bridge.privacy import (
    PrivacyLayer,
    SecureAPIClient,
    SecureWebhookHandler,
    AttestationSaltManager,
    LogSanitizer,
    PrivateSwapResult,
    PrivateTradeResult,
    create_privacy_layer,
)
from blockchain.bridge.rails.bank_rail import BankRail
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.cash_rail import CashRail
from blockchain.bridge.rails.crypto_rail import CryptoRail
from blockchain.bridge.rails.multi_brokerage_rail import MultiBrokerageRail
from blockchain.bridge.rails.rwa_rail import RWARail
from blockchain.bridge.settlement_engine import SettlementEngine, X402Client, X402PaymentError
from blockchain.bridge.solana_client import SolanaClient
from blockchain.bridge.unified_collateral import UnifiedCollateralManager
from blockchain.bridge.wallet_manager import WalletManager

log = structlog.get_logger(__name__)

__all__ = [
    "BlockchainBridge",
    "BlockchainConfig",
    "UnifiedCollateralManager",
    "SettlementEngine",
    "X402Client",
    "X402PaymentError",
    "KycBridge",
    "LendingBridge",
    "CryptoRail",
    "BrokerageRail",
    "CashRail",
    "BankRail",
    "MultiBrokerageRail",
    "RWARail",
    "WalletManager",
    "SolanaClient",
    "PrivacyLayer",
    "SecureAPIClient",
    "SecureWebhookHandler",
    "AttestationSaltManager",
    "LogSanitizer",
    "PrivateSwapResult",
    "PrivateTradeResult",
    "create_privacy_layer",
]


class BlockchainBridge:
    """
    Factory class that wires together all blockchain bridge components.

    This is the single object that should be instantiated at app startup
    and injected into FastAPI's dependency container.
    """

    def __init__(
        self,
        config: Optional[BlockchainConfig] = None,
        ledger_service: Optional[Any] = None,
    ) -> None:
        self.config = config or BlockchainConfig()

        # ── Privacy Layer (initialized first so other components can use it) ──
        self.privacy: Optional[PrivacyLayer] = None
        if self.config.PRIVACY_ENABLED:
            self.privacy = create_privacy_layer(self.config)

        # ── Solana client (shared across crypto rail, KYC, lending) ──
        self.solana = SolanaClient(
            rpc_url=self.config.SOLANA_RPC_URL,
            authority_keypair=self.config.SOLANA_AUTHORITY_KEYPAIR,
        )

        # ── Rails ──
        self.crypto = CryptoRail(
            solana=self.solana,
            config=self.config,
        )
        self.brokerage = BrokerageRail(config=self.config)
        self.cash = CashRail(ledger_service=ledger_service)

        # Optional rails (behind feature flags)
        self.wallets: Optional[WalletManager] = (
            WalletManager(config=self.config)
            if self.config.USE_WALLET_VERIFICATION or self.config.USE_RWA_RAIL
            else None
        )
        self.bank: Optional[BankRail] = (
            BankRail(config=self.config) if self.config.USE_BANK_RAIL else None
        )
        self.multi_brokerage: Optional[MultiBrokerageRail] = (
            MultiBrokerageRail(config=self.config) if self.config.USE_MULTI_BROKERAGE else None
        )
        self.rwa: Optional[RWARail] = (
            RWARail(config=self.config) if self.config.USE_RWA_RAIL else None
        )

        # ── Orchestrators ──
        self.collateral = UnifiedCollateralManager(
            crypto_rail=self.crypto,
            brokerage_rail=self.brokerage,
            cash_rail=self.cash,
            config=self.config,
            bank_rail=self.bank,
            multi_brokerage_rail=self.multi_brokerage,
            rwa_rail=self.rwa,
            wallet_manager=self.wallets,
        )
        self.settlement = SettlementEngine(
            crypto_rail=self.crypto,
            brokerage_rail=self.brokerage,
            config=self.config,
            solana=self.solana,
        )

        # Wire the privacy layer's secure client into the settlement engine
        # so that all settlement HTTP calls go through the privacy-protected client.
        if self.privacy is not None:
            self.settlement._privacy = self.privacy

        self.kyc = KycBridge(
            solana=self.solana,
            config=self.config,
        )

        # ── Lending (feature-flagged) ──
        self.lending: Optional[LendingBridge] = None
        if self.config.USE_ONCHAIN_LENDING:
            self.lending = LendingBridge(
                solana=self.solana,
                config=self.config,
            )

        log.info(
            "blockchain_bridge_initialized",
            blockchain_enabled=self.config.BLOCKCHAIN_ENABLED,
            onchain_escrow=self.config.USE_ONCHAIN_ESCROW,
            onchain_lending=self.config.USE_ONCHAIN_LENDING,
            onchain_settlement=self.config.USE_ONCHAIN_SETTLEMENT,
            zk_kyc=self.config.USE_ZK_KYC,
            brokerage_rail=self.config.USE_BROKERAGE_RAIL,
            bank_rail=self.config.USE_BANK_RAIL,
            multi_brokerage=self.config.USE_MULTI_BROKERAGE,
            rwa_rail=self.config.USE_RWA_RAIL,
            privacy=self.config.PRIVACY_ENABLED,
        )

    async def close(self) -> None:
        """Gracefully shut down all connections."""
        await self.solana.close()
        await self.crypto.close()
        await self.brokerage.close()
        await self.settlement.close()
        if self.bank is not None:
            await self.bank.close()
        if self.multi_brokerage is not None:
            await self.multi_brokerage.close()
        if self.rwa is not None:
            await self.rwa.close()
        if self.privacy is not None:
            await self.privacy.close()
        log.info("blockchain_bridge_closed")

    async def health_check(self) -> dict[str, Any]:
        """Check connectivity to all external services."""
        checks: dict[str, Any] = {
            "blockchain_enabled": self.config.BLOCKCHAIN_ENABLED,
        }

        # Solana RPC
        if self.config.BLOCKCHAIN_ENABLED:
            try:
                client = await self.solana._ensure_client()
                resp = await client.get_health()
                checks["solana_rpc"] = "ok"
            except Exception as exc:
                checks["solana_rpc"] = f"error: {exc}"

        # Alpaca
        if self.config.USE_BROKERAGE_RAIL:
            try:
                alpaca = await self.brokerage._client()
                resp = await alpaca.get("/v2/account")
                checks["alpaca"] = "ok" if resp.status_code == 200 else f"error: {resp.status_code}"
            except Exception as exc:
                checks["alpaca"] = f"error: {exc}"

        # Bank rail (Plaid + Column)
        if self.config.USE_BANK_RAIL and self.bank is not None:
            try:
                plaid = await self.bank._plaid_client()
                checks["plaid"] = "ok"
            except Exception as exc:
                checks["plaid"] = f"error: {exc}"
            if self.bank._column_configured:
                try:
                    column = await self.bank._column_client()
                    checks["column"] = "ok"
                except Exception as exc:
                    checks["column"] = f"error: {exc}"

        # Multi-brokerage
        if self.config.USE_MULTI_BROKERAGE and self.multi_brokerage is not None:
            checks["multi_brokerage_providers"] = list(self.multi_brokerage._providers.keys())

        # RWA rail
        if self.config.USE_RWA_RAIL and self.rwa is not None:
            checks["rwa_rail"] = "ok"

        # Lending bridge
        if self.config.USE_ONCHAIN_LENDING and self.lending is not None:
            checks["lending"] = "ok"

        # Privacy layer
        if self.config.PRIVACY_ENABLED and self.privacy is not None:
            checks["privacy"] = "ok"
            checks["privacy_webhook"] = "configured" if self.privacy.webhook is not None else "no_hmac_secret"

        # Wallet manager
        if self.wallets is not None:
            checks["wallet_manager"] = "ok"

        # KYC bridge
        checks["kyc"] = "ok"

        return checks
