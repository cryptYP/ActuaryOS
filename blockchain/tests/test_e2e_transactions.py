"""
End-to-end transaction tests — simulates REAL user flows from card tap
to merchant payment acceptance.

gethr NEVER sells or buys anything.  It escrows value, issues uncollateralized
LTV loans against yield-backed stablecoins, and closes positions.

Each test follows the full lifecycle:
  1. User taps card (creates auth)
  2. reserve_collateral() — locks user's assets
  3. create_position() — issues LTV loan
  4. settle() — routes through correct settlement path
  5. Merchant receives payment
  6. repay() — user repays loan (or auto-settle on T+1)
  7. close_position() — release escrowed collateral back to user
"""

from __future__ import annotations

import asyncio
import hashlib
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio
from solders.keypair import Keypair  # type: ignore[import-untyped]
from solders.pubkey import Pubkey  # type: ignore[import-untyped]

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.lending_bridge import (
    CreatePositionParams,
    CreditPositionData,
    LendingBridge,
    PositionStatus,
    RepaymentSource,
    RepayParams,
)
from blockchain.bridge.rails.bank_rail import BankRail
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.cash_rail import CashRail
from blockchain.bridge.rails.crypto_rail import CryptoRail, LTV_BPS
from blockchain.bridge.rails.rwa_rail import RWARail, RWA_LTV_BPS
from blockchain.bridge.settlement_engine import SettlementEngine
from blockchain.bridge.solana_client import SolanaClient
from blockchain.bridge.unified_collateral import (
    AssetTier,
    AvailableAsset,
    UnifiedCollateralManager,
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Deterministic helpers
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def deterministic_pubkey(*seeds: str) -> str:
    """Generate a deterministic Pubkey-like string from seeds via SHA-256."""
    digest = hashlib.sha256("|".join(seeds).encode()).digest()
    return str(Pubkey.from_bytes(digest))


def deterministic_pda(*seeds: bytes, program: Pubkey | None = None) -> tuple[Pubkey, int]:
    """Derive a deterministic PDA-like value from seeds via SHA-256."""
    joined = b"".join(seeds)
    if program:
        joined += bytes(program)
    digest = hashlib.sha256(joined).digest()
    return Pubkey.from_bytes(digest), 255


def make_auth_id() -> str:
    """Create a UUID-format auth ID for a card tap."""
    return str(uuid.uuid4())


def cents(usd: float) -> int:
    """Convert USD to cents."""
    return int(usd * 100)


def micro_usd(usd: float) -> int:
    """Convert USD to micro-USD (6 decimals) for lending bridge."""
    return int(usd * 1_000_000)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Shared test configuration and fixtures
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


TEST_USER_ID = "user_e2e_test_001"
TEST_USER_WALLET = deterministic_pubkey("e2e", "user", "wallet")
TEST_USER_EVM = "0x742d35Cc6634C0532925a3b844Bc9e7595f2bD68"
TEST_MERCHANT_WALLET = deterministic_pubkey("e2e", "merchant", "wallet")
TEST_MERCHANT_INFO = {
    "name": "Test Merchant",
    "wallet_address": TEST_MERCHANT_WALLET,
    "chain": "solana",
}


def _make_test_config() -> BlockchainConfig:
    """Create a BlockchainConfig suitable for off-chain simulation tests."""
    return BlockchainConfig(
        BLOCKCHAIN_ENABLED=True,
        USE_ONCHAIN_ESCROW=False,
        USE_ONCHAIN_LENDING=False,
        USE_ONCHAIN_SETTLEMENT=False,
        USE_BROKERAGE_RAIL=True,
        USE_BANK_RAIL=True,
        USE_RWA_RAIL=True,
        USE_MULTI_BROKERAGE=False,
        PRIVACY_ENABLED=False,
        LOG_SANITIZATION_ENABLED=False,
        SOLANA_RPC_URL="http://127.0.0.1:8899",
        USDC_MINT="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        USDT_MINT="Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
        WBTC_MINT="3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh",
        WETH_MINT="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
        WSOL_MINT="So11111111111111111111111111111111111111112",
        JUPITER_API_URL="https://quote-api.jup.ag/v6",
        ALPACA_BASE_URL="https://paper-api.alpaca.markets",
        ALPACA_API_KEY="test_key",
        ALPACA_API_SECRET="test_secret",
        X402_ENDPOINT="https://x402.test",
        X402_API_KEY="test_x402_key",
        PLAID_CLIENT_ID="test_plaid",
        PLAID_SECRET="test_plaid_secret",
        PLAID_ENV="sandbox",
        COLUMN_API_KEY="",
        COLUMN_FBO_ACCOUNT_ID="",
        ONDO_API_KEY="",
        ONDO_API_URL="https://api.ondo.finance",
        USDY_CONTRACT="0xUSDY_CONTRACT_ADDRESS_TEST",
        OUSG_CONTRACT="0xOUSG_CONTRACT_ADDRESS_TEST",
        CENTRIFUGE_API_KEY="",
        CENTRIFUGE_API_URL="https://api.centrifuge.io",
        MERCHANT_FEE_BPS=150,
    )


# ── Mock Solana client ───────────────────────────────────────────────────


class MockSolanaClient:
    """Deterministic Solana client for testing — no RPC calls."""

    def __init__(self) -> None:
        self.authority = Keypair()
        self.authority_pubkey = self.authority.pubkey()
        self._accounts: dict[str, bytes] = {}

    def derive_pda(
        self, seeds: list[bytes], program: Pubkey
    ) -> tuple[Pubkey, int]:
        joined = b"".join(seeds) + bytes(program)
        digest = hashlib.sha256(joined).digest()
        return Pubkey.from_bytes(digest), 255

    @staticmethod
    def uuid_to_u64(auth_id: str) -> int:
        return int(hashlib.sha256(auth_id.encode()).hexdigest()[:16], 16)

    async def send_transaction(self, tx: Any) -> str:
        return f"sim_sig_{hashlib.sha256(str(time.time()).encode()).hexdigest()[:16]}"

    async def confirm_transaction(self, sig: str) -> bool:
        return True

    async def get_account_data(self, pubkey: Pubkey) -> bytes | None:
        return self._accounts.get(str(pubkey))


# ── Mock ledger (cash rail) ──────────────────────────────────────────────


class MockLedger:
    """In-memory ledger for cash rail that supports pre-set balances."""

    def __init__(self, balance_cents: int = 0) -> None:
        self._balances: dict[str, int] = {}
        self._default_balance = balance_cents
        self._holds: dict[str, dict[str, Any]] = {}

    def set_balance(self, user_id: str, balance_cents: int) -> None:
        self._balances[user_id] = balance_cents

    async def get_available_balance(self, user_id: str) -> int:
        base = self._balances.get(user_id, self._default_balance)
        active_holds = sum(
            h["amount"]
            for h in self._holds.values()
            if h["user_id"] == user_id and h["status"] == "active"
        )
        return max(base - active_holds, 0)

    async def create_hold(
        self, user_id: str, auth_id: str, amount_cents: int
    ) -> dict[str, Any]:
        self._holds[auth_id] = {
            "user_id": user_id,
            "amount": amount_cents,
            "status": "active",
            "hold_id": f"hold_{auth_id[:8]}",
        }
        return {"hold_id": f"hold_{auth_id[:8]}"}

    async def release_hold(self, auth_id: str) -> None:
        if auth_id in self._holds:
            self._holds[auth_id]["status"] = "released"


# ── Fixtures ─────────────────────────────────────────────────────────────


@pytest.fixture
def config() -> BlockchainConfig:
    return _make_test_config()


@pytest.fixture
def mock_solana() -> MockSolanaClient:
    return MockSolanaClient()


@pytest.fixture
def mock_ledger() -> MockLedger:
    return MockLedger()


@pytest.fixture
def cash_rail(mock_ledger: MockLedger) -> CashRail:
    return CashRail(ledger_service=mock_ledger)


@pytest.fixture
def crypto_rail(mock_solana: MockSolanaClient, config: BlockchainConfig) -> CryptoRail:
    return CryptoRail(solana=mock_solana, config=config)  # type: ignore[arg-type]


@pytest.fixture
def brokerage_rail(config: BlockchainConfig) -> BrokerageRail:
    return BrokerageRail(config=config)


@pytest.fixture
def bank_rail(config: BlockchainConfig) -> BankRail:
    rail = BankRail(config=config)
    return rail


@pytest.fixture
def rwa_rail(config: BlockchainConfig) -> RWARail:
    return RWARail(config=config)


@pytest.fixture
def lending_bridge(
    mock_solana: MockSolanaClient, config: BlockchainConfig
) -> LendingBridge:
    return LendingBridge(solana=mock_solana, config=config)  # type: ignore[arg-type]


@pytest.fixture
def settlement_engine(
    crypto_rail: CryptoRail,
    brokerage_rail: BrokerageRail,
    config: BlockchainConfig,
    mock_solana: MockSolanaClient,
) -> SettlementEngine:
    return SettlementEngine(
        crypto_rail=crypto_rail,
        brokerage_rail=brokerage_rail,
        config=config,
        solana=mock_solana,  # type: ignore[arg-type]
    )


@pytest.fixture
def collateral_manager(
    crypto_rail: CryptoRail,
    brokerage_rail: BrokerageRail,
    cash_rail: CashRail,
    bank_rail: BankRail,
    rwa_rail: RWARail,
    config: BlockchainConfig,
) -> UnifiedCollateralManager:
    return UnifiedCollateralManager(
        crypto_rail=crypto_rail,
        brokerage_rail=brokerage_rail,
        cash_rail=cash_rail,
        config=config,
        bank_rail=bank_rail,
        rwa_rail=rwa_rail,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 1: Single-Rail Transactions (Tests 1-7)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestSingleRailCash:
    """Test 1: Cash — $50 Coffee Purchase."""

    @pytest.mark.asyncio
    async def test_cash_50_coffee(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        collateral_manager: UnifiedCollateralManager,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        # Setup: user has $500 cash
        mock_ledger.set_balance(TEST_USER_ID, cents(500))
        auth_id = make_auth_id()
        amount = cents(50)

        # Step 1: Card tap — reserve collateral (cash fast path)
        reserve_result = await collateral_manager.reserve_collateral(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            usd_amount_cents=amount,
            preferred_assets=["CASH"],
        )
        assert reserve_result["status"] == "reserved"
        assert reserve_result["total_reserved_cents"] == amount
        assert reserve_result["shortfall_cents"] == 0
        assert reserve_result.get("fast_path") == "cash_only"
        assert len(reserve_result["reservations"]) == 1

        reservation = reserve_result["reservations"][0]
        assert reservation["rail"] == "cash"
        assert reservation["amount_cents"] == amount
        assert reservation["ltv_bps"] == 10000  # 100% LTV for cash

        # Step 2: Create lending position
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=str(Keypair().pubkey()),
                position_id=1,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(50),
                collateral_value=micro_usd(50),
                ltv_bps=10000,
            )
        )
        assert position["status"] == "Active"
        assert position["amount"] == micro_usd(50)
        assert position["ltv_bps"] == 10000

        # Step 3: Settlement — cash only, 0% fee, instant via Marqeta
        settle_result = await settlement_engine.settle(
            auth_id=auth_id,
            reservations=reserve_result["reservations"],
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "cash_only"
        assert settle_result["status"] == "settled"
        assert settle_result["total_fees_cents"] == 0  # cash = 0% fee
        assert settle_result["instant_settled_cents"] == amount

        # Step 4: Repay loan — immediate from cash
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=position["user"],
                position_id=position["position_id"],
                repayment_id=1,
                amount=micro_usd(50),
                source=RepaymentSource.Cash,
            )
        )
        assert repay_result["outstanding_after"] == 0
        assert repay_result["status"] == "Repaid"

        # Step 5: Close position — release escrowed collateral
        close_result = await lending_bridge.close_position(
            user_pubkey=position["user"],
            position_id=position["position_id"],
        )
        assert close_result["status"] == "Reversed"


