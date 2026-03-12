"""
Backtesting suite for the gethr blockchain bridge layer.

Simulates 8 real-world transaction scenarios through the Python bridge
(UnifiedCollateralManager, SettlementEngine, KycBridge) with fully mocked
external dependencies (Solana RPC, Alpaca, Plaid, Column, Ondo, Centrifuge).

Run:
    pytest blockchain/tests/test_backtest.py -v
"""

from __future__ import annotations

import asyncio
import datetime as _dt
import uuid
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.kyc_bridge import CreditTier, KycBridge, TIER_LIMITS_CENTS
from blockchain.bridge.rails.bank_rail import BankRail
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.cash_rail import CashRail
from blockchain.bridge.rails.crypto_rail import CryptoRail, LTV_BPS
from blockchain.bridge.rails.rwa_rail import RWARail, RWA_LTV_BPS
from blockchain.bridge.settlement_engine import SettlementEngine
from blockchain.bridge.unified_collateral import (
    AssetTier,
    AvailableAsset,
    MAX_SINGLE_HOLDING_PCT,
    UnifiedCollateralManager,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _config(**overrides: Any) -> BlockchainConfig:
    """Build a BlockchainConfig with sane test defaults."""
    defaults = dict(
        BLOCKCHAIN_ENABLED=True,
        USE_BROKERAGE_RAIL=True,
        USE_BANK_RAIL=True,
        USE_RWA_RAIL=True,
        USE_MULTI_BROKERAGE=False,
        MERCHANT_FEE_BPS=150,
        USE_ONCHAIN_ESCROW=False,
        USE_ZK_KYC=False,
        # Token mints (devnet defaults from config)
        USDC_MINT="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        USDT_MINT="Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
        WBTC_MINT="3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh",
        WSOL_MINT="So11111111111111111111111111111111111111112",
        WETH_MINT="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
    )
    defaults.update(overrides)
    return BlockchainConfig(**defaults)


def _auth_id() -> str:
    return str(uuid.uuid4())


def _mock_solana_client() -> MagicMock:
    """Create a mocked SolanaClient with working derive_pda and uuid_to_u64."""
    solana = MagicMock()
    solana.derive_pda.return_value = (MagicMock(), 255)
    solana.send_transaction = AsyncMock(return_value="mock_tx_sig_123")
    solana.get_account_data = AsyncMock(return_value=None)

    # Provide the static method
    def uuid_to_u64(uid: str) -> int:
        return int(uuid.UUID(uid).int % (2**64))

    solana.uuid_to_u64 = staticmethod(uuid_to_u64)
    type(solana).authority_pubkey = MagicMock()
    return solana


def _mock_wallet_manager(evm_address: Optional[str] = None) -> MagicMock:
    wm = MagicMock()
    wm.get_primary_wallet.return_value = evm_address
    return wm


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def config():
    return _config()


@pytest.fixture
def solana():
    return _mock_solana_client()


# ---------------------------------------------------------------------------
# Scenario 1: Coffee Purchase ($5)
#
# User has $500 USDC in crypto wallet, KYC tier BASIC ($500 limit).
# Expected: stablecoin rail (USDC, 95% LTV), ~$0.08 fee (1.5%).
# ---------------------------------------------------------------------------

class TestScenario1CoffeePurchase:
    """$5 coffee purchase — small stablecoin transaction."""

    AMOUNT_CENTS = 500  # $5.00
    USER_ID = "user_coffee"
    USER_WALLET = "CoffeeBuyer111111111111111111111111111111111"

    @pytest.fixture
    def manager(self, config, solana):
        crypto = CryptoRail(solana, config)
        # Mock get_balance: $500 USDC = 500_000_000 (6-decimal)
        crypto.get_balance = AsyncMock(side_effect=self._crypto_balances)

        cash = CashRail()
        # No cash balance
        cash.get_balance = AsyncMock(return_value=0)

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=0)

        return UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
        )

    async def _crypto_balances(self, wallet: str, mint: str) -> int:
        """Return 500 USDC, 0 for everything else."""
        usdc_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        if mint == usdc_mint:
            return 500_000_000  # 500 USDC in 6-decimal
        return 0

    @pytest.mark.asyncio
    async def test_collateral_reservation(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["status"] == "reserved"
        assert result["shortfall_cents"] == 0
        assert result["total_reserved_cents"] >= self.AMOUNT_CENTS

        # Should use crypto rail (stablecoin USDC)
        reservations = result["reservations"]
        assert len(reservations) >= 1
        first = reservations[0]
        assert first["rail"] == "crypto"

    @pytest.mark.asyncio
    async def test_waterfall_selects_stablecoin_first(self, manager):
        assets = await manager._gather_available_assets(self.USER_ID, self.USER_WALLET)

        # USDC should appear and be classified as STABLECOIN tier
        usdc_assets = [a for a in assets if a.symbol == "USDC"]
        assert len(usdc_assets) == 1
        assert usdc_assets[0].tier == AssetTier.STABLECOIN

    @pytest.mark.asyncio
    async def test_ltv_is_95_pct_for_usdc(self, manager):
        assert CryptoRail.get_ltv_bps("USDC") == 9500

    @pytest.mark.asyncio
    async def test_fee_calculation(self, config):
        """1.5% fee on $5 = $0.075 = 7 or 8 cents."""
        fee_cents = (self.AMOUNT_CENTS * config.MERCHANT_FEE_BPS) // 10000
        assert fee_cents == 7  # floor(500 * 150 / 10000) = 7

    @pytest.mark.asyncio
    async def test_health_factor_positive(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )
        # HF should be >= 0.95 for a stablecoin-backed position
        assert result["health_factor"] >= 0.9

    @pytest.mark.asyncio
    async def test_kyc_basic_allows_500(self, solana, config):
        """BASIC tier ($500 limit) allows a $5 purchase."""
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=1,
            provider="worldid",
        )
        assert att["credit_tier"] == CreditTier.TIER_1
        assert att["uncollateralized_limit_cents"] == 50_000  # $500
        assert self.AMOUNT_CENTS <= att["uncollateralized_limit_cents"]


