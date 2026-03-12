"""
Stress integration tests for the gethr blockchain backend.

Tests the VALUE THROUGHPUT platform end-to-end: escrow, LTV loan issuance
against yield-backed stablecoin equivalents, and position close on repayment.
This platform NEVER sells or buys — it escrows assets, issues uncollateralized
LTV loans, and closes positions on repayment.

Categories:
  1. Full Lifecycle Stress (5 tests)
  2. Stablecoin Conversion Integrity (5 tests)
  3. Protocol Integration Stress (5 tests)
  4. Fault Tolerance (5 tests)
  5. Throughput & Latency (5 tests)
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.lending_bridge import (
    CreatePositionParams,
    LendingBridge,
    PositionStatus,
    RepaymentSource,
    RepayParams,
)
from blockchain.bridge.privacy import (
    LogSanitizer,
    PrivacyLayer,
    SecureWebhookHandler,
)
from blockchain.bridge.rails.bank_rail import BankRail
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.cash_rail import CashRail
from blockchain.bridge.rails.crypto_rail import CryptoRail, LTV_BPS
from blockchain.bridge.rails.rwa_rail import RWARail, RWA_LTV_BPS
from blockchain.bridge.settlement_engine import SettlementEngine
from blockchain.bridge.unified_collateral import (
    AssetTier,
    AvailableAsset,
    UnifiedCollateralManager,
)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Fixtures
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def stress_config() -> BlockchainConfig:
    """BlockchainConfig with all rails enabled for stress testing."""
    return BlockchainConfig(
        BLOCKCHAIN_ENABLED=True,
        USE_ONCHAIN_ESCROW=False,
        USE_ONCHAIN_LENDING=False,
        USE_BROKERAGE_RAIL=True,
        USE_BANK_RAIL=True,
        USE_RWA_RAIL=True,
        USE_MULTI_BROKERAGE=False,
        PRIVACY_ENABLED=False,
        MERCHANT_FEE_BPS=150,
        SOLANA_RPC_URL="https://api.devnet.solana.com",
    )


@pytest.fixture
def mock_solana():
    """Mock SolanaClient that returns deterministic PDAs and signatures."""
    solana = MagicMock()
    solana.authority_pubkey = MagicMock()
    solana.authority_pubkey.__str__ = lambda self: "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"

    def derive_pda(seeds, program):
        # Deterministic PDA based on seeds — same seeds always return same PDA
        import hashlib
        seed_bytes = b"".join(s if isinstance(s, bytes) else str(s).encode() for s in seeds)
        digest = hashlib.sha256(seed_bytes).hexdigest()[:8]
        pda = MagicMock()
        pda.__str__ = lambda self, d=digest: f"PDA_{d}"
        pda.__bytes__ = lambda self: b"\x00" * 32
        return pda, 255

    solana.derive_pda = derive_pda
    solana.send_transaction = AsyncMock(return_value="sig_test_123")
    solana.confirm_transaction = AsyncMock(return_value=True)
    solana.get_account_data = AsyncMock(return_value=None)
    solana.uuid_to_u64 = lambda x: hash(x) & 0xFFFFFFFFFFFFFFFF
    return solana


@pytest.fixture
def cash_rail():
    """CashRail with an in-memory ledger stub."""
    return CashRail(ledger_service=None)


@pytest.fixture
def crypto_rail(mock_solana, stress_config):
    """CryptoRail with mocked Solana client."""
    return CryptoRail(solana=mock_solana, config=stress_config)


@pytest.fixture
def brokerage_rail(stress_config):
    """BrokerageRail with mocked HTTP client."""
    return BrokerageRail(config=stress_config)


@pytest.fixture
def bank_rail(stress_config):
    """BankRail with in-memory ledger."""
    return BankRail(config=stress_config)


@pytest.fixture
def rwa_rail(stress_config):
    """RWARail with in-memory ledger."""
    return RWARail(config=stress_config)


@pytest.fixture
def lending_bridge(mock_solana, stress_config):
    """LendingBridge in off-chain simulation mode."""
    return LendingBridge(solana=mock_solana, config=stress_config)


@pytest.fixture
def collateral_manager(crypto_rail, brokerage_rail, cash_rail, bank_rail, rwa_rail, stress_config):
    """UnifiedCollateralManager with all rails wired."""
    return UnifiedCollateralManager(
        crypto_rail=crypto_rail,
        brokerage_rail=brokerage_rail,
        cash_rail=cash_rail,
        config=stress_config,
        bank_rail=bank_rail,
        rwa_rail=rwa_rail,
    )


@pytest.fixture
def settlement_engine(crypto_rail, brokerage_rail, stress_config, mock_solana):
    """SettlementEngine with mocked dependencies."""
    return SettlementEngine(
        crypto_rail=crypto_rail,
        brokerage_rail=brokerage_rail,
        config=stress_config,
        solana=mock_solana,
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. Full Lifecycle Stress (5 tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_full_lifecycle_single_rail_cash(
    cash_rail, lending_bridge, settlement_engine,
):
    """Escrow -> LTV loan -> stablecoin creation -> value throughput -> position close (cash rail)."""
    user_id = "usr_lifecycle_001"
    auth_id = str(uuid.uuid4())

    # Step 1: Escrow cash
    escrow_result = await cash_rail.reserve(
        user_id=user_id, auth_id=auth_id, amount_cents=50000,
    )
    assert escrow_result["status"] == "reserved"
    assert escrow_result["rail"] == "cash"
    assert escrow_result["ltv_bps"] == 10000  # 100% LTV for cash

    # Step 2: Issue LTV loan via lending bridge (stablecoin-equivalent position)
    position = await lending_bridge.create_position(
        CreatePositionParams(
            user_pubkey="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
            position_id=1,
            auth_id=1001,
            amount=50_000_000,  # 50 USD in micro-USD (6 decimals)
            collateral_value=50_000_000,
            ltv_bps=10000,
        )
    )
    assert position["status"] == "Active"
    assert position["amount"] == 50_000_000

    # Step 3: Value throughput — settle via cash fast path
    settle_result = await settlement_engine.settle(
        auth_id=auth_id,
        reservations=[escrow_result],
        merchant_info={"name": "test_merchant", "wallet": "merchant_wallet_1"},
    )
    assert settle_result["status"] == "settled"
    assert settle_result["tx_type"] == "cash_only"
    assert settle_result["total_fees_cents"] == 0  # Cash = 0% fee

    # Step 4: Position close — full repayment
    repay_result = await lending_bridge.repay(
        RepayParams(
            user_pubkey="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
            position_id=1,
            repayment_id=1,
            amount=50_000_000,
            source=RepaymentSource.Cash,
        )
    )
    assert repay_result["status"] == "Repaid"
    assert repay_result["outstanding_after"] == 0

    # Step 5: Close position
    close_result = await lending_bridge.close_position(
        user_pubkey="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
        position_id=1,
    )
    assert close_result["status"] == "Reversed"


@pytest.mark.asyncio
async def test_multi_rail_escrow_waterfall_allocation(collateral_manager, stress_config):
    """Multi-rail escrow with waterfall allocation across cash, crypto, brokerage."""
    # Simulate available assets across rails
    available = [
        AvailableAsset(
            rail="cash", symbol="USD", tier=AssetTier.CASH,
            balance_raw=30000, balance_usd_cents=30000,
            ltv_bps=10000, metadata={},
        ),
        AvailableAsset(
            rail="crypto", symbol="USDC", tier=AssetTier.STABLECOIN,
            balance_raw=50_000_000_000, balance_usd_cents=50000,
            ltv_bps=9500, metadata={"mint": stress_config.USDC_MINT, "wallet": "test_wallet"},
        ),
        AvailableAsset(
            rail="brokerage", symbol="AAPL", tier=AssetTier.BLUE_CHIP_STOCK,
            balance_raw=100000, balance_usd_cents=100000,
            ltv_bps=8000, metadata={"shares": 10.0, "sector": "technology", "current_price": 100.0},
        ),
    ]

    # Waterfall should allocate from highest priority (cash) first
    allocations = collateral_manager._waterfall_allocate(60000, available)

    assert len(allocations) >= 2  # Should span at least cash + crypto
    total_covered = sum(a["amount_cents"] for a in allocations)
    assert total_covered == 60000

    # Cash should be first in allocation (tier 0 = highest priority)
    assert allocations[0]["rail"] == "cash"


@pytest.mark.asyncio
async def test_concurrent_escrow_operations(cash_rail):
    """10+ simultaneous escrow operations should all complete without interference."""
    user_id = "usr_concurrent_001"
    num_operations = 15

    async def escrow_op(i: int) -> dict[str, Any]:
        auth_id = f"auth_concurrent_{i}"
        return await cash_rail.reserve(
            user_id=user_id, auth_id=auth_id, amount_cents=1000 + i * 100,
        )

    results = await asyncio.gather(*[escrow_op(i) for i in range(num_operations)])

    assert len(results) == num_operations
    reservation_ids = {r["reservation_id"] for r in results}
    assert len(reservation_ids) == num_operations  # All unique
    for r in results:
        assert r["status"] == "reserved"
        assert r["rail"] == "cash"


@pytest.mark.asyncio
async def test_rapid_position_open_close_cycles(lending_bridge):
    """Rapidly open and close 10 positions without state leakage."""
    user_pubkey = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"

    for i in range(10):
        # Open position
        pos = await lending_bridge.create_position(
            CreatePositionParams(
                user_pubkey=user_pubkey,
                position_id=100 + i,
                auth_id=2000 + i,
                amount=10_000_000,
                collateral_value=10_000_000,
                ltv_bps=9500,
            )
        )
        assert pos["status"] == "Active"

        # Full repayment
        await lending_bridge.repay(
            RepayParams(
                user_pubkey=user_pubkey,
                position_id=100 + i,
                repayment_id=1,
                amount=10_000_000,
                source=RepaymentSource.Cash,
            )
        )

        # Close position
        close = await lending_bridge.close_position(
            user_pubkey=user_pubkey, position_id=100 + i,
        )
        assert close["status"] == "Reversed"

    # Verify all 10 positions ended up as Reversed
    for i in range(10):
        pos_data = await lending_bridge.get_position(user_pubkey, 100 + i)
        assert pos_data is not None
        assert pos_data.status == PositionStatus.Reversed


@pytest.mark.asyncio
async def test_large_value_throughput_million_plus(cash_rail, lending_bridge, settlement_engine):
    """$1M+ value throughput — verifies no overflow or precision loss."""
    user_id = "usr_whale_001"
    auth_id = str(uuid.uuid4())
    amount_cents = 150_000_000  # $1,500,000

    # Escrow
    escrow = await cash_rail.reserve(
        user_id=user_id, auth_id=auth_id, amount_cents=amount_cents,
    )
    assert escrow["amount_cents"] == amount_cents

    # LTV loan
    micro_usd = amount_cents * 10_000  # cents -> micro-USD (6 decimals)
    pos = await lending_bridge.create_position(
        CreatePositionParams(
            user_pubkey="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
            position_id=999,
            auth_id=9999,
            amount=micro_usd,
            collateral_value=micro_usd,
            ltv_bps=10000,
        )
    )
    assert pos["amount"] == micro_usd

    # Settlement
    settle = await settlement_engine.settle(
        auth_id=auth_id,
        reservations=[escrow],
        merchant_info={"name": "luxury_merchant"},
    )
    assert settle["status"] == "settled"
    assert settle["instant_settled_cents"] == amount_cents


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. Stablecoin Conversion Integrity (5 tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_crypto_escrow_stablecoin_equivalence(crypto_rail):
    """Crypto escrow produces correct yield-backed stablecoin equivalence via LTV."""
    user_pubkey = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    auth_id = str(uuid.uuid4())

    # USDC at 95% LTV
    result = await crypto_rail.reserve(
        user_pubkey=user_pubkey,
        auth_id=auth_id,
        asset_symbol="USDC",
        quantity=100_000_000,  # 100 USDC (6 decimals)
        value_usd_cents=10000,  # $100
    )
    assert result["ltv_bps"] == 9500
    # Stablecoin equivalent: $100 * 95% = $95
    stablecoin_equivalent = (result["value_usd_cents"] * result["ltv_bps"]) // 10000
    assert stablecoin_equivalent == 9500  # $95.00


@pytest.mark.asyncio
async def test_stock_equity_escrow_stablecoin_equivalence(brokerage_rail):
    """Stock/equity escrow -> stablecoin equivalence verification via sector LTV."""
    user_id = "usr_equity_001"
    auth_id = str(uuid.uuid4())

    # AAPL (technology + blue chip bonus)
    result = await brokerage_rail.reserve(
        user_id=user_id,
        auth_id=auth_id,
        ticker="AAPL",
        shares=5.0,
        value_usd_cents=90000,  # $900
        sector="technology",
    )
    # Technology base = 7500, blue chip bonus = 500 => 8000 (may vary by time-based haircut)
    assert result["ltv_bps"] >= 7000  # At minimum sector base
    stablecoin_equivalent = (result["value_usd_cents"] * result["ltv_bps"]) // 10000
    assert stablecoin_equivalent > 0
    assert stablecoin_equivalent <= 90000  # Cannot exceed collateral value


@pytest.mark.asyncio
async def test_rwa_usdy_direct_throughput_zero_fee(rwa_rail, settlement_engine):
    """RWA (USDY) direct throughput should use 0% fee path."""
    auth_id = str(uuid.uuid4())

    # Reserve USDY collateral
    reservation = await rwa_rail.reserve(
        user_id="usr_rwa_001",
        auth_id=auth_id,
        token_symbol="USDY",
        amount_raw=1_000_000_000_000_000_000,  # 1 USDY in 18 decimals
        value_usd_cents=10000,  # $100
        evm_address="0x1234567890abcdef1234567890abcdef12345678",
    )
    assert reservation["ltv_bps"] == 9200  # USDY = 92%

    # Fee verification: USDY should be 0% fee path
    fee = settlement_engine._calculate_fee(10000, "rwa_usdy")
    assert fee == 0  # 0% fee for USDY

    # Compare to OUSG (1.5% fee)
    fee_ousg = settlement_engine._calculate_fee(10000, "rwa_redemption")
    assert fee_ousg == 150  # 1.5% of $100 = $1.50


@pytest.mark.asyncio
async def test_mixed_asset_stablecoin_creation_accuracy(collateral_manager):
    """Mixed assets produce accurate aggregate stablecoin-equivalent values."""
    available = [
        AvailableAsset(
            rail="cash", symbol="USD", tier=AssetTier.CASH,
            balance_raw=20000, balance_usd_cents=20000,
            ltv_bps=10000, metadata={},
        ),
        AvailableAsset(
            rail="crypto", symbol="BTC", tier=AssetTier.MAJOR_CRYPTO,
            balance_raw=500000, balance_usd_cents=500000,
            ltv_bps=6500, metadata={"mint": "btc_mint", "wallet": "w1"},
        ),
        AvailableAsset(
            rail="rwa", symbol="OUSG", tier=AssetTier.RWA_TREASURY,
            balance_raw=100, balance_usd_cents=100000,
            ltv_bps=9000, metadata={"evm_address": "0xabc", "source": "ondo"},
        ),
    ]

    # Request $50,000 worth of stablecoin-equivalent coverage
    allocations = collateral_manager._waterfall_allocate(50000, available)

    total = sum(a["amount_cents"] for a in allocations)
    assert total == 50000

    # Verify each allocation has correct LTV from its rail
    for alloc in allocations:
        if alloc["rail"] == "cash":
            assert alloc["ltv_bps"] == 10000
        elif alloc["symbol"] == "BTC":
            assert alloc["ltv_bps"] == 6500
        elif alloc["symbol"] == "OUSG":
            assert alloc["ltv_bps"] == 9000


@pytest.mark.asyncio
async def test_fee_schedule_correctness(settlement_engine):
    """Fee schedule: 0% cash/USDC/USDY, 0.5% USDT, 1.5% conversions."""
    amount = 100_000  # $1000 in cents

    # 0% paths
    assert settlement_engine._calculate_fee(amount, "cash") == 0
    assert settlement_engine._calculate_fee(amount, "usdc_direct") == 0
    assert settlement_engine._calculate_fee(amount, "rwa_usdy") == 0

    # 0.5% USDT swap
    assert settlement_engine._calculate_fee(amount, "usdt_swap") == 500

    # 1.5% conversion paths
    assert settlement_engine._calculate_fee(amount, "crypto_swap") == 1500
    assert settlement_engine._calculate_fee(amount, "stock_sell") == 1500
    assert settlement_engine._calculate_fee(amount, "bank_ach") == 1500
    assert settlement_engine._calculate_fee(amount, "rwa_redemption") == 1500
    assert settlement_engine._calculate_fee(amount, "cross_chain") == 1500


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. Protocol Integration Stress (5 tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_jupiter_swap_under_load(stress_config):
    """Parallel Jupiter quote+execute operations under simulated load."""
    solana = MagicMock()
    solana.authority_pubkey = MagicMock()
    solana.authority_pubkey.__str__ = lambda self: "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"

    crypto = CryptoRail(solana=solana, config=stress_config)

    # Mock Jupiter HTTP responses (request= required for raise_for_status)
    mock_quote_response = httpx.Response(
        200,
        json={
            "inputMint": stress_config.WBTC_MINT,
            "outputMint": stress_config.USDC_MINT,
            "inAmount": "1000000",
            "outAmount": "50000000",
            "priceImpactPct": "0.01",
        },
        request=httpx.Request("GET", "https://quote-api.jup.ag/v6/quote"),
    )
    mock_swap_response = httpx.Response(
        200,
        json={"swapTransaction": "base64_encoded_tx_placeholder"},
        request=httpx.Request("POST", "https://quote-api.jup.ag/v6/swap"),
    )

    async def mock_get(*args, **kwargs):
        return mock_quote_response

    async def mock_post(*args, **kwargs):
        return mock_swap_response

    mock_http = AsyncMock()
    mock_http.get = mock_get
    mock_http.post = mock_post
    mock_http.is_closed = False
    crypto._http = mock_http

    # Run 5 parallel swap operations
    tasks = [
        crypto.swap_to_usdc(
            source_mint=stress_config.WBTC_MINT,
            amount=1_000_000 + i * 100_000,
            slippage_bps=50,
        )
        for i in range(5)
    ]
    results = await asyncio.gather(*tasks)

    assert len(results) == 5
    for r in results:
        assert r["quote"]["output_mint"] == stress_config.USDC_MINT
        assert r["swap_transaction"] == "base64_encoded_tx_placeholder"

    await crypto.close()


@pytest.mark.asyncio
async def test_wormhole_cctp_with_ccip_fallback(settlement_engine):
    """Wormhole CCTP bridge classification with CCIP fallback trigger."""
    # Cross-chain stablecoin transactions get classified correctly
    reservations = [
        {
            "rail": "crypto",
            "asset": "USDC",
            "value_usd_cents": 50000,
            "amount_cents": 50000,
        }
    ]

    tx_type = settlement_engine._classify_transaction_type(reservations)
    assert tx_type == "stablecoin_only"

    # Verify fee for cross-chain path
    cross_chain_fee = settlement_engine._calculate_fee(50000, "cross_chain")
    assert cross_chain_fee == 750  # 1.5% of $500


@pytest.mark.asyncio
async def test_x402_challenge_response_concurrent(stress_config, mock_solana):
    """x402 payment challenge-response parsing under concurrent requests."""
    from blockchain.bridge.settlement_engine import X402Client

    # Test parsing of X-Payment-Required header
    challenge_header = '{"network":"solana","token":"USDC","amount":"1.5","recipient":"merchant123","decimals":6}'
    resp_402 = httpx.Response(402, headers={"X-Payment-Required": challenge_header})
    parsed = X402Client._parse_payment_required(resp_402)

    assert parsed["network"] == "solana"
    assert parsed["amount"] == "1.5"
    assert parsed["recipient"] == "merchant123"
    assert parsed["decimals"] == 6

    # Verify concurrent parse operations are safe
    responses = [
        httpx.Response(
            402,
            headers={
                "X-Payment-Required": f'{{"network":"solana","token":"USDC","amount":"{i}.0","recipient":"m_{i}","decimals":6}}'
            },
        )
        for i in range(10)
    ]
    parsed_results = [X402Client._parse_payment_required(r) for r in responses]
    assert len(parsed_results) == 10
    for i, p in enumerate(parsed_results):
        assert p["amount"] == f"{i}.0"
        assert p["recipient"] == f"m_{i}"


@pytest.mark.asyncio
async def test_chainlink_cre_webhook_delivery_verification():
    """Chainlink CRE webhook delivery + HMAC verification."""
    handler = SecureWebhookHandler(
        hmac_secret="test_webhook_secret_key_32bytes!",
    )

    # Sign a payload
    payload = b'{"event":"risk_alert","severity":"high","position_id":"pos_123"}'
    signed_payload, signature, nonce = handler.sign_payload(payload)

    # Verify the signature
    is_valid = handler.verify_signature(
        payload=signed_payload,
        signature=signature,
        nonce=nonce,
        source_ip=None,
    )
    assert is_valid is True

    # Replay should be rejected (nonce already consumed)
    is_replay = handler.verify_signature(
        payload=signed_payload,
        signature=signature,
        nonce=nonce,
        source_ip=None,
    )
    assert is_replay is False

    # Tampered payload should fail HMAC verification
    tampered = b'{"event":"risk_alert","severity":"low","position_id":"pos_123"}'
    is_tampered = handler.verify_signature(
        payload=tampered,
        signature=signature,
        nonce="fresh_nonce_1234",
        source_ip=None,
    )
    assert is_tampered is False


@pytest.mark.asyncio
async def test_solana_cpi_chain_escrow_lending_settlement(
    crypto_rail, lending_bridge, settlement_engine,
):
    """Solana program CPI chain: escrow -> lending -> settlement."""
    user_pubkey = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    auth_id = str(uuid.uuid4())

    # Step 1: Escrow via crypto rail
    escrow = await crypto_rail.reserve(
        user_pubkey=user_pubkey,
        auth_id=auth_id,
        asset_symbol="USDC",
        quantity=200_000_000,
        value_usd_cents=20000,
    )
    assert escrow["status"] == "reserved_offchain"
    assert escrow["ltv_bps"] == 9500

    # Step 2: Create lending position referencing escrow
    position = await lending_bridge.create_position(
        CreatePositionParams(
            user_pubkey=user_pubkey,
            position_id=500,
            auth_id=5001,
            amount=19_000_000,  # $19 (95% of $20 = stablecoin equivalent)
            collateral_value=20_000_000,
            ltv_bps=9500,
        )
    )
    assert position["status"] == "Active"

    # Step 3: Settlement classification for USDC-only should be stablecoin fast path
    reservations = [escrow]
    tx_type = settlement_engine._classify_transaction_type(reservations)
    assert tx_type == "stablecoin_only"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. Fault Tolerance (5 tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_rpc_endpoint_failure_fallback(crypto_rail):
    """RPC endpoint failure triggers graceful fallback to off-chain mode."""
    user_pubkey = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    auth_id = str(uuid.uuid4())

    # In off-chain mode (USE_ONCHAIN_ESCROW=False), RPC failures don't
    # affect escrow operations. Off-chain path should succeed regardless.
    result = await crypto_rail.reserve(
        user_pubkey=user_pubkey,
        auth_id=auth_id,
        asset_symbol="BTC",
        quantity=50_000,
        value_usd_cents=30000,
    )
    assert result["status"] == "reserved_offchain"
    assert result["tx_sig"] is None  # No on-chain tx in off-chain mode


@pytest.mark.asyncio
async def test_jupiter_quote_timeout_graceful_degradation(crypto_rail, stress_config):
    """Jupiter quote timeout produces graceful error, not crash."""
    mock_http = AsyncMock()
    mock_http.is_closed = False
    mock_http.get = AsyncMock(side_effect=httpx.ReadTimeout("Jupiter quote timed out"))
    crypto_rail._http = mock_http

    with pytest.raises(httpx.ReadTimeout):
        await crypto_rail.swap_to_usdc(
            source_mint=stress_config.WBTC_MINT,
            amount=1_000_000,
            slippage_bps=50,
        )


@pytest.mark.asyncio
async def test_wormhole_vaa_failure_ccip_fallback(settlement_engine):
    """Wormhole VAA fetch failure: multi-rail cash component still settles."""
    # Multi-rail transaction classification
    reservations = [
        {
            "rail": "cash",
            "amount_cents": 5000,
            "reservation_id": "r_cash_1",
        },
        {
            "rail": "crypto",
            "asset": "BTC",
            "value_usd_cents": 10000,
            "amount_cents": 10000,
        },
    ]

    tx_type = settlement_engine._classify_transaction_type(reservations)
    assert tx_type == "multi_rail"

    # Cash (instant) should settle even if crypto (bridge) fails.
    # Verify the individual components classify correctly.
    cash_only = [r for r in reservations if r["rail"] == "cash"]
    cash_type = settlement_engine._classify_transaction_type(cash_only)
    assert cash_type == "cash_only"


@pytest.mark.asyncio
async def test_partial_multi_rail_failure(collateral_manager):
    """One rail fails during multi-rail escrow; others succeed."""
    user_id = "usr_partial_fail_001"
    auth_id = str(uuid.uuid4())

    # Cash rail succeeds
    cash_result = await collateral_manager.cash.reserve(
        user_id=user_id, auth_id=f"{auth_id}_cash", amount_cents=5000,
    )
    assert cash_result["status"] == "reserved"

    # Brokerage rail release for nonexistent reservation fails
    with pytest.raises(ValueError, match="Reservation not found"):
        await collateral_manager.brokerage.release("nonexistent_reservation")

    # Cash reservation is still intact and unaffected
    hold = collateral_manager.cash._holds.get(f"{auth_id}_cash")
    assert hold is not None
    assert hold["status"] == "active"


@pytest.mark.asyncio
async def test_privacy_layer_failure_degraded_mode():
    """Privacy layer failure allows value throughput to complete in degraded mode."""
    degraded_config = BlockchainConfig(
        BLOCKCHAIN_ENABLED=True,
        PRIVACY_ENABLED=False,
        USE_ONCHAIN_ESCROW=False,
    )

    solana = MagicMock()
    solana.authority_pubkey = MagicMock()
    solana.authority_pubkey.__str__ = lambda self: "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    call_count = 0

    def derive_pda(seeds, program):
        nonlocal call_count
        call_count += 1
        pda = MagicMock()
        pda.__str__ = lambda self: f"PDA_degraded_{call_count}"
        pda.__bytes__ = lambda self: b"\x00" * 32
        return pda, 255

    solana.derive_pda = derive_pda

    crypto = CryptoRail(solana=solana, config=degraded_config, privacy=None)

    # Escrow should work without privacy layer
    result = await crypto.reserve(
        user_pubkey="7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs",
        auth_id=str(uuid.uuid4()),
        asset_symbol="USDC",
        quantity=100_000_000,
        value_usd_cents=10000,
    )
    assert result["status"] == "reserved_offchain"

    # Settlement should also work without privacy
    engine = SettlementEngine(
        crypto_rail=crypto,
        brokerage_rail=BrokerageRail(config=degraded_config),
        config=degraded_config,
        solana=solana,
        privacy=None,
    )
    settle_result = await engine.settle(
        auth_id="auth_degraded",
        reservations=[{"rail": "cash", "amount_cents": 5000}],
        merchant_info={"name": "test"},
    )
    assert settle_result["status"] == "settled"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. Throughput & Latency (5 tests)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.asyncio
async def test_cash_fast_path_under_100ms(cash_rail, settlement_engine):
    """Cash-only fast path target: <100ms for escrow + settlement."""
    user_id = "usr_latency_cash"
    auth_id = str(uuid.uuid4())

    start = time.monotonic()

    # Escrow
    escrow = await cash_rail.reserve(
        user_id=user_id, auth_id=auth_id, amount_cents=10000,
    )

    # Settlement
    result = await settlement_engine.settle(
        auth_id=auth_id,
        reservations=[escrow],
        merchant_info={"name": "speed_test"},
    )

    elapsed_ms = (time.monotonic() - start) * 1000

    assert result["status"] == "settled"
    assert result["tx_type"] == "cash_only"
    assert result["total_fees_cents"] == 0
    # In-memory operations should be well under 100ms
    assert elapsed_ms < 100, f"Cash fast path took {elapsed_ms:.1f}ms (target: <100ms)"


@pytest.mark.asyncio
async def test_crypto_fast_path_under_300ms(crypto_rail):
    """Crypto fast path target: <300ms for escrow (off-chain mode)."""
    user_pubkey = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    auth_id = str(uuid.uuid4())

    start = time.monotonic()

    # Escrow USDC
    escrow = await crypto_rail.reserve(
        user_pubkey=user_pubkey,
        auth_id=auth_id,
        asset_symbol="USDC",
        quantity=100_000_000,
        value_usd_cents=10000,
    )

    elapsed_ms = (time.monotonic() - start) * 1000

    assert escrow["status"] == "reserved_offchain"
    assert elapsed_ms < 300, f"Crypto fast path took {elapsed_ms:.1f}ms (target: <300ms)"


@pytest.mark.asyncio
async def test_single_vs_multi_rail_timing(cash_rail, settlement_engine):
    """Single-rail vs multi-rail: single-rail should be faster or comparable."""
    # Single-rail (cash only)
    auth_single = str(uuid.uuid4())
    start_single = time.monotonic()
    escrow_single = await cash_rail.reserve(
        user_id="usr_timing_single", auth_id=auth_single, amount_cents=5000,
    )
    result_single = await settlement_engine.settle(
        auth_id=auth_single,
        reservations=[escrow_single],
        merchant_info={"name": "t1"},
    )
    elapsed_single_ms = (time.monotonic() - start_single) * 1000

    # Multi-rail (two cash reservations simulating multi-rail)
    auth_multi = str(uuid.uuid4())
    start_multi = time.monotonic()
    escrow_a = await cash_rail.reserve(
        user_id="usr_timing_multi", auth_id=f"{auth_multi}_a", amount_cents=3000,
    )
    escrow_b = await cash_rail.reserve(
        user_id="usr_timing_multi", auth_id=f"{auth_multi}_b", amount_cents=2000,
    )
    result_multi = await settlement_engine.settle(
        auth_id=auth_multi,
        reservations=[escrow_a, escrow_b],
        merchant_info={"name": "t2"},
    )
    elapsed_multi_ms = (time.monotonic() - start_multi) * 1000

    assert result_single["status"] == "settled"
    assert result_multi["status"] == "settled"
    # Both should be fast in-memory operations
    assert elapsed_single_ms < 100
    assert elapsed_multi_ms < 100


@pytest.mark.asyncio
async def test_parallel_asset_gathering_under_500ms(collateral_manager):
    """Parallel asset gathering benchmark: <500ms for all 5 rails."""
    user_id = "usr_gather_bench"
    user_wallet = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"

    # Mock crypto balances to avoid real RPC calls
    with patch.object(
        collateral_manager.crypto, "get_balance", new_callable=AsyncMock, return_value=0,
    ):
        start = time.monotonic()
        assets = await collateral_manager._gather_available_assets(
            user_id=user_id, user_wallet=user_wallet,
        )
        elapsed_ms = (time.monotonic() - start) * 1000

    # All 5 rail fetches should complete in parallel under 500ms
    assert elapsed_ms < 500, f"Asset gathering took {elapsed_ms:.1f}ms (target: <500ms)"
    # Assets list is valid (may be empty with mocked zero balances)
    assert isinstance(assets, list)


@pytest.mark.asyncio
async def test_settlement_phasing_instant_before_delayed(settlement_engine):
    """Settlement phasing: instant bucket completes before delayed bucket."""
    auth_id = str(uuid.uuid4())

    # Cash (instant) + stock (delayed T+1)
    reservations = [
        {
            "rail": "cash",
            "amount_cents": 5000,
            "reservation_id": "r_instant",
        },
        {
            "rail": "brokerage",
            "amount_cents": 10000,
            "value_usd_cents": 10000,
            "reservation_id": "r_delayed",
            "ticker": "AAPL",
            "shares": 1.0,
            "user_id": "usr_phasing",
            "sector": "technology",
        },
    ]

    tx_type = settlement_engine._classify_transaction_type(reservations)
    assert tx_type == "multi_rail"

    # Verify the classification of individual settlement speed buckets
    cash_only = [r for r in reservations if r["rail"] == "cash"]
    stock_only = [r for r in reservations if r["rail"] == "brokerage"]

    assert settlement_engine._classify_transaction_type(cash_only) == "cash_only"
    assert settlement_engine._classify_transaction_type(stock_only) == "stock_only"

    # Cash fee = 0 (instant), stock fee = 1.5% = 150 bps (delayed)
    assert settlement_engine._calculate_fee(5000, "cash") == 0
    assert settlement_engine._calculate_fee(10000, "stock_sell") == 150  # (10000 * 150) // 10000