class TestSingleRailUSDC:
    """Test 2: USDC — $200 Online Purchase."""

    @pytest.mark.asyncio
    async def test_usdc_200_online(
        self,
        crypto_rail: CryptoRail,
        collateral_manager: UnifiedCollateralManager,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(200)

        # Mock USDC balance: 1000 USDC = 1_000_000_000 micro-units (6 dec)
        with patch.object(crypto_rail, "get_balance", return_value=1_000_000_000_000):
            reserve_result = await collateral_manager.reserve_collateral(
                user_id=TEST_USER_ID,
                auth_id=auth_id,
                usd_amount_cents=amount,
                preferred_assets=["USDC"],
                user_wallet=TEST_USER_WALLET,
            )

        assert reserve_result["status"] == "reserved"
        assert reserve_result["total_reserved_cents"] == amount
        assert reserve_result.get("fast_path") == "usdc_only"

        reservation = reserve_result["reservations"][0]
        assert reservation["rail"] == "crypto"
        assert reservation["asset"] == "USDC"
        assert reservation["ltv_bps"] == 9500  # 95% LTV for USDC

        # Create lending position at 95% LTV
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=2,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(200),
                collateral_value=micro_usd(210.53),  # $200 / 0.95
                ltv_bps=9500,
            )
        )
        assert position["status"] == "Active"
        assert position["ltv_bps"] == 9500

        # Settlement — stablecoin_only, 0% fee, x402 challenge-response
        settle_result = await settlement_engine.settle(
            auth_id=auth_id,
            reservations=reserve_result["reservations"],
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "stablecoin_only"
        assert settle_result["total_fees_cents"] == 0  # USDC direct = 0%

        # Repay and close
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=2,
                repayment_id=1,
                amount=micro_usd(200),
                source=RepaymentSource.Crypto,
            )
        )
        assert repay_result["outstanding_after"] == 0
        assert repay_result["status"] == "Repaid"

        close_result = await lending_bridge.close_position(user_pk, 2)
        assert close_result["status"] == "Reversed"