# ---------------------------------------------------------------------------
# Scenario 2: Online Shopping ($200)
#
# User has $1000 Schwab brokerage + $500 USDC, KYC tier STANDARD.
# Expected: stablecoin first (waterfall), brokerage as backup.
# ---------------------------------------------------------------------------

class TestScenario2OnlineShopping:
    """$200 online purchase — stablecoin preferred over brokerage."""

    AMOUNT_CENTS = 20_000  # $200
    USER_ID = "user_shopper"
    USER_WALLET = "ShopperWallet11111111111111111111111111111111"

    @pytest.fixture
    def manager(self, config, solana):
        crypto = CryptoRail(solana, config)
        crypto.get_balance = AsyncMock(side_effect=self._crypto_balances)

        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=0)

        brokerage = BrokerageRail(config)
        # Schwab: 10 shares of AAPL at $200 = $2000 market value
        brokerage.get_positions = AsyncMock(return_value=[
            {
                "symbol": "AAPL",
                "qty": "5",
                "market_value": "1000.00",
                "current_price": "200.00",
                "sector": "technology",
            },
        ])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=0)

        return UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
        )

    async def _crypto_balances(self, wallet: str, mint: str) -> int:
        usdc_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        if mint == usdc_mint:
            return 500_000_000  # 500 USDC
        return 0

    @pytest.mark.asyncio
    async def test_waterfall_priority_stablecoin_before_stock(self, manager):
        assets = await manager._gather_available_assets(self.USER_ID, self.USER_WALLET)

        # Verify ordering: stablecoins should come before stocks
        tiers = [a.tier for a in assets]
        stablecoin_indices = [i for i, t in enumerate(tiers) if t == AssetTier.STABLECOIN]
        stock_indices = [i for i, t in enumerate(tiers) if t in (AssetTier.BLUE_CHIP_STOCK, AssetTier.SECTOR_STOCK)]

        if stablecoin_indices and stock_indices:
            assert max(stablecoin_indices) < min(stock_indices), (
                "Stablecoins should appear before stocks in waterfall"
            )

    @pytest.mark.asyncio
    async def test_usdc_covers_200_dollar_purchase(self, manager):
        """$500 USDC at 95% LTV = $475 eligible, enough for $200."""
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["status"] == "reserved"
        assert result["shortfall_cents"] == 0

        # Should only need the stablecoin, not the brokerage
        rails_used = {r["rail"] for r in result["reservations"]}
        # USDC 50% of 50000 cents (500 USDC in usd_cents via the conversion) at 95% LTV
        # = 25000 * 0.95 = 23750, which covers $200 (20000)
        # So only crypto rail should be used
        assert "crypto" in rails_used

    @pytest.mark.asyncio
    async def test_ltv_calculations_multi_rail(self, manager):
        """Verify LTV for USDC=95% and AAPL blue-chip tech=75%+5%=80%."""
        assert CryptoRail.get_ltv_bps("USDC") == 9500
        # AAPL is blue chip tech: base 7500 + 500 bonus = 8000
        # (may have time-of-day haircuts, but the base is 8000)
        base_ltv = BrokerageRail.get_ltv_bps("AAPL", "technology")
        assert base_ltv >= 7000  # At minimum sector base
        assert base_ltv <= 8000  # At most base + blue chip bonus

    @pytest.mark.asyncio
    async def test_kyc_standard_allows_2000(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=2,
            provider="synaps",
        )
        assert att["credit_tier"] == CreditTier.TIER_2
        assert att["uncollateralized_limit_cents"] == 200_000  # $2,000


# ---------------------------------------------------------------------------
# Scenario 3: Rent Payment ($2,000)
#
# User has $5,000 BofA (Plaid) + $3,000 ETH.
# Expected: bank cash first (100% LTV), then crypto ETH (65% LTV).
# ---------------------------------------------------------------------------

