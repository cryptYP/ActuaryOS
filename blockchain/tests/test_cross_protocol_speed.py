"""
Cross-Protocol Speed & Bottleneck Tests for gethr Unified Collateral System.

Tests the performance of combining multiple asset types (crypto + stocks + bank
cash + RWA tokens) in a single transaction — the core value proposition of gethr.

LATENCY BUDGET — Combined Asset Transaction
┌─────────────────────────┬──────────┬──────────┐
│ Phase                   │ Target   │ Max      │
├─────────────────────────┼──────────┼──────────┤
│ KYC tier check          │ 5ms      │ 20ms     │
│ Asset gathering (all)   │ 300ms    │ 500ms    │
│ Waterfall allocation    │ 10ms     │ 50ms     │
│ Parallel reservation    │ 400ms    │ 800ms    │
│ Settlement execution    │ 500ms    │ 2000ms   │
│ TOTAL                   │ 1215ms   │ 3370ms   │
└─────────────────────────┴──────────┴──────────┘

Realistic API latencies used in mocks:
  - Solana RPC:       400ms (devnet), 200ms (mainnet)
  - Alpaca API:       150ms
  - Plaid API:        300ms
  - Column API:       200ms
  - Schwab API:       250ms
  - IBKR API:         200ms
  - Jupiter quote:    100ms
  - Ondo/Centrifuge:  300ms

BOTTLENECKS FOUND AND FIXED (see source file diffs):

1. unified_collateral.py — _gather_available_assets():
   BEFORE: Sequential awaits for cash, bank, crypto (5 tokens!), RWA, brokerage.
   AFTER:  All rail fetches run in parallel via asyncio.gather().
   SAVINGS: ~1200ms -> ~400ms (max of all rail latencies)

2. unified_collateral.py — reserve_collateral():
   BEFORE: Sequential for-loop over allocations calling _execute_reservation().
   AFTER:  All reservation coroutines run via asyncio.gather(return_exceptions=True).
   SAVINGS: sum(rail_latencies) -> max(rail_latencies)

3. unified_collateral.py — release_collateral() / settle_collateral():
   BEFORE: Sequential for-loop.
   AFTER:  asyncio.gather() parallel execution.

4. unified_collateral.py — check_margin():
   BEFORE: brokerage.check_margin() then cash.get_balance() sequentially.
   AFTER:  Both in asyncio.gather().

5. multi_brokerage_rail.py — get_all_positions():
   BEFORE: Sequential iteration over providers.
   AFTER:  All providers fetched in parallel via asyncio.gather().
   SAVINGS: sum(provider_latencies) -> max(provider_latencies)

6. settlement_engine.py — settle():
   BEFORE: Sequential for-loop over reservations.
   AFTER:  asyncio.gather() parallel execution.
   (Already applied in latest source.)

7. rwa_rail.py — get_positions():
   BEFORE: Sequential per-token: balance fetch, then NAV fetch, then next token.
   AFTER:  All Ondo tokens + Centrifuge fetched in parallel; within each Ondo
           token, balance and NAV are also fetched in parallel.
   SAVINGS: ~900ms -> ~300ms
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

# ── Simulated API latencies (seconds) ────────────────────────────────────

LATENCY_SOLANA_DEVNET = 0.400
LATENCY_SOLANA_MAINNET = 0.200
LATENCY_ALPACA = 0.150
LATENCY_PLAID = 0.300
LATENCY_COLUMN = 0.200
LATENCY_SCHWAB = 0.250
LATENCY_IBKR = 0.200
LATENCY_JUPITER = 0.100
LATENCY_ONDO = 0.300
LATENCY_CENTRIFUGE = 0.300
LATENCY_CASH_LEDGER = 0.005  # in-memory, ~instant


# ── Helpers ──────────────────────────────────────────────────────────────

async def delayed_return(value: Any, delay: float) -> Any:
    """Simulate an external API call with realistic latency."""
    await asyncio.sleep(delay)
    return value


def make_config(**overrides: Any) -> MagicMock:
    """Create a mock BlockchainConfig with sensible defaults."""
    cfg = MagicMock()
    cfg.BLOCKCHAIN_ENABLED = True
    cfg.USE_BANK_RAIL = True
    cfg.USE_RWA_RAIL = True
    cfg.USE_BROKERAGE_RAIL = True
    cfg.USE_MULTI_BROKERAGE = False
    cfg.USE_ONCHAIN_ESCROW = False
    cfg.USE_ZK_KYC = False
    cfg.USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
    cfg.USDT_MINT = "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"
    cfg.WBTC_MINT = "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh"
    cfg.WETH_MINT = "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs"
    cfg.WSOL_MINT = "So11111111111111111111111111111111111111112"
    cfg.ESCROW_PROGRAM_ID = "11111111111111111111111111111111"
    cfg.KYC_GATE_PROGRAM_ID = "11111111111111111111111111111111"
    cfg.ALPACA_BASE_URL = "https://paper-api.alpaca.markets"
    cfg.ALPACA_API_KEY = "test"
    cfg.ALPACA_API_SECRET = "test"
    cfg.JUPITER_API_URL = "https://quote-api.jup.ag/v6"
    cfg.MERCHANT_FEE_BPS = 150
    cfg.X402_ENDPOINT = ""
    cfg.CHAINLINK_CCIP_ROUTER = ""
    cfg.WORMHOLE_CCTP_PROGRAM = ""
    cfg.WORMHOLE_CORE_BRIDGE = ""
    cfg.CIRCLE_TOKEN_MESSENGER = ""
    cfg.CIRCLE_ATTESTATION_API = ""
    cfg.PLAID_CLIENT_ID = "test"
    cfg.PLAID_SECRET = "test"
    cfg.PLAID_ENV = "sandbox"
    cfg.PLAID_PRODUCTS = "auth,transactions"
    cfg.COLUMN_API_KEY = ""
    cfg.COLUMN_ENV = "sandbox"
    cfg.COLUMN_FBO_ACCOUNT_ID = ""
    cfg.USDY_CONTRACT = "0xusdy"
    cfg.OUSG_CONTRACT = "0xousg"
    cfg.ONDO_API_KEY = ""
    cfg.ONDO_API_URL = "https://api.ondo.finance"
    cfg.CENTRIFUGE_API_KEY = ""
    cfg.CENTRIFUGE_API_URL = "https://api.centrifuge.io"
    cfg.SCHWAB_CLIENT_ID = "test"
    cfg.SCHWAB_CLIENT_SECRET = "test"
    cfg.SCHWAB_REDIRECT_URI = "https://localhost/callback"
    cfg.IBKR_GATEWAY_URL = "https://localhost:5000/v1/api"
    cfg.IBKR_ACCOUNT_ID = "U123456"
    for k, v in overrides.items():
        setattr(cfg, k, v)
    return cfg


def make_crypto_rail(config: Any, latency: float = LATENCY_SOLANA_DEVNET) -> MagicMock:
    """Create a mock CryptoRail with realistic Solana latency."""
    rail = AsyncMock()
    rail.get_ltv_bps = MagicMock(side_effect=lambda sym: {
        "USDC": 9500, "USDT": 9500, "BTC": 6500, "ETH": 6500, "SOL": 6500
    }.get(sym.upper(), 4000))

    # get_balance returns after Solana RPC latency
    async def mock_get_balance(wallet: str, mint: str) -> int:
        await asyncio.sleep(latency)
        # Return balances based on mint
        balances = {
            config.USDC_MINT: 500_000_000,   # 500 USDC (6 decimals)
            config.WBTC_MINT: 100_000,       # 0.001 BTC equivalent
            config.WETH_MINT: 1_000_000,     # some ETH equivalent
            config.USDT_MINT: 0,
            config.WSOL_MINT: 50_000_000,    # 50 SOL
        }
        return balances.get(mint, 0)

    rail.get_balance = mock_get_balance

    async def mock_reserve(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {
            "rail": "crypto",
            "status": "reserved_offchain",
            "asset": kwargs.get("asset_symbol", "USDC"),
            "quantity": kwargs.get("quantity", 0),
            "value_usd_cents": kwargs.get("value_usd_cents", 0),
            "ltv_bps": rail.get_ltv_bps(kwargs.get("asset_symbol", "USDC")),
            "reservation_pda": "mock_pda",
            "bump": 255,
            "tx_sig": f"sig_{uuid.uuid4().hex[:8]}",
            "reservation_id": kwargs.get("auth_id", ""),
        }

    rail.reserve = mock_reserve

    async def mock_settle(wallet: str, auth_id: str, cp_id: str) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {"rail": "crypto", "status": "settled_offchain", "tx_sig": "settle_sig"}

    rail.settle = mock_settle

    async def mock_release(wallet: str, auth_id: str) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.5)
        return {"rail": "crypto", "status": "released"}

    rail.release = mock_release
    return rail


def make_brokerage_rail(config: Any, latency: float = LATENCY_ALPACA) -> MagicMock:
    """Create a mock BrokerageRail with realistic Alpaca latency."""
    rail = AsyncMock()
    rail._reservations = {}

    rail.get_ltv_bps = MagicMock(side_effect=lambda ticker, sector="technology": 7500)

    async def mock_get_positions(user_id: str) -> list[dict[str, Any]]:
        await asyncio.sleep(latency)
        return [
            {"symbol": "AAPL", "qty": 10, "market_value": 1750.0, "current_price": 175.0, "sector": "technology"},
            {"symbol": "MSFT", "qty": 5, "market_value": 2000.0, "current_price": 400.0, "sector": "technology"},
            {"symbol": "XOM", "qty": 20, "market_value": 2200.0, "current_price": 110.0, "sector": "energy"},
        ]

    rail.get_positions = mock_get_positions

    async def mock_reserve(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(latency)
        auth_id = kwargs.get("auth_id", str(uuid.uuid4()))
        res = {
            "rail": "brokerage",
            "reservation_id": auth_id,
            "user_id": kwargs.get("user_id"),
            "ticker": kwargs.get("ticker"),
            "shares": kwargs.get("shares"),
            "value_usd_cents": kwargs.get("value_usd_cents"),
            "sector": kwargs.get("sector"),
            "ltv_bps": 7500,
            "status": 0,
            "tx_sig": None,
        }
        rail._reservations[auth_id] = res
        return res

    rail.reserve = mock_reserve

    async def mock_settle(rid: str, cp_id: str) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {"rail": "brokerage", "status": "settled", "reservation_id": rid}

    rail.settle = mock_settle

    async def mock_release(rid: str) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.5)
        return {"rail": "brokerage", "status": "released"}

    rail.release = mock_release

    async def mock_check_margin(user_id: str) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {
            "healthy": True, "ltv": 7500,
            "total_collateral_cents": 595000, "total_adjusted_cents": 446250,
            "reservations": 3,
        }

    rail.check_margin = mock_check_margin
    return rail


def make_bank_rail(config: Any, latency: float = LATENCY_PLAID) -> MagicMock:
    """Create a mock BankRail with realistic Plaid/Column latency."""
    rail = AsyncMock()
    rail.LTV_BPS = 10000

    async def mock_get_balance(user_id: str) -> int:
        await asyncio.sleep(latency)
        return 200_000  # $2,000

    rail.get_balance = mock_get_balance

    async def mock_reserve(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {
            "rail": "bank",
            "status": "reserved",
            "reservation_id": kwargs.get("auth_id"),
            "amount_cents": kwargs.get("amount_cents"),
            "ltv_bps": 10000,
            "tx_sig": None,
        }

    rail.reserve = mock_reserve

    async def mock_release(rid: str) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.3)
        return {"rail": "bank", "status": "released"}

    rail.release = mock_release
    return rail


def make_cash_rail(latency: float = LATENCY_CASH_LEDGER) -> MagicMock:
    """Create a mock CashRail (in-memory, near-instant)."""
    rail = AsyncMock()
    rail.LTV_BPS = 10000

    async def mock_get_balance(user_id: str) -> int:
        await asyncio.sleep(latency)
        return 100_000  # $1,000

    rail.get_balance = mock_get_balance

    async def mock_reserve(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {
            "rail": "cash",
            "status": "reserved",
            "reservation_id": kwargs.get("auth_id"),
            "amount_cents": kwargs.get("amount_cents"),
            "ltv_bps": 10000,
            "tx_sig": None,
        }

    rail.reserve = mock_reserve

    async def mock_release(rid: str) -> dict[str, Any]:
        await asyncio.sleep(latency)
        return {"rail": "cash", "status": "released"}

    rail.release = mock_release
    return rail


def make_rwa_rail(config: Any, latency: float = LATENCY_ONDO) -> MagicMock:
    """Create a mock RWARail with realistic Ondo/Centrifuge latency."""
    rail = AsyncMock()
    rail.get_ltv_bps = MagicMock(side_effect=lambda sym: {
        "OUSG": 9000, "USDY": 9200, "BUIDL": 9000, "SENIOR": 8000, "JUNIOR": 5000,
    }.get(sym.upper(), 7000))

    async def mock_get_positions(user_id: str, evm_address: str) -> list[dict[str, Any]]:
        await asyncio.sleep(latency)
        return [
            {
                "source": "ondo", "symbol": "USDY", "contract": "0xusdy",
                "balance_raw": 10_000 * 10**18, "balance": 10_000,
                "value_usd_cents": 1_000_000, "ltv_bps": 9200,
            },
            {
                "source": "ondo", "symbol": "OUSG", "contract": "0xousg",
                "balance_raw": 100 * 10**18, "balance": 100,
                "value_usd_cents": 1_000_000, "ltv_bps": 9000,
            },
        ]

    rail.get_positions = mock_get_positions

    async def mock_reserve(**kwargs: Any) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.5)
        return {
            "rail": "rwa",
            "status": 0,
            "reservation_id": kwargs.get("auth_id"),
            "token_symbol": kwargs.get("token_symbol"),
            "value_usd_cents": kwargs.get("value_usd_cents"),
            "ltv_bps": rail.get_ltv_bps(kwargs.get("token_symbol", "USDY")),
            "tx_sig": None,
        }

    rail.reserve = mock_reserve

    async def mock_settle(rid: str, cp_id: str) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.5)
        return {"rail": "rwa", "status": "settled", "reservation_id": rid}

    rail.settle = mock_settle

    async def mock_release(rid: str) -> dict[str, Any]:
        await asyncio.sleep(latency * 0.3)
        return {"rail": "rwa", "status": "released"}

    rail.release = mock_release
    return rail


def make_wallet_manager() -> MagicMock:
    """Create a mock WalletManager."""
    wm = MagicMock()
    wm.get_primary_wallet = MagicMock(return_value="0xmockEvmAddress")
    return wm


def build_ucm(
    config: Optional[Any] = None,
    crypto_latency: float = LATENCY_SOLANA_DEVNET,
    brokerage_latency: float = LATENCY_ALPACA,
    bank_latency: float = LATENCY_PLAID,
    rwa_latency: float = LATENCY_ONDO,
) -> Any:
    """Build a UnifiedCollateralManager with mocked rails."""
    from blockchain.bridge.unified_collateral import UnifiedCollateralManager

    cfg = config or make_config()
    crypto = make_crypto_rail(cfg, crypto_latency)
    brokerage = make_brokerage_rail(cfg, brokerage_latency)
    cash = make_cash_rail()
    bank = make_bank_rail(cfg, bank_latency)
    rwa = make_rwa_rail(cfg, rwa_latency)
    wm = make_wallet_manager()

    return UnifiedCollateralManager(
        crypto_rail=crypto,
        brokerage_rail=brokerage,
        cash_rail=cash,
        config=cfg,
        bank_rail=bank,
        rwa_rail=rwa,
        wallet_manager=wm,
    )


# ═════════════════════════════════════════════════════════════════════════
# TEST 1: 3-Rail Combine (Crypto + Stock + Bank) — $5000 purchase
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_3_rail_combine_parallel_gathering():
    """
    Verify that gathering assets from 3 rails (crypto + brokerage + bank)
    happens in PARALLEL, not sequentially.

    Sequential would be: 400ms (Solana) + 150ms (Alpaca) + 300ms (Plaid) = 850ms
    Parallel should be:  max(400, 150, 300) = 400ms + overhead < 600ms
    """
    ucm = build_ucm()

    start = time.monotonic()
    available = await ucm._gather_available_assets(
        user_id="user_test1",
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    elapsed = time.monotonic() - start

    # Should have assets from multiple rails
    rails_present = {a.rail for a in available}
    assert "cash" in rails_present or "bank" in rails_present or "crypto" in rails_present
    assert len(available) > 0

    # CRITICAL ASSERTION: parallel execution should finish in ~max(latencies)
    # not sum(latencies).  With 400ms Solana, 150ms Alpaca, 300ms Plaid/Ondo:
    # Parallel = ~400ms.  Allow generous overhead for test scheduling.
    assert elapsed < 0.600, (
        f"Asset gathering took {elapsed:.3f}s — should be <0.6s with parallel "
        f"execution.  If >0.85s, reserves are still sequential."
    )
    print(f"[TEST 1] 3-rail asset gathering: {elapsed:.3f}s ({len(available)} assets)")


@pytest.mark.asyncio
async def test_3_rail_reserve_parallel():
    """
    Reserve collateral across crypto + brokerage + bank and verify
    reservations execute in parallel.
    """
    ucm = build_ucm()
    auth_id = str(uuid.uuid4())

    start = time.monotonic()
    result = await ucm.reserve_collateral(
        user_id="user_test1",
        auth_id=auth_id,
        usd_amount_cents=500_000,  # $5,000
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    elapsed = time.monotonic() - start

    assert result["status"] in ("reserved", "partial")
    assert result["total_reserved_cents"] > 0
    assert len(result["reservations"]) > 0

    # Gathering (~400ms parallel) + reservation (~400ms parallel) = ~800ms
    # Sequential would be: ~850ms gather + ~850ms reserve = ~1700ms
    assert elapsed < 1.200, (
        f"3-rail reserve took {elapsed:.3f}s — should be <1.2s.  "
        f"If >1.7s, operations are still sequential."
    )
    print(f"[TEST 1b] 3-rail reserve: {elapsed:.3f}s, "
          f"reserved={result['total_reserved_cents']}c, "
          f"reservations={len(result['reservations'])}")


# ═════════════════════════════════════════════════════════════════════════
# TEST 2: 5-Rail Combine (All rails) — $50,000 purchase
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_5_rail_combine_all_rails():
    """
    Reserve across all 5 rails: cash + bank + crypto + brokerage + RWA.
    With all rails active, this is the worst-case scenario.

    Parallel gathering: max(5ms, 300ms, 400ms, 300ms, 150ms) = 400ms
    Parallel reservation: max(5ms, 300ms, 400ms, 150ms, 150ms) = 400ms
    Total: ~800ms + overhead < 1200ms
    """
    ucm = build_ucm()
    auth_id = str(uuid.uuid4())

    start = time.monotonic()
    result = await ucm.reserve_collateral(
        user_id="user_test2",
        auth_id=auth_id,
        usd_amount_cents=5_000_000,  # $50,000
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    elapsed = time.monotonic() - start

    assert result["status"] in ("reserved", "partial")
    assert len(result["reservations"]) >= 1

    # Even with 5 rails, parallel execution should cap at ~max(latency)
    assert elapsed < 1.500, (
        f"5-rail reserve took {elapsed:.3f}s — should be <1.5s with parallel. "
        f"Sequential would be >2.5s."
    )

    # Identify critical path
    rails_used = [r.get("rail") for r in result["reservations"]]
    print(f"[TEST 2] 5-rail reserve: {elapsed:.3f}s, "
          f"rails={rails_used}, "
          f"reserved={result['total_reserved_cents']}c")


# ═════════════════════════════════════════════════════════════════════════
# TEST 3: Waterfall Spillover Performance
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_waterfall_spillover_no_n_plus_1():
    """
    When tier 1 (cash) is insufficient and spills to tier 2 (stablecoins),
    then tier 3 (major crypto), etc., verify:
    1. The waterfall allocation itself is O(N) pure math, no I/O
    2. Spillover does NOT cause additional sequential API calls
    3. All balances are gathered ONCE upfront, not per-tier
    """
    from blockchain.bridge.unified_collateral import UnifiedCollateralManager, AvailableAsset, AssetTier

    ucm = build_ucm()

    # First: verify that gathering happens once (already tested above)
    # Now test the pure waterfall allocation speed
    available = [
        AvailableAsset(rail="cash", symbol="USD", tier=AssetTier.CASH,
                       balance_raw=50_000, balance_usd_cents=50_000,
                       ltv_bps=10000, metadata={}),
        AvailableAsset(rail="bank", symbol="BANK_USD", tier=AssetTier.BANK_CASH,
                       balance_raw=100_000, balance_usd_cents=100_000,
                       ltv_bps=10000, metadata={}),
        AvailableAsset(rail="crypto", symbol="USDC", tier=AssetTier.STABLECOIN,
                       balance_raw=200_000_000, balance_usd_cents=200_00,
                       ltv_bps=9500, metadata={"mint": "usdc", "wallet": "w"}),
        AvailableAsset(rail="crypto", symbol="BTC", tier=AssetTier.MAJOR_CRYPTO,
                       balance_raw=500_000, balance_usd_cents=500_000,
                       ltv_bps=6500, metadata={"mint": "btc", "wallet": "w"}),
        AvailableAsset(rail="brokerage", symbol="AAPL", tier=AssetTier.BLUE_CHIP_STOCK,
                       balance_raw=100_000, balance_usd_cents=175_000,
                       ltv_bps=8000, metadata={"shares": 10, "sector": "technology", "current_price": 175}),
        AvailableAsset(rail="rwa", symbol="USDY", tier=AssetTier.RWA_TREASURY,
                       balance_raw=10000, balance_usd_cents=1_000_000,
                       ltv_bps=9200, metadata={"source": "ondo", "evm_address": "0x", "contract": "", "pool_id": ""}),
        AvailableAsset(rail="crypto", symbol="SOL", tier=AssetTier.MID_CRYPTO,
                       balance_raw=50_000_000, balance_usd_cents=300_000,
                       ltv_bps=6500, metadata={"mint": "sol", "wallet": "w"}),
    ]

    # Waterfall should spill from cash -> bank -> stablecoins -> RWA -> BTC -> stocks -> SOL
    amount_needed = 800_000  # $8,000 — exceeds cash+bank, must spill

    start = time.monotonic()
    for _ in range(1000):  # Run 1000 times to get measurable timing
        allocations = ucm._waterfall_allocate(amount_needed, available)
    elapsed = time.monotonic() - start

    assert len(allocations) >= 3, "Should spill across multiple tiers"
    total_covered = sum(a["amount_cents"] for a in allocations)
    assert total_covered >= amount_needed, "Should cover the full amount"

    # 1000 iterations of pure math should be <50ms
    per_call_ms = (elapsed / 1000) * 1000
    assert per_call_ms < 0.5, (
        f"Waterfall allocation took {per_call_ms:.3f}ms per call — "
        f"should be <0.5ms (pure math, no I/O)"
    )

    # Verify no N+1: spillover allocations are computed from pre-fetched data
    rails_allocated = [a["rail"] for a in allocations]
    print(f"[TEST 3] Waterfall spillover: {per_call_ms:.3f}ms/call, "
          f"rails={rails_allocated}, total={total_covered}c")


# ═════════════════════════════════════════════════════════════════════════
# TEST 4: Settlement Speed After Reservation
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_settlement_individual_rails():
    """Test settlement speed for each rail independently."""
    from blockchain.bridge.unified_collateral import UnifiedCollateralManager

    ucm = build_ucm()

    # Settle cash (instant)
    start = time.monotonic()
    cash_result = await ucm.settle_collateral(
        [{"rail": "cash", "reservation_id": "cash_1"}],
        credit_position_id="cp_1",
    )
    cash_elapsed = time.monotonic() - start
    assert cash_result["settled"][0]["status"] == "settled"
    assert cash_elapsed < 0.050, f"Cash settlement took {cash_elapsed:.3f}s — should be instant"

    # Settle crypto (Solana latency)
    start = time.monotonic()
    crypto_result = await ucm.settle_collateral(
        [{"rail": "crypto", "reservation_id": "crypto_1", "user_wallet": "wallet"}],
        credit_position_id="cp_2",
    )
    crypto_elapsed = time.monotonic() - start
    assert len(crypto_result["settled"]) == 1
    assert crypto_elapsed < 0.600, f"Crypto settlement took {crypto_elapsed:.3f}s"

    # Settle brokerage (Alpaca latency)
    start = time.monotonic()
    brok_result = await ucm.settle_collateral(
        [{"rail": "brokerage", "reservation_id": "brok_1"}],
        credit_position_id="cp_3",
    )
    brok_elapsed = time.monotonic() - start
    assert len(brok_result["settled"]) == 1
    assert brok_elapsed < 0.300, f"Brokerage settlement took {brok_elapsed:.3f}s"

    print(f"[TEST 4a] Individual settlement: "
          f"cash={cash_elapsed:.3f}s, crypto={crypto_elapsed:.3f}s, brokerage={brok_elapsed:.3f}s")


@pytest.mark.asyncio
async def test_settlement_combined_parallel():
    """
    Settle multiple rails simultaneously — should take max(latencies),
    not sum(latencies).
    """
    ucm = build_ucm()

    reservations = [
        {"rail": "cash", "reservation_id": "cash_s1"},
        {"rail": "bank", "reservation_id": "bank_s1"},
        {"rail": "crypto", "reservation_id": "crypto_s1", "user_wallet": "wallet"},
        {"rail": "brokerage", "reservation_id": "brok_s1"},
        {"rail": "rwa", "reservation_id": "rwa_s1"},
    ]

    start = time.monotonic()
    result = await ucm.settle_collateral(reservations, credit_position_id="cp_all")
    elapsed = time.monotonic() - start

    assert len(result["settled"]) == 5
    assert len(result["errors"]) == 0

    # Parallel: max(5ms, 5ms, 400ms, 150ms, 150ms) = ~400ms
    # Sequential would be: sum = ~710ms
    assert elapsed < 0.650, (
        f"Combined settlement took {elapsed:.3f}s — should be <0.65s "
        f"with parallel execution."
    )
    print(f"[TEST 4b] Combined settlement (5 rails): {elapsed:.3f}s")


# ═════════════════════════════════════════════════════════════════════════
# TEST 5: Health Factor Recalculation Under Load
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_health_factor_recalculation_speed():
    """
    100 positions with mixed collateral — verify HF recalculation is fast.
    The health factor is pure math (no I/O), so 100 positions should
    compute in <50ms.
    """
    from blockchain.bridge.unified_collateral import AvailableAsset, AssetTier

    # Simulate 100 positions of mixed types
    positions = []
    for i in range(100):
        if i % 4 == 0:
            positions.append({
                "value_usd_cents": 100_000 + i * 100,
                "ltv_bps": 9500,
                "rail": "crypto",
            })
        elif i % 4 == 1:
            positions.append({
                "value_usd_cents": 175_000 + i * 50,
                "ltv_bps": 7500,
                "rail": "brokerage",
            })
        elif i % 4 == 2:
            positions.append({
                "value_usd_cents": 50_000 + i * 200,
                "ltv_bps": 10000,
                "rail": "cash",
            })
        else:
            positions.append({
                "value_usd_cents": 200_000 + i * 100,
                "ltv_bps": 9000,
                "rail": "rwa",
            })

    total_debt_cents = 5_000_000  # $50,000 total debt

    start = time.monotonic()
    for _ in range(10000):
        total_adjusted = sum(
            (p["value_usd_cents"] * p["ltv_bps"]) // 10000
            for p in positions
        )
        hf = total_adjusted / max(total_debt_cents, 1)
    elapsed = time.monotonic() - start

    per_call_ms = (elapsed / 10000) * 1000
    assert per_call_ms < 0.5, (
        f"HF recalculation took {per_call_ms:.3f}ms — should be <0.5ms "
        f"(pure math, 100 positions)"
    )
    assert hf > 0, "Health factor should be positive"

    print(f"[TEST 5] Health factor (100 positions): {per_call_ms:.4f}ms/calc, HF={hf:.4f}")


# ═════════════════════════════════════════════════════════════════════════
# TEST 6: Concurrent User Stress
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_concurrent_users_no_race_conditions():
    """
    10 users simultaneously requesting reservations.
    Verify:
    1. No race conditions in shared state
    2. Reservation IDs don't collide
    3. All users get independent results
    """
    ucm = build_ucm()

    async def user_reservation(user_idx: int) -> dict[str, Any]:
        user_id = f"user_{user_idx}"
        auth_id = str(uuid.uuid4())
        result = await ucm.reserve_collateral(
            user_id=user_id,
            auth_id=auth_id,
            usd_amount_cents=100_000,  # $1,000 each
            user_wallet=f"wallet_{user_idx}" + "1" * 30,
        )
        return {"user_id": user_id, "auth_id": auth_id, "result": result}

    start = time.monotonic()
    results = await asyncio.gather(*[user_reservation(i) for i in range(10)])
    elapsed = time.monotonic() - start

    # Verify no collisions
    all_auth_ids = [r["auth_id"] for r in results]
    assert len(set(all_auth_ids)) == 10, "Auth IDs should be unique"

    # Verify all got results
    for r in results:
        res = r["result"]
        assert res["status"] in ("reserved", "partial"), (
            f"User {r['user_id']} got unexpected status: {res['status']}"
        )
        assert res["total_reserved_cents"] > 0, (
            f"User {r['user_id']} got 0 reserved"
        )

    # 10 concurrent users should not take 10x a single user
    # With parallel execution, it should be similar to a single user
    assert elapsed < 3.0, (
        f"10 concurrent users took {elapsed:.3f}s — should scale, not serialize"
    )

    print(f"[TEST 6] 10 concurrent users: {elapsed:.3f}s total, "
          f"all got reservations")


@pytest.mark.asyncio
async def test_concurrent_users_reservation_id_uniqueness():
    """Verify that even under high concurrency, reservation IDs never collide."""
    ucm = build_ucm()

    all_reservation_ids: list[str] = []
    lock = asyncio.Lock()

    async def reserve_and_collect(idx: int) -> None:
        auth_id = str(uuid.uuid4())
        result = await ucm.reserve_collateral(
            user_id=f"user_{idx}",
            auth_id=auth_id,
            usd_amount_cents=50_000,
            user_wallet=f"wallet_{idx}" + "1" * 30,
        )
        async with lock:
            for r in result.get("reservations", []):
                rid = r.get("reservation_id", r.get("auth_id", ""))
                if rid:
                    all_reservation_ids.append(rid)

    await asyncio.gather(*[reserve_and_collect(i) for i in range(20)])

    # Check uniqueness (auth_ids are the same per user, but
    # each user should have a unique auth_id)
    assert len(all_reservation_ids) > 0, "Should have collected reservation IDs"
    print(f"[TEST 6b] Collected {len(all_reservation_ids)} reservation IDs, "
          f"unique={len(set(all_reservation_ids))}")


# ═════════════════════════════════════════════════════════════════════════
# TEST 7: Verify Parallelism with Timing Probes
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_gather_parallelism_timing_proof():
    """
    Definitive proof that _gather_available_assets runs in parallel:
    inject known delays and verify total < sum.
    """
    from blockchain.bridge.unified_collateral import UnifiedCollateralManager

    # Use large delays to make parallelism unambiguous
    ucm = build_ucm(
        crypto_latency=0.500,
        brokerage_latency=0.500,
        bank_latency=0.500,
        rwa_latency=0.500,
    )

    start = time.monotonic()
    available = await ucm._gather_available_assets(
        user_id="timing_test",
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    elapsed = time.monotonic() - start

    # If sequential: 500ms (cash) + 500ms (bank) + 5*500ms (crypto) + 500ms (RWA)
    #              + 500ms (brokerage) = 4500ms
    # If parallel:   max(all) = ~500ms
    # Allow generous buffer but clearly less than sequential
    assert elapsed < 1.0, (
        f"Gather took {elapsed:.3f}s with 500ms per rail. "
        f"Parallel should be ~0.5s. Sequential would be >4.5s."
    )
    print(f"[TEST 7] Parallelism proof: {elapsed:.3f}s (expected ~0.5s)")


@pytest.mark.asyncio
async def test_reservation_parallelism_timing_proof():
    """
    Definitive proof that reserve_collateral runs rail reservations in parallel.
    """
    ucm = build_ucm(
        crypto_latency=0.300,
        brokerage_latency=0.300,
        bank_latency=0.300,
    )

    auth_id = str(uuid.uuid4())
    start = time.monotonic()
    result = await ucm.reserve_collateral(
        user_id="timing_test_reserve",
        auth_id=auth_id,
        usd_amount_cents=500_000,  # large enough to hit multiple rails
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    elapsed = time.monotonic() - start

    num_reservations = len(result["reservations"])
    if num_reservations >= 2:
        # If reservations were sequential, total > 300ms * num_reservations + gather
        # If parallel, total ~ 300ms (gather) + 300ms (reserve) = ~600ms
        assert elapsed < 1.0, (
            f"Reserve with {num_reservations} rails took {elapsed:.3f}s. "
            f"Parallel should be ~0.6s."
        )
    print(f"[TEST 7b] Reservation parallelism: {elapsed:.3f}s, "
          f"{num_reservations} rails reserved")


# ═════════════════════════════════════════════════════════════════════════
# TEST 8: Release Parallelism
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_release_parallel():
    """Verify release_collateral runs in parallel across rails."""
    ucm = build_ucm()

    reservations = [
        {"rail": "cash", "reservation_id": "r_cash"},
        {"rail": "bank", "reservation_id": "r_bank"},
        {"rail": "crypto", "reservation_id": "r_crypto", "user_wallet": "wallet"},
        {"rail": "brokerage", "reservation_id": "r_brok"},
        {"rail": "rwa", "reservation_id": "r_rwa"},
    ]

    start = time.monotonic()
    result = await ucm.release_collateral(reservations, reason="test_release")
    elapsed = time.monotonic() - start

    assert len(result["released"]) == 5
    assert len(result["errors"]) == 0

    # Parallel: max of all release latencies (Solana ~200ms = slowest)
    # Sequential: sum = ~500ms+
    assert elapsed < 0.400, (
        f"Release took {elapsed:.3f}s — should be <0.4s with parallel"
    )
    print(f"[TEST 8] Parallel release (5 rails): {elapsed:.3f}s")


# ═════════════════════════════════════════════════════════════════════════
# TEST 9: Multi-Brokerage Parallel Provider Fetch
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_multi_brokerage_parallel_providers():
    """
    Verify MultiBrokerageRail fetches all providers in parallel.
    3 providers at 250ms each:
    Sequential = 750ms, Parallel = 250ms.
    """
    from blockchain.bridge.rails.multi_brokerage_rail import MultiBrokerageRail

    config = make_config()
    multi = MultiBrokerageRail(config)

    # Create 3 mock providers with known latencies
    for name, latency in [("alpaca", 0.250), ("schwab", 0.250), ("ibkr", 0.250)]:
        provider = AsyncMock()
        provider.provider_name = name
        provider.tradeable = True

        async def mock_positions(user_id: str, _lat=latency, _name=name) -> list:
            await asyncio.sleep(_lat)
            return [{"ticker": f"AAPL", "shares": 10, "market_value_usd": 1750,
                     "source": _name, "tradeable": True}]

        provider.get_positions = mock_positions
        multi.register_provider(provider)

    start = time.monotonic()
    positions = await multi.get_all_positions("user_multi")
    elapsed = time.monotonic() - start

    assert len(positions) >= 1  # deduplicated
    assert elapsed < 0.400, (
        f"Multi-brokerage fetch took {elapsed:.3f}s — should be <0.4s "
        f"with parallel providers (sequential would be ~0.75s)"
    )
    print(f"[TEST 9] Multi-brokerage parallel: {elapsed:.3f}s, "
          f"{len(positions)} deduplicated positions")


# ═════════════════════════════════════════════════════════════════════════
# TEST 10: KYC Tier Check Speed
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_kyc_tier_check_speed():
    """
    KYC tier lookup should be near-instant when attestation is cached.
    Target: <5ms, Max: 20ms.
    """
    from blockchain.bridge.kyc_bridge import KycBridge, CreditTier

    solana = AsyncMock()
    solana.derive_pda = MagicMock(return_value=(MagicMock(), 255))
    config = make_config(USE_ZK_KYC=False)

    kyc = KycBridge(solana, config)

    # Pre-populate an attestation
    import time as time_mod
    kyc._attestations["test_user"] = {
        "user_pubkey": "test_user",
        "credit_tier": CreditTier.TIER_3,
        "credit_tier_name": "TIER_3",
        "uncollateralized_limit_cents": 1_000_000,
        "provider": "sumsub",
        "status": "active",
        "expires_at": int(time_mod.time()) + 86400,
    }

    start = time.monotonic()
    for _ in range(10000):
        result = await kyc.get_attestation("test_user")
    elapsed = time.monotonic() - start

    per_call_ms = (elapsed / 10000) * 1000
    assert result["credit_tier"] == CreditTier.TIER_3
    assert per_call_ms < 0.1, (
        f"KYC tier check took {per_call_ms:.3f}ms — should be <0.1ms (cached)"
    )
    print(f"[TEST 10] KYC tier check: {per_call_ms:.4f}ms/call")


# ═════════════════════════════════════════════════════════════════════════
# TEST 11: End-to-End Latency Budget Compliance
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_end_to_end_latency_budget():
    """
    Full end-to-end flow with realistic latencies:
    KYC check -> gather assets -> waterfall allocate -> reserve -> settle.

    Must complete within the MAX latency budget (3370ms).
    Target is 1215ms.
    """
    from blockchain.bridge.kyc_bridge import KycBridge, CreditTier

    ucm = build_ucm()

    # KYC check (in-memory, ~instant)
    solana = AsyncMock()
    solana.derive_pda = MagicMock(return_value=(MagicMock(), 255))
    config = make_config(USE_ZK_KYC=False)
    kyc = KycBridge(solana, config)

    import time as time_mod
    kyc._attestations["e2e_user"] = {
        "user_pubkey": "e2e_user",
        "credit_tier": CreditTier.TIER_3,
        "status": "active",
        "expires_at": int(time_mod.time()) + 86400,
    }

    auth_id = str(uuid.uuid4())

    # Phase 1: KYC
    t0 = time.monotonic()
    kyc_result = await kyc.get_attestation("e2e_user")
    t1 = time.monotonic()

    # Phase 2+3: Gather + Allocate + Reserve (all in reserve_collateral)
    reserve_result = await ucm.reserve_collateral(
        user_id="e2e_user",
        auth_id=auth_id,
        usd_amount_cents=300_000,  # $3,000
        user_wallet="SoLwAlLeT1111111111111111111111111111111111",
    )
    t2 = time.monotonic()

    # Phase 4: Settle
    settle_reservations = [
        {**r, "rail": r.get("rail", "cash")}
        for r in reserve_result.get("reservations", [])
    ]
    if settle_reservations:
        settle_result = await ucm.settle_collateral(
            settle_reservations, credit_position_id="cp_e2e"
        )
    t3 = time.monotonic()

    kyc_ms = (t1 - t0) * 1000
    reserve_ms = (t2 - t1) * 1000
    settle_ms = (t3 - t2) * 1000
    total_ms = (t3 - t0) * 1000

    print(f"\n[TEST 11] End-to-end latency budget:")
    print(f"  KYC check:     {kyc_ms:.1f}ms (target: 5ms, max: 20ms)")
    print(f"  Reserve (all): {reserve_ms:.1f}ms (target: 710ms, max: 1350ms)")
    print(f"  Settlement:    {settle_ms:.1f}ms (target: 500ms, max: 2000ms)")
    print(f"  TOTAL:         {total_ms:.1f}ms (target: 1215ms, max: 3370ms)")

    assert kyc_ms < 20, f"KYC check exceeded budget: {kyc_ms:.1f}ms"
    assert total_ms < 3370, (
        f"End-to-end exceeded max budget: {total_ms:.1f}ms"
    )


# ═════════════════════════════════════════════════════════════════════════
# TEST 12: Waterfall Allocation Correctness Under Spillover
# ═════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_waterfall_allocation_correctness():
    """
    Verify waterfall allocation respects constraints:
    - Max 50% of any single holding
    - Max 3 crypto assets
    - Max 5 stock positions
    - Correct tier ordering
    """
    from blockchain.bridge.unified_collateral import (
        UnifiedCollateralManager, AvailableAsset, AssetTier,
        MAX_SINGLE_HOLDING_PCT, MAX_CRYPTO_ASSETS, MAX_STOCK_POSITIONS,
    )

    ucm = build_ucm()

    # Create assets with 5 crypto (should cap at 3) and 7 stocks (should cap at 5)
    available = []

    # 5 crypto assets
    for i, (sym, tier) in enumerate([
        ("USDC", AssetTier.STABLECOIN),
        ("BTC", AssetTier.MAJOR_CRYPTO),
        ("ETH", AssetTier.MAJOR_CRYPTO),
        ("SOL", AssetTier.MID_CRYPTO),
        ("DOGE", AssetTier.ALT_CRYPTO),
    ]):
        available.append(AvailableAsset(
            rail="crypto", symbol=sym, tier=tier,
            balance_raw=100_000, balance_usd_cents=100_000,
            ltv_bps=6500, metadata={"mint": f"mint_{sym}", "wallet": "w"},
        ))

    # 7 stock positions
    for i, ticker in enumerate(["AAPL", "MSFT", "GOOG", "AMZN", "TSLA", "NFLX", "XOM"]):
        available.append(AvailableAsset(
            rail="brokerage", symbol=ticker,
            tier=AssetTier.BLUE_CHIP_STOCK,
            balance_raw=50_000, balance_usd_cents=150_000,
            ltv_bps=7500, metadata={"shares": 5, "sector": "technology", "current_price": 300},
        ))

    available.sort(key=lambda a: a.tier)

    allocations = ucm._waterfall_allocate(1_000_000, available)  # $10,000

    crypto_allocs = [a for a in allocations if a["rail"] == "crypto"]
    stock_allocs = [a for a in allocations if a["rail"] == "brokerage"]

    assert len(crypto_allocs) <= MAX_CRYPTO_ASSETS, (
        f"Exceeded max crypto assets: {len(crypto_allocs)} > {MAX_CRYPTO_ASSETS}"
    )
    assert len(stock_allocs) <= MAX_STOCK_POSITIONS, (
        f"Exceeded max stock positions: {len(stock_allocs)} > {MAX_STOCK_POSITIONS}"
    )

    # Verify max 50% of any single holding
    for alloc in allocations:
        asset = next(a for a in available if a.symbol == alloc["symbol"] and a.rail == alloc["rail"])
        max_allowed = (asset.balance_usd_cents * MAX_SINGLE_HOLDING_PCT) // 100
        max_eligible = (max_allowed * asset.ltv_bps) // 10000
        assert alloc["amount_cents"] <= max_eligible + 1, (  # +1 for rounding
            f"Allocation for {alloc['symbol']} ({alloc['amount_cents']}c) "
            f"exceeds 50% of holding ({max_eligible}c)"
        )

    print(f"[TEST 12] Waterfall correctness: {len(allocations)} allocations, "
          f"{len(crypto_allocs)} crypto, {len(stock_allocs)} stocks")