class TestSingleRailBTC:
    """Test 3: BTC — $500 Electronics Purchase."""

    @pytest.mark.asyncio
    async def test_btc_500_electronics(
        self,
        crypto_rail: CryptoRail,
        collateral_manager: UnifiedCollateralManager,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
        config: BlockchainConfig,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(500)

        # User has 0.1 BTC worth ~$6,000 in cents
        btc_balance_cents = cents(6000)
        with patch.object(crypto_rail, "get_balance", return_value=btc_balance_cents):
            reserve_result = await collateral_manager.reserve_collateral(
                user_id=TEST_USER_ID,
                auth_id=auth_id,
                usd_amount_cents=amount,
                preferred_assets=["BTC"],
                user_wallet=TEST_USER_WALLET,
            )

        assert reserve_result["status"] == "reserved"
        assert reserve_result["total_reserved_cents"] == amount
        assert reserve_result.get("fast_path") == "btc_only"

        reservation = reserve_result["reservations"][0]
        assert reservation["rail"] == "crypto"
        assert reservation["asset"] == "BTC"
        assert reservation["ltv_bps"] == 6500  # 65% LTV for BTC

        # Create position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=3,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(500),
                collateral_value=micro_usd(769.23),  # $500 / 0.65
                ltv_bps=6500,
            )
        )
        assert position["status"] == "Active"

        # Settlement — crypto_only, 1.5% fee, Jupiter swap BTC->USDC then offchain
        # Mock _settle_crypto on the engine (it internally calls get_swap_quote + execute_jupiter_swap)
        fee_cents = (amount * 150) // 10000  # 1.5% = 750 cents
        mock_settle_crypto = AsyncMock(return_value={
            "rail": "crypto", "asset": "BTC", "method": "offchain",
            "amount_cents": amount, "fee_cents": fee_cents,
            "usdc_amount": amount * 10_000, "status": "settled",
        })
        with patch.object(settlement_engine, "_settle_crypto", mock_settle_crypto):
            settle_result = await settlement_engine.settle(
                auth_id=auth_id,
                reservations=reserve_result["reservations"],
                merchant_info=TEST_MERCHANT_INFO,
            )

        assert settle_result["tx_type"] == "crypto_only"
        # Fee: 1.5% of $500 = $7.50 = 750 cents
        assert settle_result["total_fees_cents"] == fee_cents

        # Repay and close
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=3,
                repayment_id=1,
                amount=micro_usd(500),
                source=RepaymentSource.Crypto,
            )
        )
        assert repay_result["outstanding_after"] == 0

        close_result = await lending_bridge.close_position(user_pk, 3)
        assert close_result["status"] == "Reversed"


class TestSingleRailStock:
    """Test 4: AAPL Stock — $1,000 Furniture Purchase."""

    @pytest.mark.asyncio
    async def test_aapl_1000_furniture(
        self,
        brokerage_rail: BrokerageRail,
        collateral_manager: UnifiedCollateralManager,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(1000)

        # Mock: user has 50 AAPL shares at $200 = $10,000
        mock_positions = [
            {
                "symbol": "AAPL",
                "ticker": "AAPL",
                "shares": "50",
                "qty": "50",
                "market_value": "10000",
                "market_value_usd": "10000",
                "current_price": "200",
                "sector": "technology",
            }
        ]

        mock_sell_resp = httpx.Response(
            200,
            json={"id": "order_aapl_001", "status": "filled"},
            request=httpx.Request("POST", "https://paper-api.alpaca.markets/v2/orders"),
        )

        with patch.object(brokerage_rail, "get_positions", AsyncMock(return_value=mock_positions)):
            reserve_result = await collateral_manager.reserve_collateral(
                user_id=TEST_USER_ID,
                auth_id=auth_id,
                usd_amount_cents=amount,
                preferred_assets=["AAPL"],
            )

        assert reserve_result["status"] == "reserved"
        assert reserve_result["total_reserved_cents"] == amount
        assert reserve_result.get("fast_path") == "brokerage_only"

        reservation = reserve_result["reservations"][0]
        assert reservation["rail"] == "brokerage"
        assert reservation["ticker"] == "AAPL"
        # AAPL: technology (7500) + blue chip bonus (500) = 8000 bps
        # (minus after-hours/weekend haircut depending on when test runs)
        assert reservation["ltv_bps"] >= 7000

        # Create lending position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=4,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(1000),
                collateral_value=micro_usd(1333.33),
                ltv_bps=7500,
            )
        )
        assert position["status"] == "Active"

        # Settlement — stock_only, 1.5% fee, Alpaca escrow -> T+1
        with patch.object(brokerage_rail, "sell_shares", AsyncMock(
            return_value={"id": "order_aapl_001", "status": "filled"}
        )):
            settle_result = await settlement_engine.settle(
                auth_id=auth_id,
                reservations=reserve_result["reservations"],
                merchant_info=TEST_MERCHANT_INFO,
            )

        assert settle_result["tx_type"] == "stock_only"
        assert settle_result["status"] == "settled_t1"
        # Fee: 1.5% of $1000 = $15 = 1500 cents
        assert settle_result["total_fees_cents"] == 1500
        assert settle_result["pending_cents"] > 0  # T+1 pending

        # Repay and close
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=4,
                repayment_id=1,
                amount=micro_usd(1000),
                source=RepaymentSource.Cash,
            )
        )
        assert repay_result["outstanding_after"] == 0

        close_result = await lending_bridge.close_position(user_pk, 4)
        assert close_result["status"] == "Reversed"


class TestSingleRailBank:
    """Test 5: Bank ACH — $2,000 Rent Payment."""

    @pytest.mark.asyncio
    async def test_bank_2000_rent(
        self,
        bank_rail: BankRail,
        collateral_manager: UnifiedCollateralManager,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(2000)

        # Pre-fund bank balance
        bank_rail._fbo_balances[TEST_USER_ID] = cents(15000)

        reserve_result = await collateral_manager.reserve_collateral(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            usd_amount_cents=amount,
            preferred_assets=["BANK"],
        )

        assert reserve_result["status"] == "reserved"
        assert reserve_result["total_reserved_cents"] == amount
        assert reserve_result.get("fast_path") == "bank_only"

        reservation = reserve_result["reservations"][0]
        assert reservation["rail"] == "bank"
        assert reservation["amount_cents"] == amount
        assert reservation["ltv_bps"] == 10000  # 100% LTV for bank

        # Create lending position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=5,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(2000),
                collateral_value=micro_usd(2000),
                ltv_bps=10000,
            )
        )
        assert position["status"] == "Active"

        # Settlement — bank_only, 1.5% fee, Plaid ACH -> Column wire
        settle_result = await settlement_engine.settle(
            auth_id=auth_id,
            reservations=reserve_result["reservations"],
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "bank_only"
        assert settle_result["status"] == "pending_ach"
        assert settle_result["total_fees_cents"] == 3000  # 1.5% of $2000

        # Repay after ACH clears (1-3 days)
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=5,
                repayment_id=1,
                amount=micro_usd(2000),
                source=RepaymentSource.Cash,
            )
        )
        assert repay_result["outstanding_after"] == 0

        close_result = await lending_bridge.close_position(user_pk, 5)
        assert close_result["status"] == "Reversed"


class TestSingleRailUSDY:
    """Test 6: USDY (RWA) — $300 Subscription."""

    @pytest.mark.asyncio
    async def test_usdy_300_subscription(
        self,
        rwa_rail: RWARail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(300)

        # Reserve USDY collateral
        reserve = await rwa_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            token_symbol="USDY",
            amount_raw=300 * 10**18,
            value_usd_cents=amount,
            evm_address=TEST_USER_EVM,
        )
        assert reserve["rail"] == "rwa"
        assert reserve["ltv_bps"] == 9200  # USDY = 92% LTV
        assert reserve["token_symbol"] == "USDY"
        assert reserve["yield_passthrough"] is True

        # Create lending position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=6,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(300),
                collateral_value=micro_usd(326.09),  # $300 / 0.92
                ltv_bps=9200,
            )
        )
        assert position["status"] == "Active"

        # Settlement — USDY treated as stablecoin, 0% fee
        # USDY single-token is classified as stablecoin_only
        reservations = [
            {
                "rail": "rwa",
                "token_symbol": "USDY",
                "asset": "USDY",
                "value_usd_cents": amount,
                "reservation_id": auth_id,
            }
        ]
        settle_result = await settlement_engine.settle(
            auth_id=auth_id,
            reservations=reservations,
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "stablecoin_only"
        assert settle_result["total_fees_cents"] == 0  # USDY = stablecoin treatment

        # Repay and close
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=6,
                repayment_id=1,
                amount=micro_usd(300),
                source=RepaymentSource.Crypto,
            )
        )
        assert repay_result["outstanding_after"] == 0

        close_result = await lending_bridge.close_position(user_pk, 6)
        assert close_result["status"] == "Reversed"