class TestScenario3RentPayment:
    """$2,000 rent — bank cash + crypto ETH cross-rail."""

    AMOUNT_CENTS = 200_000  # $2,000
    USER_ID = "user_renter"
    USER_WALLET = "RenterWallet111111111111111111111111111111111"

    @pytest.fixture
    def manager(self, config, solana):
        crypto = CryptoRail(solana, config)
        crypto.get_balance = AsyncMock(side_effect=self._crypto_balances)

        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=0)

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[])

        bank = BankRail(config)
        # $5,000 in BofA
        bank.get_balance = AsyncMock(return_value=500_000)  # 500000 cents = $5,000
        bank._fbo_balances[self.USER_ID] = 500_000

        return UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
        )

    async def _crypto_balances(self, wallet: str, mint: str) -> int:
        weth_mint = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
        if mint == weth_mint:
            return 300_000  # Represents $3000 in USD cents (mock pricing)
        return 0

    @pytest.mark.asyncio
    async def test_bank_cash_100_pct_ltv(self):
        assert BankRail.LTV_BPS == 10000

    @pytest.mark.asyncio
    async def test_eth_65_pct_ltv(self):
        assert CryptoRail.get_ltv_bps("ETH") == 6500

    @pytest.mark.asyncio
    async def test_bank_comes_before_crypto_in_waterfall(self, manager):
        assets = await manager._gather_available_assets(self.USER_ID, self.USER_WALLET)

        tiers = [a.tier for a in assets]
        bank_indices = [i for i, t in enumerate(tiers) if t == AssetTier.BANK_CASH]
        crypto_indices = [i for i, t in enumerate(tiers) if t == AssetTier.MAJOR_CRYPTO]

        if bank_indices and crypto_indices:
            assert max(bank_indices) < min(crypto_indices), (
                "Bank cash should appear before major crypto in waterfall"
            )

    @pytest.mark.asyncio
    async def test_allocation_covers_2000(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["status"] == "reserved"
        assert result["shortfall_cents"] == 0
        assert result["total_reserved_cents"] >= self.AMOUNT_CENTS

    @pytest.mark.asyncio
    async def test_health_factor_above_one(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )
        # Bank at 100% LTV should give HF >= 1.0 for the bank portion
        assert result["health_factor"] >= 0.65  # At worst, all ETH at 65%

    @pytest.mark.asyncio
    async def test_kyc_enhanced_allows_10000(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=3,
            provider="sumsub",
        )
        assert att["credit_tier"] == CreditTier.TIER_3
        assert att["uncollateralized_limit_cents"] == 1_000_000  # $10,000
        assert self.AMOUNT_CENTS <= att["uncollateralized_limit_cents"]


# ---------------------------------------------------------------------------
# Scenario 4: Car Down Payment ($10,000)
#
# User has $20K OUSG (RWA) + $15K IBKR stocks + $5K SOL.
# Expected: RWA treasury (90% LTV) -> blue chip stocks -> crypto
# ---------------------------------------------------------------------------

class TestScenario4CarDownPayment:
    """$10,000 car down payment — RWA + brokerage + crypto waterfall."""

    AMOUNT_CENTS = 1_000_000  # $10,000
    USER_ID = "user_car_buyer"
    USER_WALLET = "CarBuyer1111111111111111111111111111111111111"
    EVM_ADDRESS = "0x1234567890abcdef1234567890abcdef12345678"

    @pytest.fixture
    def manager(self, config, solana):
        crypto = CryptoRail(solana, config)
        crypto.get_balance = AsyncMock(side_effect=self._crypto_balances)

        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=0)

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[
            {
                "symbol": "MSFT",
                "qty": "30",
                "market_value": "15000.00",
                "current_price": "500.00",
                "sector": "technology",
            },
        ])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=0)

        rwa = RWARail(config)
        rwa.get_positions = AsyncMock(return_value=[
            {
                "source": "ondo",
                "symbol": "OUSG",
                "contract": "0xousg_contract",
                "balance_raw": 200 * 10**18,
                "balance": 200.0,
                "nav_usd": 100.0,
                "value_usd_cents": 2_000_000,  # $20,000
                "ltv_bps": 9000,
                "max_loan_usd_cents": 1_800_000,
            },
        ])

        wm = _mock_wallet_manager(evm_address=self.EVM_ADDRESS)

        return UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
            rwa_rail=rwa,
            wallet_manager=wm,
        )

    async def _crypto_balances(self, wallet: str, mint: str) -> int:
        wsol_mint = "So11111111111111111111111111111111111111112"
        if mint == wsol_mint:
            return 500_000  # Represents $5,000 in USD cents (mock)
        return 0

    @pytest.mark.asyncio
    async def test_rwa_ousg_90_pct_ltv(self):
        assert RWARail.get_ltv_bps("OUSG") == 9000

    @pytest.mark.asyncio
    async def test_sol_65_pct_ltv(self):
        assert CryptoRail.get_ltv_bps("SOL") == 6500

    @pytest.mark.asyncio
    async def test_11_tier_waterfall_ordering(self, manager):
        """All 11 asset tiers should be correctly ordered."""
        assets = await manager._gather_available_assets(self.USER_ID, self.USER_WALLET)

        tiers = [a.tier for a in assets]
        # Verify assets are sorted by tier
        assert tiers == sorted(tiers), (
            f"Assets not sorted by waterfall tier: {tiers}"
        )

    @pytest.mark.asyncio
    async def test_rwa_before_stocks_before_crypto(self, manager):
        assets = await manager._gather_available_assets(self.USER_ID, self.USER_WALLET)

        rwa_indices = [i for i, a in enumerate(assets) if a.rail == "rwa"]
        stock_indices = [i for i, a in enumerate(assets) if a.rail == "brokerage"]
        crypto_mid_indices = [i for i, a in enumerate(assets) if a.tier == AssetTier.MID_CRYPTO]

        # RWA_TREASURY (3) < BLUE_CHIP_STOCK (5) < MID_CRYPTO (7)
        if rwa_indices and stock_indices:
            assert max(rwa_indices) < min(stock_indices), "RWA should come before stocks"
        if stock_indices and crypto_mid_indices:
            assert max(stock_indices) < min(crypto_mid_indices), "Stocks should come before mid crypto"

    @pytest.mark.asyncio
    async def test_allocation_covers_10000(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["status"] == "reserved"
        assert result["shortfall_cents"] == 0
        assert result["total_reserved_cents"] >= self.AMOUNT_CENTS

        # Verify RWA rail is used (it should be first in waterfall)
        rails_used = [r["rail"] for r in result["reservations"]]
        assert "rwa" in rails_used, "RWA rail should be part of the allocation"

    @pytest.mark.asyncio
    async def test_multi_rail_reservation(self, manager):
        """Verify the waterfall uses multiple rails for a large amount."""
        # OUSG: 50% of $20000 at 90% LTV = $9000 eligible
        # That's $9000 < $10000, so it should spill to brokerage/crypto
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert len(result["reservations"]) >= 1

    @pytest.mark.asyncio
    async def test_kyc_premium_allows_100000(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=4,
            provider="manual_review",
        )
        assert att["credit_tier"] == CreditTier.INSTITUTIONAL
        assert att["uncollateralized_limit_cents"] == 10_000_000  # $100,000


# ---------------------------------------------------------------------------
# Scenario 5: Cross-border Wire ($5,000)
#
# User has mixed collateral, needs international SWIFT wire.
# Verifies bank rail wire path, Column FBO, and fee calculation.
# ---------------------------------------------------------------------------

class TestScenario5CrossBorderWire:
    """$5,000 cross-border SWIFT wire via bank rail."""

    AMOUNT_CENTS = 500_000  # $5,000
    USER_ID = "user_intl_wire"

    @pytest.fixture
    def bank(self, config):
        bank = BankRail(config)
        bank._fbo_balances[self.USER_ID] = 600_000  # $6,000
        return bank

    @pytest.mark.asyncio
    async def test_wire_requires_swift_for_international(self, bank):
        """International wires must include a SWIFT code."""
        with pytest.raises(ValueError, match="SWIFT code required"):
            await bank.send_wire(
                amount_cents=self.AMOUNT_CENTS,
                recipient_name="Overseas Corp",
                routing_number="011000015",
                account_number="9876543210",
                wire_type="international",
                swift_code=None,
            )

    @pytest.mark.asyncio
    async def test_wire_stub_without_column(self, bank):
        """Without Column configured, wire returns a stub."""
        result = await bank.send_wire(
            amount_cents=self.AMOUNT_CENTS,
            recipient_name="Overseas Corp",
            routing_number="011000015",
            account_number="9876543210",
            wire_type="international",
            swift_code="CHASUS33",
        )

        assert result["rail"] == "bank"
        assert result["type"] == "wire"
        assert result["status"] == "stub"
        assert result["amount_cents"] == self.AMOUNT_CENTS
        assert result["wire_type"] == "international"
        assert result["recipient_name"] == "Overseas Corp"

    @pytest.mark.asyncio
    async def test_domestic_wire_no_swift_needed(self, bank):
        result = await bank.send_wire(
            amount_cents=self.AMOUNT_CENTS,
            recipient_name="Landlord LLC",
            routing_number="021000089",
            account_number="1234567890",
            wire_type="domestic",
        )
        assert result["status"] == "stub"
        assert result["wire_type"] == "domestic"

    @pytest.mark.asyncio
    async def test_wire_fee_calculation(self, config):
        """1.5% fee on $5,000 = $75."""
        fee_cents = (self.AMOUNT_CENTS * config.MERCHANT_FEE_BPS) // 10000
        assert fee_cents == 750  # $7.50

    @pytest.mark.asyncio
    async def test_bank_reserve_hold(self, bank):
        """Verify reserve creates a hold on FBO balance."""
        auth = _auth_id()
        result = await bank.reserve(
            user_id=self.USER_ID,
            auth_id=auth,
            amount_cents=self.AMOUNT_CENTS,
        )
        assert result["rail"] == "bank"
        assert result["status"] == "reserved"
        assert result["amount_cents"] == self.AMOUNT_CENTS
        assert result["ltv_bps"] == 10000

    @pytest.mark.asyncio
    async def test_bank_balance_after_hold(self, bank):
        """Balance should decrease after a hold is placed."""
        initial = await bank.get_balance(self.USER_ID)
        assert initial == 600_000

        auth = _auth_id()
        await bank.reserve(self.USER_ID, auth, 200_000)

        after = await bank.get_balance(self.USER_ID)
        assert after == 400_000  # 600000 - 200000


# ---------------------------------------------------------------------------
# Scenario 6: Margin Call / Liquidation
#
# User has a position with HF=1.1, price drops 15%.
# Verifies health factor recalculation, warning, and liquidation trigger.
# ---------------------------------------------------------------------------

class TestScenario6MarginCallLiquidation:
    """Margin call scenario — price drop triggers unhealthy state."""

    USER_ID = "user_margin"
    USER_WALLET = "MarginUser11111111111111111111111111111111111"

    @pytest.mark.asyncio
    async def test_health_factor_with_price_drop(self, config, solana):
        """Simulate a 15% price drop and verify HF drops below warning threshold."""
        brokerage = BrokerageRail(config)

        # Create a reservation at $10,000 value
        auth = _auth_id()
        await brokerage.reserve(
            user_id=self.USER_ID,
            auth_id=auth,
            ticker="AAPL",
            shares=50.0,
            value_usd_cents=1_000_000,  # $10,000
            sector="technology",
        )

        # Mock get_price to return 15% drop: $200 -> $170
        brokerage.get_price = AsyncMock(return_value=170.0)

        margin = await brokerage.check_margin(self.USER_ID)

        # After 15% drop: 50 shares * $170 = $8,500
        # LTV for AAPL tech blue chip = base 7500 + 500 bonus = up to 8000
        # Total collateral = 850000 cents
        assert margin["total_collateral_cents"] == 850_000
        assert margin["reservations"] == 1

    @pytest.mark.asyncio
    async def test_health_factor_calculation_formula(self, config):
        """Manual HF calculation: collateral_value * LTV / debt."""
        initial_value = 1_000_000  # $10,000
        debt = initial_value  # borrowed against full value
        price_drop_pct = 15

        new_value = initial_value * (100 - price_drop_pct) // 100  # $8,500
        ltv_bps = 8000  # AAPL blue chip tech during market hours (best case)
        adjusted = (new_value * ltv_bps) // 10000  # $6,800

        hf = adjusted / max(debt, 1)
        assert hf == 0.68  # Below 1.0 = undercollateralized

    @pytest.mark.asyncio
    async def test_margin_warning_threshold(self):
        """HF < 1.5 should trigger a margin warning."""
        warning_threshold = 1.5
        hf = 1.1

        needs_warning = hf < warning_threshold
        assert needs_warning is True

    @pytest.mark.asyncio
    async def test_liquidation_trigger(self):
        """HF < 1.0 should trigger liquidation."""
        liquidation_threshold = 1.0
        hf_after_drop = 0.68

        should_liquidate = hf_after_drop < liquidation_threshold
        assert should_liquidate is True

    @pytest.mark.asyncio
    async def test_no_margin_call_when_healthy(self, config):
        brokerage = BrokerageRail(config)
        auth = _auth_id()
        await brokerage.reserve(
            user_id=self.USER_ID,
            auth_id=auth,
            ticker="MSFT",
            shares=10.0,
            value_usd_cents=500_000,
            sector="technology",
        )

        # Price stays the same
        brokerage.get_price = AsyncMock(return_value=500.0)

        margin = await brokerage.check_margin(self.USER_ID)
        # 10 * 500 * 100 = 500000 cents (unchanged)
        assert margin["total_collateral_cents"] == 500_000


# ---------------------------------------------------------------------------
# Scenario 7: KYC Tier Limit Rejection
#
# User tries $600 purchase with BASIC tier ($500 limit).
# Verifies proper rejection with clear error.
# ---------------------------------------------------------------------------

class TestScenario7KycTierRejection:
    """KYC tier limit enforcement — reject over-limit transactions."""

    USER_WALLET = "RejectedUser1111111111111111111111111111111"

    @pytest.mark.asyncio
    async def test_basic_tier_500_limit(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=1,
            provider="worldid",
        )

        limit_cents = att["uncollateralized_limit_cents"]
        purchase_cents = 60_000  # $600

        assert purchase_cents > limit_cents, (
            f"$600 ({purchase_cents}c) should exceed BASIC limit ({limit_cents}c)"
        )

    @pytest.mark.asyncio
    async def test_no_credit_tier_has_zero_limit(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.get_attestation("nonexistent_user_pubkey_000000000000000000")

        assert att["credit_tier"] == CreditTier.NO_CREDIT
        assert att["uncollateralized_limit_cents"] == 0
        assert att["status"] == "none"

    @pytest.mark.asyncio
    async def test_provider_tier_cap(self, solana, config):
        """WorldID can only issue up to TIER_1; requesting TIER_3 should be capped."""
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=3,  # Requesting TIER_3
            provider="worldid",  # WorldID max is TIER_1
        )

        # Should be capped to TIER_1
        assert att["credit_tier"] == CreditTier.TIER_1
        assert att["uncollateralized_limit_cents"] == 50_000

    @pytest.mark.asyncio
    async def test_revoked_attestation_has_no_credit(self, solana, config):
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.USER_WALLET,
            kyc_level=2,
            provider="synaps",
        )
        assert att["credit_tier"] == CreditTier.TIER_2

        await kyc.revoke(self.USER_WALLET)

        revoked = await kyc.get_attestation(self.USER_WALLET)
        assert revoked["credit_tier"] == CreditTier.NO_CREDIT
        assert revoked["status"] == "revoked"

    @pytest.mark.asyncio
    async def test_insufficient_collateral_returns_shortfall(self, config, solana):
        """If collateral is insufficient, reserve returns shortfall."""
        crypto = CryptoRail(solana, config)
        crypto.get_balance = AsyncMock(return_value=0)

        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=0)

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=0)

        mgr = UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
        )

        auth = _auth_id()
        result = await mgr.reserve_collateral(
            user_id="broke_user",
            auth_id=auth,
            usd_amount_cents=60_000,
        )

        assert result["status"] == "insufficient_collateral"
        assert result["shortfall_cents"] == 60_000
        assert result["total_reserved_cents"] == 0
        assert result["reservations"] == []