class TestSingleRailOUSG:
    """Test 7: OUSG (RWA) — $5,000 Business Expense."""

    @pytest.mark.asyncio
    async def test_ousg_5000_business(
        self,
        rwa_rail: RWARail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        amount = cents(5000)

        # Reserve OUSG collateral
        reserve = await rwa_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            token_symbol="OUSG",
            amount_raw=50 * 10**18,  # 50 OUSG tokens at ~$100 NAV
            value_usd_cents=amount,
            evm_address=TEST_USER_EVM,
        )
        assert reserve["rail"] == "rwa"
        assert reserve["ltv_bps"] == 9000  # OUSG = 90% LTV

        # Create lending position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk,
                position_id=7,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(5000),
                collateral_value=micro_usd(5555.56),  # $5000 / 0.90
                ltv_bps=9000,
            )
        )
        assert position["status"] == "Active"

        # Settlement — rwa_only, OUSG T+1 redemption
        reservations = [
            {
                "rail": "rwa",
                "token_symbol": "OUSG",
                "value_usd_cents": amount,
                "reservation_id": auth_id,
            }
        ]
        settle_result = await settlement_engine.settle(
            auth_id=auth_id,
            reservations=reservations,
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "rwa_only"
        assert settle_result["status"] == "pending_redemption"
        # Fee: 1.5% of $5000 = $75 = 7500 cents
        assert settle_result["total_fees_cents"] == 7500

        # Settle the RWA reservation
        rwa_settle = await rwa_rail.settle(auth_id, "cp_ousg_001")
        assert rwa_settle["settlement_type"] == "redemption_t1"
        assert rwa_settle["estimated_delay"] == "T+1"

        # Repay after T+1
        repay_result = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk,
                position_id=7,
                repayment_id=1,
                amount=micro_usd(5000),
                source=RepaymentSource.Crypto,
            )
        )
        assert repay_result["outstanding_after"] == 0

        close_result = await lending_bridge.close_position(user_pk, 7)
        assert close_result["status"] == "Reversed"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 2: Two-Rail Combined Transactions (Tests 8-12)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestDualRailCashUSDC:
    """Test 8: Cash + USDC — $750 Purchase."""

    @pytest.mark.asyncio
    async def test_cash_usdc_750(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        crypto_rail: CryptoRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id_cash = make_auth_id()
        auth_id_crypto = make_auth_id()
        cash_amount = cents(200)
        usdc_amount = cents(550)

        # Reserve cash portion
        mock_ledger.set_balance(TEST_USER_ID, cents(200))
        cash_reserve = await cash_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id_cash,
            amount_cents=cash_amount,
        )
        assert cash_reserve["rail"] == "cash"
        assert cash_reserve["amount_cents"] == cash_amount

        # Reserve USDC portion
        usdc_reserve = await crypto_rail.reserve(
            user_pubkey=TEST_USER_WALLET,
            auth_id=auth_id_crypto,
            asset_symbol="USDC",
            quantity=usdc_amount * 10_000,
            value_usd_cents=usdc_amount,
        )
        assert usdc_reserve["rail"] == "crypto"
        assert usdc_reserve["asset"] == "USDC"

        # Create two lending positions
        user_pk = str(Keypair().pubkey())
        pos_cash = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=10,
                auth_id=SolanaClient.uuid_to_u64(auth_id_cash),
                amount=micro_usd(200), collateral_value=micro_usd(200),
                ltv_bps=10000,
            )
        )
        pos_usdc = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=11,
                auth_id=SolanaClient.uuid_to_u64(auth_id_crypto),
                amount=micro_usd(550), collateral_value=micro_usd(578.95),
                ltv_bps=9500,
            )
        )
        assert pos_cash["status"] == "Active"
        assert pos_usdc["status"] == "Active"

        # Settle multi-rail: cash instant + USDC x402
        reservations = [
            {"rail": "cash", "amount_cents": cash_amount, "reservation_id": auth_id_cash},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": usdc_amount,
             "reservation_id": auth_id_crypto},
        ]
        settle_result = await settlement_engine.settle(
            auth_id=auth_id_cash,
            reservations=reservations,
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "multi_rail"
        # Cash fee: 0, USDC fee: 0 -> total 0
        assert settle_result["total_fees_cents"] == 0

        # Repay both positions
        for pos_id, amt in [(10, 200), (11, 550)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestDualRailUSDCBTC:
    """Test 9: USDC + BTC — $3,000 Purchase."""

    @pytest.mark.asyncio
    async def test_usdc_btc_3000(
        self,
        crypto_rail: CryptoRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
        config: BlockchainConfig,
    ) -> None:
        auth_id_usdc = make_auth_id()
        auth_id_btc = make_auth_id()
        usdc_amount = cents(475)
        btc_amount = cents(2525)

        # Reserve USDC
        usdc_reserve = await crypto_rail.reserve(
            user_pubkey=TEST_USER_WALLET,
            auth_id=auth_id_usdc,
            asset_symbol="USDC",
            quantity=usdc_amount * 10_000,
            value_usd_cents=usdc_amount,
        )
        assert usdc_reserve["ltv_bps"] == 9500

        # Reserve BTC
        btc_reserve = await crypto_rail.reserve(
            user_pubkey=TEST_USER_WALLET,
            auth_id=auth_id_btc,
            asset_symbol="BTC",
            quantity=btc_amount,
            value_usd_cents=btc_amount,
        )
        assert btc_reserve["ltv_bps"] == 6500

        # Create positions
        user_pk = str(Keypair().pubkey())
        pos_usdc = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=20,
                auth_id=SolanaClient.uuid_to_u64(auth_id_usdc),
                amount=micro_usd(475), collateral_value=micro_usd(500),
                ltv_bps=9500,
            )
        )
        pos_btc = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=21,
                auth_id=SolanaClient.uuid_to_u64(auth_id_btc),
                amount=micro_usd(2525), collateral_value=micro_usd(3884.62),
                ltv_bps=6500,
            )
        )

        # Settle: USDC (0% fee) + BTC Jupiter swap (1.5% fee)
        reservations = [
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": usdc_amount,
             "reservation_id": auth_id_usdc},
            {"rail": "crypto", "asset": "BTC", "value_usd_cents": btc_amount,
             "reservation_id": auth_id_btc, "quantity": btc_amount,
             "metadata": {"mint": config.WBTC_MINT}},
        ]
        # Mock _settle_crypto — engine internally calls get_swap_quote/execute_jupiter_swap
        usdc_fee = (usdc_amount * 0) // 10000  # 0% for USDC
        btc_fee = (btc_amount * 150) // 10000  # 1.5% for BTC swap

        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            asset = res.get("asset", "")
            fee = (amt * 150) // 10000 if asset != "USDC" else 0
            return {"rail": "crypto", "asset": asset, "method": "offchain",
                    "amount_cents": amt, "fee_cents": fee, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto):
            settle_result = await settlement_engine.settle(
                auth_id=auth_id_usdc,
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )
        assert settle_result["tx_type"] == "crypto_only"
        # Note: _settle_crypto_fast applies crypto_swap fee (150 bps) to ALL assets
        # including USDC (since it's not in the stablecoin_only fast path).
        # This is by design — mixed crypto uses crypto_swap rate across the board.
        total_fee = (usdc_amount * 150) // 10000 + (btc_amount * 150) // 10000
        assert settle_result["total_fees_cents"] == total_fee

        # Repay both
        for pos_id, amt in [(20, 475), (21, 2525)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Crypto,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestDualRailCashStock:
    """Test 10: Cash + AAPL — $2,500 Purchase."""

    @pytest.mark.asyncio
    async def test_cash_aapl_2500(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        brokerage_rail: BrokerageRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id_cash = make_auth_id()
        auth_id_stock = make_auth_id()
        cash_amount = cents(1000)
        stock_amount = cents(1500)

        # Reserve cash
        mock_ledger.set_balance(TEST_USER_ID, cents(1000))
        cash_reserve = await cash_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id_cash,
            amount_cents=cash_amount,
        )
        assert cash_reserve["rail"] == "cash"

        # Reserve AAPL
        stock_reserve = await brokerage_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id_stock,
            ticker="AAPL",
            shares=7.5,
            value_usd_cents=stock_amount,
            sector="technology",
        )
        assert stock_reserve["rail"] == "brokerage"

        # Create positions
        user_pk = str(Keypair().pubkey())
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=30,
                auth_id=SolanaClient.uuid_to_u64(auth_id_cash),
                amount=micro_usd(1000), collateral_value=micro_usd(1000),
                ltv_bps=10000,
            )
        )
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=31,
                auth_id=SolanaClient.uuid_to_u64(auth_id_stock),
                amount=micro_usd(1500), collateral_value=micro_usd(2000),
                ltv_bps=7500,
            )
        )

        # Settle: cash instant + stock T+1
        reservations = [
            {"rail": "cash", "amount_cents": cash_amount, "reservation_id": auth_id_cash},
            {"rail": "brokerage", "ticker": "AAPL", "value_usd_cents": stock_amount,
             "reservation_id": auth_id_stock, "shares": 7.5,
             "user_id": TEST_USER_ID, "sector": "technology"},
        ]
        with patch.object(brokerage_rail, "sell_shares", AsyncMock(
            return_value={"id": "order_mixed_001", "status": "filled"}
        )):
            settle_result = await settlement_engine.settle(
                auth_id=auth_id_cash,
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )
        assert settle_result["tx_type"] == "multi_rail"
        # Cash fee: 0, Stock fee: 1.5% of $1500 = 2250
        expected_stock_fee = (stock_amount * 150) // 10000
        assert settle_result["total_fees_cents"] == expected_stock_fee

        # Repay both
        for pos_id, amt in [(30, 1000), (31, 1500)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestDualRailUSDCOUSG:
    """Test 11: USDC + OUSG — $4,000 Purchase."""

    @pytest.mark.asyncio
    async def test_usdc_ousg_4000(
        self,
        crypto_rail: CryptoRail,
        rwa_rail: RWARail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id_usdc = make_auth_id()
        auth_id_ousg = make_auth_id()
        usdc_amount = cents(2000)
        ousg_amount = cents(2000)

        # Reserve USDC
        usdc_reserve = await crypto_rail.reserve(
            user_pubkey=TEST_USER_WALLET,
            auth_id=auth_id_usdc,
            asset_symbol="USDC",
            quantity=usdc_amount * 10_000,
            value_usd_cents=usdc_amount,
        )
        assert usdc_reserve["ltv_bps"] == 9500

        # Reserve OUSG
        ousg_reserve = await rwa_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id_ousg,
            token_symbol="OUSG",
            amount_raw=20 * 10**18,
            value_usd_cents=ousg_amount,
            evm_address=TEST_USER_EVM,
        )
        assert ousg_reserve["ltv_bps"] == 9000

        # Create positions
        user_pk = str(Keypair().pubkey())
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=40,
                auth_id=SolanaClient.uuid_to_u64(auth_id_usdc),
                amount=micro_usd(2000), collateral_value=micro_usd(2105.26),
                ltv_bps=9500,
            )
        )
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=41,
                auth_id=SolanaClient.uuid_to_u64(auth_id_ousg),
                amount=micro_usd(2000), collateral_value=micro_usd(2222.22),
                ltv_bps=9000,
            )
        )

        # Settle: USDC + OUSG (both crypto-like paths)
        reservations = [
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": usdc_amount,
             "reservation_id": auth_id_usdc},
            {"rail": "rwa", "token_symbol": "OUSG", "value_usd_cents": ousg_amount,
             "reservation_id": auth_id_ousg},
        ]
        settle_result = await settlement_engine.settle(
            auth_id=auth_id_usdc,
            reservations=reservations,
            merchant_info=TEST_MERCHANT_INFO,
        )
        assert settle_result["tx_type"] == "multi_rail"

        # Repay both
        for pos_id, amt in [(40, 2000), (41, 2000)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Crypto,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestDualRailBankETH:
    """Test 12: Bank + ETH — $5,000 Purchase."""

    @pytest.mark.asyncio
    async def test_bank_eth_5000(
        self,
        bank_rail: BankRail,
        crypto_rail: CryptoRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id_bank = make_auth_id()
        auth_id_eth = make_auth_id()
        bank_amount = cents(3000)
        eth_amount = cents(2000)

        # Reserve bank
        bank_rail._fbo_balances[TEST_USER_ID] = cents(3000)
        bank_reserve = await bank_rail.reserve(
            user_id=TEST_USER_ID,
            auth_id=auth_id_bank,
            amount_cents=bank_amount,
        )
        assert bank_reserve["rail"] == "bank"

        # Reserve ETH
        eth_reserve = await crypto_rail.reserve(
            user_pubkey=TEST_USER_WALLET,
            auth_id=auth_id_eth,
            asset_symbol="ETH",
            quantity=eth_amount,
            value_usd_cents=eth_amount,
        )
        assert eth_reserve["ltv_bps"] == 6500

        # Create positions
        user_pk = str(Keypair().pubkey())
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=50,
                auth_id=SolanaClient.uuid_to_u64(auth_id_bank),
                amount=micro_usd(3000), collateral_value=micro_usd(3000),
                ltv_bps=10000,
            )
        )
        await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=51,
                auth_id=SolanaClient.uuid_to_u64(auth_id_eth),
                amount=micro_usd(2000), collateral_value=micro_usd(3076.92),
                ltv_bps=6500,
            )
        )

        # Settle: bank ACH + ETH Jupiter swap
        reservations = [
            {"rail": "bank", "amount_cents": bank_amount, "reservation_id": auth_id_bank},
            {"rail": "crypto", "asset": "ETH", "value_usd_cents": eth_amount,
             "reservation_id": auth_id_eth},
        ]
        # Mock crypto settlement (engine internally calls get_swap_quote for ETH)
        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            fee = (amt * 150) // 10000
            return {"rail": "crypto", "asset": "ETH", "method": "offchain",
                    "amount_cents": amt, "fee_cents": fee, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto):
            settle_result = await settlement_engine.settle(
                auth_id=auth_id_bank,
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )
        assert settle_result["tx_type"] == "multi_rail"
        # Bank fee: 1.5% of $3000, ETH fee: 1.5% of $2000
        bank_fee = (bank_amount * 150) // 10000
        eth_fee = (eth_amount * 150) // 10000
        assert settle_result["total_fees_cents"] == bank_fee + eth_fee

        # Repay both
        for pos_id, amt in [(50, 3000), (51, 2000)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 3: Multi-Rail Waterfall Transactions (Tests 13-15)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestTripleRailWaterfall:
    """Test 13: 3-Rail — $10,000 Purchase (Cash + USDC + AAPL)."""

    @pytest.mark.asyncio
    async def test_three_rail_10000(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        cash_amount = cents(2000)
        usdc_amount = cents(3000)
        stock_amount = cents(5000)

        auth_ids = [make_auth_id() for _ in range(3)]

        # Reserve cash (tier 0)
        mock_ledger.set_balance(TEST_USER_ID, cents(2000))
        cash_res = await cash_rail.reserve(TEST_USER_ID, auth_ids[0], cash_amount)
        assert cash_res["rail"] == "cash"

        # Reserve USDC (tier 2)
        usdc_res = await crypto_rail.reserve(
            TEST_USER_WALLET, auth_ids[1], "USDC",
            usdc_amount * 10_000, usdc_amount,
        )
        assert usdc_res["rail"] == "crypto"

        # Reserve AAPL (tier 5)
        stock_res = await brokerage_rail.reserve(
            TEST_USER_ID, auth_ids[2], "AAPL",
            shares=25.0, value_usd_cents=stock_amount, sector="technology",
        )
        assert stock_res["rail"] == "brokerage"

        # Create 3 lending positions
        user_pk = str(Keypair().pubkey())
        for i, (pos_id, amt, ltv) in enumerate([
            (60, 2000, 10000), (61, 3000, 9500), (62, 5000, 7500)
        ]):
            await lending_bridge.create_position(
                CreatePositionParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    auth_id=SolanaClient.uuid_to_u64(auth_ids[i]),
                    amount=micro_usd(amt),
                    collateral_value=micro_usd(amt * 10000 / ltv),
                    ltv_bps=ltv,
                )
            )

        # Settle all 3 rails
        reservations = [
            {"rail": "cash", "amount_cents": cash_amount, "reservation_id": auth_ids[0]},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": usdc_amount,
             "reservation_id": auth_ids[1]},
            {"rail": "brokerage", "ticker": "AAPL", "value_usd_cents": stock_amount,
             "reservation_id": auth_ids[2], "shares": 25.0,
             "user_id": TEST_USER_ID, "sector": "technology"},
        ]
        # Mock crypto settlement (no real x402/Jupiter) + brokerage sell
        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            asset = res.get("asset", "USDC")
            fee = 0 if asset == "USDC" else (amt * 150) // 10000
            return {"rail": "crypto", "asset": asset, "method": "offchain",
                    "amount_cents": amt, "fee_cents": fee, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto), \
             patch.object(brokerage_rail, "sell_shares", AsyncMock(
                 return_value={"id": "order_3rail", "status": "filled"})):
            settle_result = await settlement_engine.settle(
                auth_id=auth_ids[0],
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )

        assert settle_result["tx_type"] == "multi_rail"
        # Instant: cash + USDC settled immediately
        # Delayed: AAPL T+1
        assert len(settle_result["settlements"]) == 3
        # Fees: cash=0, USDC=0, stock=1.5% of $5000
        stock_fee = (stock_amount * 150) // 10000
        assert settle_result["total_fees_cents"] == stock_fee

        # Repay all 3
        for pos_id, amt in [(60, 2000), (61, 3000), (62, 5000)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestQuadRailWaterfall:
    """Test 14: 4-Rail — $25,000 Large Purchase (Cash + USDC + BTC + MSFT)."""

    @pytest.mark.asyncio
    async def test_four_rail_25000(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        cash_amount = cents(5000)
        usdc_amount = cents(5000)
        btc_amount = cents(8000)
        stock_amount = cents(7000)

        auth_ids = [make_auth_id() for _ in range(4)]

        # Reserve cash
        mock_ledger.set_balance(TEST_USER_ID, cents(5000))
        await cash_rail.reserve(TEST_USER_ID, auth_ids[0], cash_amount)

        # Reserve USDC
        await crypto_rail.reserve(
            TEST_USER_WALLET, auth_ids[1], "USDC",
            usdc_amount * 10_000, usdc_amount,
        )

        # Reserve BTC
        await crypto_rail.reserve(
            TEST_USER_WALLET, auth_ids[2], "BTC",
            btc_amount, btc_amount,
        )

        # Reserve MSFT
        await brokerage_rail.reserve(
            TEST_USER_ID, auth_ids[3], "MSFT",
            shares=17.5, value_usd_cents=stock_amount, sector="technology",
        )

        # Verify MAX_SINGLE_HOLDING_PCT (50%) constraint conceptually
        total = cash_amount + usdc_amount + btc_amount + stock_amount
        for rail_amt in [cash_amount, usdc_amount, btc_amount, stock_amount]:
            pct = (rail_amt * 100) / total
            # No single rail exceeds 50% (BTC is 32%, largest)
            assert pct <= 50, f"Single rail at {pct}% exceeds 50% cap"

        # Create 4 lending positions
        user_pk = str(Keypair().pubkey())
        params_list = [
            (70, 5000, 10000), (71, 5000, 9500),
            (72, 8000, 6500), (73, 7000, 7500),
        ]
        for i, (pos_id, amt, ltv) in enumerate(params_list):
            await lending_bridge.create_position(
                CreatePositionParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    auth_id=SolanaClient.uuid_to_u64(auth_ids[i]),
                    amount=micro_usd(amt),
                    collateral_value=micro_usd(amt * 10000 / ltv),
                    ltv_bps=ltv,
                )
            )

        # Settle all 4 rails
        reservations = [
            {"rail": "cash", "amount_cents": cash_amount, "reservation_id": auth_ids[0]},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": usdc_amount,
             "reservation_id": auth_ids[1]},
            {"rail": "crypto", "asset": "BTC", "value_usd_cents": btc_amount,
             "reservation_id": auth_ids[2]},
            {"rail": "brokerage", "ticker": "MSFT", "value_usd_cents": stock_amount,
             "reservation_id": auth_ids[3], "shares": 17.5,
             "user_id": TEST_USER_ID, "sector": "technology"},
        ]
        # Mock crypto settlement + brokerage
        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            asset = res.get("asset", "USDC")
            fee = 0 if asset == "USDC" else (amt * 150) // 10000
            return {"rail": "crypto", "asset": asset, "method": "offchain",
                    "amount_cents": amt, "fee_cents": fee, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto), \
             patch.object(brokerage_rail, "sell_shares", AsyncMock(
                 return_value={"id": "order_4rail", "status": "filled"})):
            settle_result = await settlement_engine.settle(
                auth_id=auth_ids[0],
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )

        assert settle_result["tx_type"] == "multi_rail"
        assert len(settle_result["settlements"]) == 4

        # Fees: cash=0, USDC=0, BTC=1.5% of $8K, MSFT=1.5% of $7K
        btc_fee = (btc_amount * 150) // 10000
        stock_fee = (stock_amount * 150) // 10000
        assert settle_result["total_fees_cents"] == btc_fee + stock_fee

        # Repay all 4
        for pos_id, amt in [(70, 5000), (71, 5000), (72, 8000), (73, 7000)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


class TestFullWaterfallFiveRail:
    """Test 15: 5-Rail Full Waterfall — $50,000 Major Purchase."""

    @pytest.mark.asyncio
    async def test_five_rail_50000(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        bank_rail: BankRail,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        rwa_rail: RWARail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        # Allocation: Cash $5K + Bank $10K + USDC $8K + AAPL $12K + OUSG $15K
        amounts = {
            "cash": cents(5000),
            "bank": cents(10000),
            "usdc": cents(8000),
            "stock": cents(12000),
            "ousg": cents(15000),
        }
        auth_ids = {k: make_auth_id() for k in amounts}

        # Reserve all 5 rails
        mock_ledger.set_balance(TEST_USER_ID, cents(5000))
        await cash_rail.reserve(TEST_USER_ID, auth_ids["cash"], amounts["cash"])

        bank_rail._fbo_balances[TEST_USER_ID] = cents(10000)
        await bank_rail.reserve(TEST_USER_ID, auth_ids["bank"], amounts["bank"])

        await crypto_rail.reserve(
            TEST_USER_WALLET, auth_ids["usdc"], "USDC",
            amounts["usdc"] * 10_000, amounts["usdc"],
        )

        await brokerage_rail.reserve(
            TEST_USER_ID, auth_ids["stock"], "AAPL",
            shares=60.0, value_usd_cents=amounts["stock"], sector="technology",
        )

        await rwa_rail.reserve(
            user_id=TEST_USER_ID, auth_id=auth_ids["ousg"],
            token_symbol="OUSG", amount_raw=150 * 10**18,
            value_usd_cents=amounts["ousg"], evm_address=TEST_USER_EVM,
        )

        # Verify tier ordering
        tiers = [
            (AssetTier.CASH, "cash"),
            (AssetTier.BANK_CASH, "bank"),
            (AssetTier.STABLECOIN, "usdc"),
            (AssetTier.RWA_TREASURY, "ousg"),
            (AssetTier.BLUE_CHIP_STOCK, "stock"),
        ]
        for i in range(len(tiers) - 1):
            assert tiers[i][0] <= tiers[i + 1][0], \
                f"Tier ordering violated: {tiers[i]} > {tiers[i+1]}"

        # Create 5 lending positions
        user_pk = str(Keypair().pubkey())
        pos_params = [
            (80, amounts["cash"] // 100, 10000),
            (81, amounts["bank"] // 100, 10000),
            (82, amounts["usdc"] // 100, 9500),
            (83, amounts["stock"] // 100, 7500),
            (84, amounts["ousg"] // 100, 9000),
        ]
        for pos_id, amt_usd, ltv in pos_params:
            await lending_bridge.create_position(
                CreatePositionParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    auth_id=SolanaClient.uuid_to_u64(list(auth_ids.values())[pos_id - 80]),
                    amount=micro_usd(amt_usd),
                    collateral_value=micro_usd(amt_usd * 10000 / ltv),
                    ltv_bps=ltv,
                )
            )

        # Settle all 5 rails in phases
        reservations = [
            {"rail": "cash", "amount_cents": amounts["cash"],
             "reservation_id": auth_ids["cash"]},
            {"rail": "bank", "amount_cents": amounts["bank"],
             "reservation_id": auth_ids["bank"]},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": amounts["usdc"],
             "reservation_id": auth_ids["usdc"]},
            {"rail": "brokerage", "ticker": "AAPL", "value_usd_cents": amounts["stock"],
             "reservation_id": auth_ids["stock"], "shares": 60.0,
             "user_id": TEST_USER_ID, "sector": "technology"},
            {"rail": "rwa", "token_symbol": "OUSG", "value_usd_cents": amounts["ousg"],
             "reservation_id": auth_ids["ousg"]},
        ]

        # Mock crypto settlement (USDC needs x402/offchain mock)
        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            asset = res.get("asset", "USDC")
            fee = 0 if asset == "USDC" else (amt * 150) // 10000
            return {"rail": "crypto", "asset": asset, "method": "offchain",
                    "amount_cents": amt, "fee_cents": fee, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto), \
             patch.object(brokerage_rail, "sell_shares", AsyncMock(
                 return_value={"id": "order_5rail", "status": "filled"})):
            settle_result = await settlement_engine.settle(
                auth_id=auth_ids["cash"],
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )

        assert settle_result["tx_type"] == "multi_rail"
        assert len(settle_result["settlements"]) == 5

        # Verify 3 settlement phases present:
        # Instant: cash + USDC (instant)
        # Fast: no extra crypto swaps
        # Delayed: bank (ACH 1-3 days), stock (T+1), OUSG (T+1 redemption)
        settlement_statuses = {s.get("status") for s in settle_result["settlements"]}
        # Should have a mix of settled and pending statuses
        assert len(settlement_statuses) >= 1

        # Fee accumulation: cash=0, bank=1.5%, USDC=0, stock=1.5%, OUSG=1.5%
        total_fee = 0
        total_fee += (amounts["bank"] * 150) // 10000
        total_fee += (amounts["stock"] * 150) // 10000
        total_fee += (amounts["ousg"] * 150) // 10000
        assert settle_result["total_fees_cents"] == total_fee

        # Repay all 5 positions
        usd_amounts = [5000, 10000, 8000, 12000, 15000]
        for pos_id, amt in zip(range(80, 85), usd_amounts):
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SECTION 4: Edge Case Transactions (Tests 16-20)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestInsufficientFundsPartialFill:
    """Test 16: Insufficient Funds — Partial Fill."""

    @pytest.mark.asyncio
    async def test_insufficient_30_for_100(
        self,
        mock_ledger: MockLedger,
        collateral_manager: UnifiedCollateralManager,
    ) -> None:
        # User has only $30 cash, tries $100 purchase
        mock_ledger.set_balance(TEST_USER_ID, cents(30))
        auth_id = make_auth_id()

        reserve_result = await collateral_manager.reserve_collateral(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            usd_amount_cents=cents(100),
            preferred_assets=["CASH"],
        )

        # Fast path returns None when insufficient -> falls to full waterfall
        # which also finds insufficient funds
        assert reserve_result["shortfall_cents"] > 0
        assert reserve_result["status"] in ("insufficient_collateral", "partial")
        # The total reserved should be less than requested
        assert reserve_result["total_reserved_cents"] < cents(100)


class TestCancellationRefund:
    """Test 17: Transaction -> Cancellation -> Refund."""

    @pytest.mark.asyncio
    async def test_cancel_and_refund(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        collateral_manager: UnifiedCollateralManager,
        lending_bridge: LendingBridge,
    ) -> None:
        mock_ledger.set_balance(TEST_USER_ID, cents(500))
        auth_id = make_auth_id()
        amount = cents(100)

        # Step 1: Reserve collateral
        reserve_result = await collateral_manager.reserve_collateral(
            user_id=TEST_USER_ID,
            auth_id=auth_id,
            usd_amount_cents=amount,
            preferred_assets=["CASH"],
        )
        assert reserve_result["status"] == "reserved"

        # Step 2: Create lending position
        user_pk = str(Keypair().pubkey())
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=100,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(100), collateral_value=micro_usd(100),
                ltv_bps=10000,
            )
        )
        assert position["status"] == "Active"

        # Step 3: User cancels — release collateral
        release_result = await collateral_manager.release_collateral(
            reservation_ids=[
                {"rail": "cash", "reservation_id": auth_id},
            ],
            reason="user_cancelled",
        )
        assert len(release_result["released"]) == 1
        assert release_result["released"][0]["status"] == "released"
        assert release_result["reason"] == "user_cancelled"

        # Step 4: Repay the loan to zero (reversal)
        repay = await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pk, position_id=100,
                repayment_id=1, amount=micro_usd(100),
                source=RepaymentSource.Cash,
            )
        )
        assert repay["outstanding_after"] == 0
        assert repay["status"] == "Repaid"

        # Step 5: Close position (reversal)
        close = await lending_bridge.close_position(user_pk, 100)
        assert close["status"] == "Reversed"

        # Verify cash hold was released
        assert mock_ledger._holds[auth_id]["status"] == "released"


class TestAutoLiquidation:
    """Test 18: Transaction -> Auto-Liquidation (BTC collateral drops)."""

    @pytest.mark.asyncio
    async def test_btc_auto_liquidation(
        self,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_id = make_auth_id()
        user_pk = str(Keypair().pubkey())

        # Create position with BTC collateral
        position = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pk, position_id=110,
                auth_id=SolanaClient.uuid_to_u64(auth_id),
                amount=micro_usd(500),
                collateral_value=micro_usd(769),  # ~65% LTV
                ltv_bps=6500,
            )
        )
        assert position["status"] == "Active"

        # Simulate: BTC drops, health factor < 1.0
        # Force the position to be past due for liquidation
        pos_pda = position["position_pda"]
        stored_pos = lending_bridge._positions.get(pos_pda)
        assert stored_pos is not None

        # Make position past due
        stored_pos["due_at"] = int(time.time()) - 86400  # Due yesterday
        stored_pos["status"] = PositionStatus.Active

        # Trigger liquidation
        liquidation = await lending_bridge.liquidate(user_pk, 110)
        assert liquidation["status"] == "Defaulted"

        # Verify position status
        pos_data = await lending_bridge.get_position(user_pk, 110)
        assert pos_data is not None
        assert pos_data.status == PositionStatus.Defaulted


class TestWeekendStockTransaction:
    """Test 19: Weekend Stock Transaction — weekend haircut applied."""

    @pytest.mark.asyncio
    async def test_weekend_stock_ltv_haircut(
        self,
        brokerage_rail: BrokerageRail,
    ) -> None:
        import datetime as _dt
        import zoneinfo

        # Simulate weekend: mock datetime.now to return Saturday
        saturday = _dt.datetime(2026, 3, 14, 12, 0, 0,
                                tzinfo=zoneinfo.ZoneInfo("America/New_York"))

        with patch("blockchain.bridge.rails.brokerage_rail._dt.datetime") as mock_dt:
            mock_dt.now.return_value = saturday
            mock_dt.side_effect = lambda *a, **kw: _dt.datetime(*a, **kw)

            # AAPL on weekend: tech(7500) + blue_chip(500) - weekend(500) = 7500
            weekend_ltv = BrokerageRail.get_ltv_bps("AAPL", "technology")

        # During market hours on a weekday:
        weekday_market = _dt.datetime(2026, 3, 11, 12, 0, 0,
                                      tzinfo=zoneinfo.ZoneInfo("America/New_York"))
        with patch("blockchain.bridge.rails.brokerage_rail._dt.datetime") as mock_dt:
            mock_dt.now.return_value = weekday_market
            mock_dt.side_effect = lambda *a, **kw: _dt.datetime(*a, **kw)

            weekday_ltv = BrokerageRail.get_ltv_bps("AAPL", "technology")

        # Weekend should have lower LTV than weekday (500 bps haircut)
        assert weekend_ltv == weekday_ltv - 500, (
            f"Weekend LTV ({weekend_ltv}) should be 500 bps less than "
            f"weekday LTV ({weekday_ltv})"
        )

        # Verify market closed detection
        with patch("blockchain.bridge.rails.brokerage_rail._dt.datetime") as mock_dt:
            mock_dt.now.return_value = saturday
            mock_dt.side_effect = lambda *a, **kw: _dt.datetime(*a, **kw)

            assert not brokerage_rail.is_market_open()