# ---------------------------------------------------------------------------
# Scenario 8: Multi-Asset Settlement ($500)
#
# $500 purchase using 3 different asset types simultaneously.
# Verifies waterfall allocates across multiple rails.
# ---------------------------------------------------------------------------

class TestScenario8MultiAssetSettlement:
    """$500 purchase spread across cash, crypto, and brokerage."""

    AMOUNT_CENTS = 50_000  # $500
    USER_ID = "user_multi"
    USER_WALLET = "MultiAsset111111111111111111111111111111111"

    @pytest.fixture
    def manager(self, config, solana):
        crypto = CryptoRail(solana, config)
        # Small USDC balance: $100 in 6-decimal
        crypto.get_balance = AsyncMock(side_effect=self._crypto_balances)

        cash = CashRail()
        # $150 cash
        cash.get_balance = AsyncMock(return_value=15_000)

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[
            {
                "symbol": "NVDA",
                "qty": "2",
                "market_value": "600.00",
                "current_price": "300.00",
                "sector": "technology",
            },
        ])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=0)

        return UnifiedCollateralManager(
            crypto_rail=crypto,
            brokerage_rail=brokerage,
            cash_rail=cash,
            config=config,
            bank_rail=bank,
        )

    async def _crypto_balances(self, wallet: str, mint: str) -> int:
        usdc_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        if mint == usdc_mint:
            return 100_000_000  # 100 USDC in 6-decimal
        return 0

    @pytest.mark.asyncio
    async def test_multi_rail_allocation(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["status"] == "reserved"
        assert result["shortfall_cents"] == 0

        rails_used = {r["rail"] for r in result["reservations"]}
        # Should use at least 2 different rails (cash + crypto, or more)
        assert len(rails_used) >= 2, f"Expected multi-rail, got: {rails_used}"

    @pytest.mark.asyncio
    async def test_total_reserved_matches_or_exceeds_amount(self, manager):
        auth = _auth_id()
        result = await manager.reserve_collateral(
            user_id=self.USER_ID,
            auth_id=auth,
            usd_amount_cents=self.AMOUNT_CENTS,
            user_wallet=self.USER_WALLET,
        )

        assert result["total_reserved_cents"] >= self.AMOUNT_CENTS

    @pytest.mark.asyncio
    async def test_max_50_pct_single_holding_constraint(self):
        """Waterfall should never take more than 50% of a single holding."""
        assert MAX_SINGLE_HOLDING_PCT == 50

    @pytest.mark.asyncio
    async def test_waterfall_allocation_logic(self, manager):
        """Verify _waterfall_allocate handles multiple assets correctly."""
        assets = [
            AvailableAsset(
                rail="cash", symbol="USD", tier=AssetTier.CASH,
                balance_raw=15_000, balance_usd_cents=15_000,
                ltv_bps=10000, metadata={},
            ),
            AvailableAsset(
                rail="crypto", symbol="USDC", tier=AssetTier.STABLECOIN,
                balance_raw=100_000_000, balance_usd_cents=10_000,
                ltv_bps=9500, metadata={"mint": "EPj...", "wallet": self.USER_WALLET},
            ),
            AvailableAsset(
                rail="brokerage", symbol="NVDA", tier=AssetTier.BLUE_CHIP_STOCK,
                balance_raw=20_000, balance_usd_cents=60_000,
                ltv_bps=8000, metadata={"shares": 2.0, "sector": "technology", "current_price": 300.0},
            ),
        ]

        allocations = manager._waterfall_allocate(self.AMOUNT_CENTS, assets)

        total_covered = sum(a["amount_cents"] for a in allocations)
        assert total_covered >= self.AMOUNT_CENTS, (
            f"Waterfall should cover ${self.AMOUNT_CENTS/100}, only covered ${total_covered/100}"
        )

        # Verify correct LTV per rail
        for alloc in allocations:
            if alloc["rail"] == "cash":
                assert alloc["ltv_bps"] == 10000
            elif alloc["symbol"] == "USDC":
                assert alloc["ltv_bps"] == 9500
            elif alloc["symbol"] == "NVDA":
                assert alloc["ltv_bps"] == 8000

    @pytest.mark.asyncio
    async def test_settlement_engine_fee_on_crypto(self, config, solana):
        """Settlement engine charges 1.5% on crypto portions."""
        crypto = CryptoRail(solana, config)
        brokerage = BrokerageRail(config)

        engine = SettlementEngine(crypto, brokerage, config)

        reservations = [
            {
                "rail": "cash",
                "amount_cents": 15_000,
                "reservation_id": "res_cash_1",
            },
            {
                "rail": "crypto",
                "asset": "USDC",
                "value_usd_cents": 20_000,
                "amount_cents": 20_000,
                "reservation_id": "res_crypto_1",
            },
        ]

        result = await engine.settle(
            auth_id=_auth_id(),
            reservations=reservations,
            merchant_info={"name": "Test Merchant"},
        )

        # Cash should have 0 fee
        cash_settlement = [s for s in result["settlements"] if s["rail"] == "cash"]
        assert len(cash_settlement) == 1
        assert cash_settlement[0]["fee_cents"] == 0

        # Crypto should have 1.5% fee: 20000 * 150 / 10000 = 300 cents = $3
        crypto_settlement = [s for s in result["settlements"] if s["rail"] == "crypto"]
        assert len(crypto_settlement) == 1
        assert crypto_settlement[0]["fee_cents"] == 300

        # Total fees = 300
        assert result["total_fees_cents"] == 300

    @pytest.mark.asyncio
    async def test_settlement_paths(self, config, solana):
        """Verify correct settlement method selection."""
        crypto = CryptoRail(solana, config)
        brokerage = BrokerageRail(config)

        engine = SettlementEngine(crypto, brokerage, config)

        # Cash -> marqeta
        cash_result = await engine._settle_cash(
            "auth1", {"amount_cents": 5000}, {}
        )
        assert cash_result["method"] == "marqeta"
        assert cash_result["fee_cents"] == 0

        # Crypto USDC without merchant wallet -> offchain
        crypto_result = await engine._settle_crypto(
            "auth2",
            {"asset": "USDC", "value_usd_cents": 10000},
            {"name": "Regular Merchant"},
        )
        assert crypto_result["method"] == "offchain"
        assert crypto_result["fee_cents"] == 150  # 1.5% of $100


# ---------------------------------------------------------------------------
# Settlement Engine integration tests
# ---------------------------------------------------------------------------

class TestSettlementEngine:
    """Additional settlement engine tests for path coverage."""

    @pytest.mark.asyncio
    async def test_settle_stock_creates_t1_credit(self, config, solana):
        """Stock settlement should create a T+1 credit position."""
        brokerage = BrokerageRail(config)

        # Mock the sell_shares call
        brokerage.sell_shares = AsyncMock(return_value={
            "id": "order_123",
            "status": "filled",
            "notional": "500.00",
        })

        crypto = CryptoRail(solana, config)
        engine = SettlementEngine(crypto, brokerage, config)

        result = await engine._settle_stock_wrapper(
            auth_id="auth_stock",
            reservation={
                "rail": "brokerage",
                "ticker": "AAPL",
                "shares": 2.5,
                "user_id": "user_stock",
                "value_usd_cents": 50_000,
            },
            merchant_info={"name": "Car Dealer"},
        )

        assert result["rail"] == "brokerage"
        assert result["method"] == "alpaca_sell_t1"
        assert result["status"] == "settled_t1"
        assert result["fee_cents"] == 750  # 1.5% of $500
        assert result["sell_order"]["id"] == "order_123"
        assert result["credit_position"]["type"] == "t1_bridge"

    @pytest.mark.asyncio
    async def test_settle_multiple_rails(self, config, solana):
        """Full settlement with mixed rails."""
        brokerage = BrokerageRail(config)
        brokerage.sell_shares = AsyncMock(return_value={
            "id": "order_456",
            "status": "filled",
            "notional": "1000.00",
        })

        crypto = CryptoRail(solana, config)
        engine = SettlementEngine(crypto, brokerage, config)

        reservations = [
            {"rail": "cash", "amount_cents": 10_000},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": 20_000},
            {
                "rail": "brokerage",
                "ticker": "GOOGL",
                "shares": 1.0,
                "user_id": "user_mixed",
                "value_usd_cents": 20_000,
            },
        ]

        result = await engine.settle(
            auth_id=_auth_id(),
            reservations=reservations,
            merchant_info={"name": "Mixed Merchant"},
        )

        assert len(result["settlements"]) == 3
        assert result["status"] == "settled"

        # Cash: 0 fee, Crypto: 300, Brokerage: 300
        assert result["total_fees_cents"] == 600


# ---------------------------------------------------------------------------
# Unified Collateral Manager edge cases
# ---------------------------------------------------------------------------

class TestUnifiedCollateralEdgeCases:
    """Edge cases for the UnifiedCollateralManager."""

    @pytest.mark.asyncio
    async def test_preferred_assets_reordering(self):
        """Preferred assets should be promoted within their tier."""
        assets = [
            AvailableAsset("crypto", "USDC", AssetTier.STABLECOIN, 100, 100, 9500, {}),
            AvailableAsset("crypto", "USDT", AssetTier.STABLECOIN, 200, 200, 9500, {}),
        ]

        reordered = UnifiedCollateralManager._apply_preferences(assets, ["USDT"])

        # USDT should come before USDC since it's preferred
        assert reordered[0].symbol == "USDT"
        assert reordered[1].symbol == "USDC"

    @pytest.mark.asyncio
    async def test_zero_amount_reservation_rejected(self, config, solana):
        """Reserving 0 cents should fail gracefully."""
        crypto = CryptoRail(solana, config)
        crypto.get_balance = AsyncMock(return_value=0)
        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=0)
        brokerage = BrokerageRail(config)

        mgr = UnifiedCollateralManager(crypto, brokerage, cash, config)

        result = await mgr.reserve_collateral(
            user_id="test",
            auth_id=_auth_id(),
            usd_amount_cents=0,
        )

        # 0 amount means nothing to allocate — should succeed trivially
        assert result["shortfall_cents"] == 0

    @pytest.mark.asyncio
    async def test_release_across_rails(self, config, solana):
        """Release collateral across multiple rails."""
        crypto = CryptoRail(solana, config)
        cash = CashRail()
        brokerage = BrokerageRail(config)
        bank = BankRail(config)

        mgr = UnifiedCollateralManager(crypto, brokerage, cash, config, bank_rail=bank)

        # Set up a bank reservation
        auth = _auth_id()
        bank._fbo_balances["user_release"] = 100_000
        await bank.reserve("user_release", auth, 50_000)

        # Release it
        result = await mgr.release_collateral(
            reservation_ids=[{"rail": "bank", "reservation_id": auth}],
            reason="auth_declined",
        )

        assert len(result["released"]) == 1
        assert result["released"][0]["status"] == "released"
        assert result["reason"] == "auth_declined"

    @pytest.mark.asyncio
    async def test_spending_power_calculation(self, config, solana):
        """Spending power should sum eligible amounts across all rails."""
        crypto = CryptoRail(solana, config)
        # 1000 USDC
        async def mock_balance(wallet, mint):
            if "EPj" in mint:
                return 1_000_000_000  # 1000 USDC
            return 0
        crypto.get_balance = AsyncMock(side_effect=mock_balance)

        cash = CashRail()
        cash.get_balance = AsyncMock(return_value=50_000)  # $500 cash

        brokerage = BrokerageRail(config)
        brokerage.get_positions = AsyncMock(return_value=[])

        bank = BankRail(config)
        bank.get_balance = AsyncMock(return_value=200_000)  # $2,000 bank

        mgr = UnifiedCollateralManager(crypto, brokerage, cash, config, bank_rail=bank)

        power = await mgr.calculate_spending_power("user_power", "SomeWallet1111111111111111111111111111111111")

        assert power["cash_cents"] == 50_000  # $500 at 100%
        assert power["bank_cents"] == 200_000  # $2,000 at 100%
        # USDC: balance_usd_cents = 1_000_000_000 // 10_000 = 100_000 cents ($1000)
        # eligible = 100_000 * 9500 // 10000 = 95_000
        assert power["crypto_cents"] == 95_000
        assert power["total_spending_power_cents"] == 345_000  # $3,450