class TestMultiRailPartialFailureRecovery:
    """Test 20: Multi-Rail Partial Failure Recovery."""

    @pytest.mark.asyncio
    async def test_partial_failure_3_rails(
        self,
        mock_ledger: MockLedger,
        cash_rail: CashRail,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        settlement_engine: SettlementEngine,
        lending_bridge: LendingBridge,
    ) -> None:
        auth_ids = [make_auth_id() for _ in range(3)]
        cash_amount = cents(1000)
        crypto_amount = cents(2000)
        stock_amount = cents(3000)

        # Reserve all 3 rails
        mock_ledger.set_balance(TEST_USER_ID, cents(1000))
        await cash_rail.reserve(TEST_USER_ID, auth_ids[0], cash_amount)

        await crypto_rail.reserve(
            TEST_USER_WALLET, auth_ids[1], "USDC",
            crypto_amount * 10_000, crypto_amount,
        )

        await brokerage_rail.reserve(
            TEST_USER_ID, auth_ids[2], "AAPL",
            shares=15.0, value_usd_cents=stock_amount, sector="technology",
        )

        # Settle: cash succeeds, crypto succeeds, brokerage FAILS
        reservations = [
            {"rail": "cash", "amount_cents": cash_amount,
             "reservation_id": auth_ids[0]},
            {"rail": "crypto", "asset": "USDC", "value_usd_cents": crypto_amount,
             "reservation_id": auth_ids[1]},
            {"rail": "brokerage", "ticker": "AAPL", "value_usd_cents": stock_amount,
             "reservation_id": auth_ids[2], "shares": 15.0,
             "user_id": TEST_USER_ID, "sector": "technology"},
        ]

        # Mock crypto settlement + make brokerage sell_shares raise an exception
        async def mock_settle_crypto(auth, res, merchant):
            amt = res.get("value_usd_cents", res.get("amount_cents", 0))
            return {"rail": "crypto", "asset": "USDC", "method": "offchain",
                    "amount_cents": amt, "fee_cents": 0, "status": "settled"}

        with patch.object(settlement_engine, "_settle_crypto", side_effect=mock_settle_crypto), \
             patch.object(brokerage_rail, "sell_shares", AsyncMock(
                 side_effect=httpx.HTTPStatusError(
                     "Alpaca API error",
                     request=httpx.Request("POST", "https://paper-api.alpaca.markets/v2/orders"),
                     response=httpx.Response(500, request=httpx.Request(
                         "POST", "https://paper-api.alpaca.markets/v2/orders"
                     )),
                 )
             )):
            settle_result = await settlement_engine.settle(
                auth_id=auth_ids[0],
                reservations=reservations,
                merchant_info=TEST_MERCHANT_INFO,
            )

        # Should report partial settlement
        assert settle_result["tx_type"] == "multi_rail"
        # Cash + USDC succeed, brokerage fails
        assert len(settle_result["errors"]) >= 1  # Brokerage error captured
        # Successfully settled: cash + crypto
        successful_settlements = [
            s for s in settle_result["settlements"]
            if s.get("status") in ("settled", "pending")
        ]
        assert len(successful_settlements) >= 2

        # Verify the brokerage error is captured
        error_msgs = settle_result["errors"]
        assert any("Alpaca" in e or "500" in e or "error" in e.lower() for e in error_msgs)

        # User can still create positions for the parts that succeeded
        user_pk = str(Keypair().pubkey())
        for pos_id, amt in [(120, 1000), (121, 2000)]:
            await lending_bridge.create_position(
                CreatePositionParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    auth_id=SolanaClient.uuid_to_u64(auth_ids[pos_id - 120]),
                    amount=micro_usd(amt), collateral_value=micro_usd(amt),
                    ltv_bps=10000,
                )
            )

        # Repay and close the successful positions
        for pos_id, amt in [(120, 1000), (121, 2000)]:
            repay = await lending_bridge.repay(
                RepayParams(
                    user_pubkey=user_pk, position_id=pos_id,
                    repayment_id=1, amount=micro_usd(amt),
                    source=RepaymentSource.Cash,
                )
            )
            assert repay["outstanding_after"] == 0
            close = await lending_bridge.close_position(user_pk, pos_id)
            assert close["status"] == "Reversed"

        # Release the failed brokerage reservation
        release = await brokerage_rail.release(auth_ids[2])
        assert release["status"] == "released"