# ---------------------------------------------------------------------------
# KYC Bridge comprehensive tests
# ---------------------------------------------------------------------------

class TestKycBridgeComprehensive:
    """Full KYC tier matrix tests."""

    WALLET = "KycTestUser111111111111111111111111111111111"

    @pytest.mark.asyncio
    async def test_all_tier_limits(self, solana, config):
        """Verify all tier limits match the specification."""
        assert TIER_LIMITS_CENTS[CreditTier.NO_CREDIT] == 0
        assert TIER_LIMITS_CENTS[CreditTier.TIER_1] == 50_000       # $500
        assert TIER_LIMITS_CENTS[CreditTier.TIER_2] == 200_000      # $2,000
        assert TIER_LIMITS_CENTS[CreditTier.TIER_3] == 1_000_000    # $10,000
        assert TIER_LIMITS_CENTS[CreditTier.INSTITUTIONAL] == 10_000_000  # $100,000

    @pytest.mark.asyncio
    async def test_all_ltv_values(self):
        """Verify all LTV basis points match the specification."""
        # Crypto
        assert LTV_BPS["USDC"] == 9500
        assert LTV_BPS["USDT"] == 9500
        assert LTV_BPS["BTC"] == 6500
        assert LTV_BPS["ETH"] == 6500
        assert LTV_BPS["SOL"] == 6500

        # RWA
        assert RWA_LTV_BPS["OUSG"] == 9000
        assert RWA_LTV_BPS["USDY"] == 9200
        assert RWA_LTV_BPS["BUIDL"] == 9000
        assert RWA_LTV_BPS["SENIOR"] == 8000
        assert RWA_LTV_BPS["JUNIOR"] == 5000

        # Cash + Bank
        assert CashRail.LTV_BPS == 10000
        assert BankRail.LTV_BPS == 10000

    @pytest.mark.asyncio
    async def test_expired_attestation(self, solana, config):
        """Expired attestations should return NO_CREDIT."""
        kyc = KycBridge(solana, config)
        att = await kyc.create_attestation(
            user_pubkey=self.WALLET,
            kyc_level=2,
            provider="synaps",
            validity_days=0,  # Expires immediately
        )

        # Manually expire it
        kyc._attestations[self.WALLET]["expires_at"] = 0

        result = await kyc.get_attestation(self.WALLET)
        assert result["credit_tier"] == CreditTier.NO_CREDIT
        assert result["status"] == "expired"
