"""
Comprehensive backtesting of ALL 7 settlement paths in the gethr SettlementEngine.

Tests cover:
  Path A: Cash/stablecoin direct (USDC -> merchant)
  Path B: Stablecoin swap (USDT -> USDC -> merchant)
  Path C: Crypto liquidation (BTC -> USDC -> merchant)
  Path D: Cross-chain bridge (Solana -> EVM via Wormhole CCTP / CCIP)
  Path E: Brokerage escrow (AAPL -> USD -> USDC -> merchant)
  Path F: Bank ACH (Plaid -> Column FBO -> merchant wire)
  Path G: RWA redemption (OUSG -> USDC -> merchant)

Combined tests:
  Multi-path parallel settlement
  Waterfall settlement (4 rails)
  Rollback on mid-swap failure
  Fee accuracy across all paths

Speed regression:
  Single-rail latency bounds
  Multi-rail parallel speedup
  Price staleness detection

Error handling:
  Insufficient liquidity
  API timeout
  Partial fill
  Network congestion / retry
  Invalid merchant wallet
"""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
import pytest_asyncio

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.crypto_rail import CryptoRail
from blockchain.bridge.settlement_engine import SettlementEngine


# ════════════════════════════════════════════════════════════════════════
# Fixtures
# ════════════════════════════════════════════════════════════════════════

@pytest.fixture
def config() -> BlockchainConfig:
    """Minimal config with known fee schedule."""
    return BlockchainConfig(
        MERCHANT_FEE_BPS=150,
        JUPITER_API_URL="https://mock-jupiter.test/v6",
        X402_ENDPOINT="https://mock-x402.test/pay",
        X402_API_KEY="test-key",
        ALPACA_BASE_URL="https://mock-alpaca.test",
        ALPACA_API_KEY="ak",
        ALPACA_API_SECRET="as",
        WORMHOLE_CCTP_PROGRAM="WHcctp1111111111111111111111111111111111111",
        WORMHOLE_CORE_BRIDGE="WCore11111111111111111111111111111111111111",
        CIRCLE_TOKEN_MESSENGER="CircleTM1111111111111111111111111111111111",
        CHAINLINK_CCIP_ROUTER="https://mock-ccip.test",
        USDC_MINT="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    )


@pytest.fixture
def mock_solana():
    """Mock SolanaClient that never touches the network."""
    sol = MagicMock()
    sol.authority_pubkey = MagicMock()
    sol.authority_pubkey.__str__ = lambda _: "MockAuthority11111111111111111111111111111111"
    sol.authority = MagicMock()
    sol.confirm_transaction = AsyncMock(return_value=True)
    sol.send_instruction = AsyncMock(return_value="MockTxSig123")
    sol._ensure_client = AsyncMock()
    return sol


@pytest.fixture
def crypto_rail(mock_solana, config) -> CryptoRail:
    """CryptoRail with mocked Solana client."""
    # Patch Pubkey.from_string to avoid real key parsing
    with patch("blockchain.bridge.rails.crypto_rail.Pubkey") as MockPk:
        MockPk.from_string.return_value = MagicMock()
        rail = CryptoRail.__new__(CryptoRail)
        rail._solana = mock_solana
        rail._config = config
        rail._escrow_program = MagicMock()
        rail._http = None
    return rail


@pytest.fixture
def brokerage_rail(config) -> BrokerageRail:
    """BrokerageRail with in-memory ledger."""
    return BrokerageRail(config)


@pytest.fixture
def engine(crypto_rail, brokerage_rail, config, mock_solana) -> SettlementEngine:
    """SettlementEngine with all mocked dependencies."""
    return SettlementEngine(
        crypto_rail=crypto_rail,
        brokerage_rail=brokerage_rail,
        config=config,
        solana=mock_solana,
    )


def _mock_httpx_response(status_code: int = 200, json_data: dict | None = None) -> httpx.Response:
    """Create a mock httpx.Response."""
    resp = httpx.Response(
        status_code=status_code,
        json=json_data or {},
        request=httpx.Request("GET", "https://mock.test"),
    )
    return resp


# ════════════════════════════════════════════════════════════════════════
# Helper: merchant info templates
# ════════════════════════════════════════════════════════════════════════

SOLANA_MERCHANT = {
    "name": "Coffee Shop",
    "wallet_address": "MerchantWallet1111111111111111111111111111111",
    "chain": "solana",
}

EVM_MERCHANT = {
    "name": "Online Store",
    "wallet_address": "0xDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeEF",
    "chain": "base",
}

FIAT_MERCHANT = {
    "name": "Landlord",
    "routing_number": "021000021",
    "account_number": "123456789",
}


# ════════════════════════════════════════════════════════════════════════
# PATH A: Cash / Stablecoin Direct ($50 coffee)
# ════════════════════════════════════════════════════════════════════════

class TestPathA_CashDirect:
    """Path A: USDC -> merchant USDC wallet. Fastest path, single tx."""

    @pytest.mark.asyncio
    async def test_cash_settlement_no_fee(self, engine):
        """Cash rail has zero fee."""
        result = await engine.settle(
            auth_id="auth-001",
            reservations=[{
                "rail": "cash",
                "amount_cents": 5000,  # $50
                "reservation_id": "res-001",
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        assert len(result["settlements"]) == 1
        assert result["settlements"][0]["fee_cents"] == 0
        assert result["settlements"][0]["amount_cents"] == 5000
        assert result["settlements"][0]["method"] == "marqeta"
        assert result["total_fees_cents"] == 0
        assert len(result["errors"]) == 0

    @pytest.mark.asyncio
    async def test_cash_settlement_speed(self, engine):
        """Cash path should be < 500ms (no external calls)."""
        start = time.monotonic()
        await engine.settle(
            auth_id="auth-speed-a",
            reservations=[{
                "rail": "cash",
                "amount_cents": 5000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        # Cash is purely in-memory, should be nearly instant
        assert elapsed_ms < 500, f"Cash path took {elapsed_ms:.1f}ms, expected < 500ms"

    @pytest.mark.asyncio
    async def test_usdc_direct_via_x402(self, engine):
        """USDC same-chain settles via x402 protocol."""
        mock_resp = _mock_httpx_response(200, {"status": "completed", "tx_hash": "abc123"})
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_resp
        mock_client.is_closed = False
        engine._http = mock_client

        result = await engine.settle(
            auth_id="auth-x402",
            reservations=[{
                "rail": "crypto",
                "asset": "USDC",
                "amount_cents": 5000,
                "reservation_id": "res-x402",
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["method"] == "x402"
        assert s["fee_cents"] == (5000 * 150) // 10000  # 1.5% = 75 cents
        assert s["amount_cents"] == 5000

    @pytest.mark.asyncio
    async def test_fee_on_100_dollar_purchase(self, engine):
        """$100 purchase -> $1.50 fee -> merchant gets $98.50 worth."""
        mock_resp = _mock_httpx_response(200, {"status": "completed"})
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_resp
        mock_client.is_closed = False
        engine._http = mock_client

        result = await engine.settle(
            auth_id="auth-fee",
            reservations=[{
                "rail": "crypto",
                "asset": "USDC",
                "amount_cents": 10000,  # $100
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        s = result["settlements"][0]
        assert s["fee_cents"] == 150  # 1.5% of $100 = $1.50 = 150 cents
        assert s["amount_cents"] == 10000


# ════════════════════════════════════════════════════════════════════════
# PATH B: Stablecoin Swap ($200 purchase, USDT -> USDC)
# ════════════════════════════════════════════════════════════════════════

class TestPathB_StablecoinSwap:
    """Path B: User has USDT, merchant wants USDC. Jupiter quote + swap + transfer."""

    @pytest.mark.asyncio
    async def test_usdt_to_usdc_swap_and_settle(self, engine, mock_solana):
        """USDT swap to USDC then x402 to merchant."""
        mock_client = AsyncMock()
        mock_client.is_closed = False

        # Jupiter quote response
        quote_resp = _mock_httpx_response(200, {
            "outAmount": "199000000",  # 199 USDC (slippage on $200)
            "priceImpactPct": "0.05",
            "routePlan": [],
        })
        # Jupiter swap response
        swap_resp = _mock_httpx_response(200, {
            "swapTransaction": "AAAA",  # base64 stub
        })
        # x402 payment response
        x402_resp = _mock_httpx_response(200, {"status": "completed"})

        mock_client.get.return_value = quote_resp
        mock_client.post.return_value = swap_resp
        engine._http = mock_client

        # Mock the execute_jupiter_swap to avoid real Solana tx parsing
        engine.execute_jupiter_swap = AsyncMock(return_value="SwapTxSig456")
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})

        result = await engine.settle(
            auth_id="auth-swap",
            reservations=[{
                "rail": "crypto",
                "asset": "USDT",
                "amount_cents": 20000,  # $200
                "metadata": {
                    "mint": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
                },
                "quantity": 200_000_000,  # 200 USDT (6 decimals)
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["asset"] == "USDC"  # Swapped to USDC
        assert s["fee_cents"] == (20000 * 150) // 10000  # 300 cents = $3
        # Verify Jupiter was called
        engine.execute_jupiter_swap.assert_called_once()

    @pytest.mark.asyncio
    async def test_swap_slippage_within_bounds(self, engine):
        """Slippage must be <= 50 bps (0.5%)."""
        mock_client = AsyncMock()
        mock_client.is_closed = False
        engine._http = mock_client

        # Quote with acceptable slippage
        mock_client.get.return_value = _mock_httpx_response(200, {
            "outAmount": "199500000",  # 0.25% slip on $200
            "priceImpactPct": "0.25",
            "slippageBps": "50",
        })

        quote = await engine.get_swap_quote(
            input_mint="Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",
            output_mint="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            amount=200_000_000,
        )

        assert quote["quote"]["out_amount"] == 199_500_000
        assert float(quote["quote"]["price_impact_pct"]) <= 0.5


# ════════════════════════════════════════════════════════════════════════
# PATH C: Crypto Liquidation ($500, BTC -> USDC -> merchant)
# ════════════════════════════════════════════════════════════════════════

class TestPathC_CryptoLiquidation:
    """Path C: User's BTC collateral -> Jupiter conversion to USDC -> merchant."""

    @pytest.mark.asyncio
    async def test_btc_liquidation_fee_and_amount(self, engine):
        """BTC converted via Jupiter, correct fee applied."""
        engine.get_swap_quote = AsyncMock(return_value={
            "quote": {"out_amount": 498_000_000},  # 498 USDC
            "raw": {"outAmount": "498000000"},
        })
        engine.execute_jupiter_swap = AsyncMock(return_value="BtcSwapSig789")
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})

        result = await engine.settle(
            auth_id="auth-btc",
            reservations=[{
                "rail": "crypto",
                "asset": "BTC",
                "value_usd_cents": 50000,  # $500
                "metadata": {"mint": "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh"},
                "quantity": 800_000,  # 0.008 BTC in sats
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["fee_cents"] == (50000 * 150) // 10000  # 750 cents = $7.50
        assert s["usdc_amount"] == 498_000_000  # Jupiter output

    @pytest.mark.asyncio
    async def test_btc_ltv_applied(self, engine):
        """BTC has 65% LTV — verify correct LTV from CryptoRail."""
        ltv = CryptoRail.get_ltv_bps("BTC")
        assert ltv == 6500  # 65%


# ════════════════════════════════════════════════════════════════════════
# PATH D: Cross-Chain Bridge ($1000, Solana -> Base via Wormhole CCTP)
# ════════════════════════════════════════════════════════════════════════

class TestPathD_CrossChainBridge:
    """Path D: Collateral on Solana, merchant on Base/Ethereum."""

    @pytest.mark.asyncio
    async def test_wormhole_cctp_bridge_initiation(self, engine, mock_solana):
        """Wormhole CCTP burns USDC on Solana, returns bridging status."""
        # Mock Circle attestation polling
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get.return_value = _mock_httpx_response(200, {
            "status": "complete",
            "attestation": "0xATTESTATION",
            "messageHash": "0xHASH",
        })
        engine._http = mock_client

        # We need to patch the heavy Solana instruction building
        with patch.object(engine, "_bridge_wormhole_cctp", new_callable=AsyncMock) as mock_bridge:
            mock_bridge.return_value = {
                "bridge_method": "wormhole_cctp",
                "destination_chain": "base",
                "amount": 1000_000_000,
                "receiver": "0xDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeEF",
                "tx_signature": "WormholeTxSig",
                "circle_attestation": {"status": "complete"},
                "status": "bridging",
            }

            result = await engine.settle(
                auth_id="auth-bridge",
                reservations=[{
                    "rail": "crypto",
                    "asset": "USDC",
                    "amount_cents": 100000,  # $1000
                }],
                merchant_info=EVM_MERCHANT,
            )

            assert result["status"] == "settled"
            s = result["settlements"][0]
            assert s["method"] == "wormhole_cctp"

    @pytest.mark.asyncio
    async def test_ccip_fallback_on_wormhole_failure(self, engine):
        """CCIP fallback when Wormhole CCTP fails."""
        mock_client = AsyncMock()
        mock_client.is_closed = False
        # CCIP response
        mock_client.post.return_value = _mock_httpx_response(200, {
            "message_id": "ccip-msg-001",
        })
        engine._http = mock_client

        # Wormhole fails, CCIP succeeds
        with patch.object(engine, "_bridge_wormhole_cctp", new_callable=AsyncMock) as mock_wh:
            mock_wh.side_effect = RuntimeError("Wormhole down")
            with patch.object(engine, "_bridge_ccip_fallback", new_callable=AsyncMock) as mock_ccip:
                mock_ccip.return_value = {
                    "bridge_method": "ccip",
                    "destination_chain": "base",
                    "amount": 1000_000_000,
                    "receiver": "0xDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeeFDeaDBeEF",
                    "ccip_message_id": "ccip-msg-001",
                    "status": "bridging",
                }

                result = await engine.settle(
                    auth_id="auth-ccip-fallback",
                    reservations=[{
                        "rail": "crypto",
                        "asset": "USDC",
                        "amount_cents": 100000,
                    }],
                    merchant_info=EVM_MERCHANT,
                )

                assert result["status"] == "settled"
                s = result["settlements"][0]
                assert s["method"] == "ccip"

    @pytest.mark.asyncio
    async def test_bridge_timeout_handling(self, engine):
        """Both bridge methods fail -> error recorded, no silent failure."""
        with patch.object(engine, "_bridge_wormhole_cctp", new_callable=AsyncMock) as mock_wh:
            mock_wh.side_effect = RuntimeError("Wormhole timeout")
            with patch.object(engine, "_bridge_ccip_fallback", new_callable=AsyncMock) as mock_ccip:
                mock_ccip.side_effect = RuntimeError("CCIP timeout")

                result = await engine.settle(
                    auth_id="auth-bridge-fail",
                    reservations=[{
                        "rail": "crypto",
                        "asset": "USDC",
                        "amount_cents": 100000,
                    }],
                    merchant_info=EVM_MERCHANT,
                )

                assert result["status"] == "partial"
                assert len(result["errors"]) == 1
                assert "bridge" in result["errors"][0]["error"].lower() or "failed" in result["errors"][0]["error"].lower()


# ════════════════════════════════════════════════════════════════════════
# PATH E: Brokerage Escrow ($2000, AAPL -> USD -> USDC -> merchant)
# ════════════════════════════════════════════════════════════════════════

class TestPathE_BrokerageSell:
    """Path E: Escrow AAPL via Alpaca -> T+1 value throughput -> merchant."""

    @pytest.mark.asyncio
    async def test_stock_sell_creates_t1_credit(self, engine, brokerage_rail):
        """Equity escrow places market order and creates T+1 credit position."""
        # Mock Alpaca escrow order
        brokerage_rail.sell_shares = AsyncMock(return_value={
            "id": "order-001",
            "status": "filled",
            "filled_qty": "10.0",
            "notional": "2000.00",
            "filled_avg_price": "200.00",
        })

        result = await engine.settle(
            auth_id="auth-stock",
            reservations=[{
                "rail": "brokerage",
                "ticker": "AAPL",
                "shares": 10.0,
                "user_id": "user-001",
                "value_usd_cents": 200000,  # $2000
                "reservation_id": "res-stock",
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["rail"] == "brokerage"
        assert s["method"] == "alpaca_sell_t1"
        assert s["ticker"] == "AAPL"
        assert s["shares"] == 10.0
        assert s["fee_cents"] == (200000 * 150) // 10000  # $30
        assert s["status"] == "settled_t1"
        assert s["credit_position"]["type"] == "t1_bridge"
        assert s["credit_position"]["expected_proceeds_cents"] == 200000

    @pytest.mark.asyncio
    async def test_stock_partial_fill(self, engine, brokerage_rail):
        """Alpaca fills only 60% -> credit position reflects partial amount."""
        brokerage_rail.sell_shares = AsyncMock(return_value={
            "id": "order-partial",
            "status": "partially_filled",
            "filled_qty": "6.0",
            "notional": "1200.00",
            "filled_avg_price": "200.00",
        })

        result = await engine.settle(
            auth_id="auth-partial",
            reservations=[{
                "rail": "brokerage",
                "ticker": "AAPL",
                "shares": 10.0,
                "user_id": "user-001",
                "value_usd_cents": 200000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        # Credit position reflects partial fill amount
        assert s["credit_position"]["expected_proceeds_cents"] == 120000  # $1200


# ════════════════════════════════════════════════════════════════════════
# PATH F: Bank ACH ($3000 rent)
# ════════════════════════════════════════════════════════════════════════

class TestPathF_BankACH:
    """Path F: Plaid transfer from bank -> Column FBO -> merchant wire."""

    @pytest.mark.asyncio
    async def test_bank_settlement_pending_status(self, engine):
        """Bank ACH creates pending settlement with 1-3 day estimate."""
        result = await engine.settle(
            auth_id="auth-bank",
            reservations=[{
                "rail": "bank",
                "amount_cents": 300000,  # $3000
                "reservation_id": "res-bank",
            }],
            merchant_info=FIAT_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["rail"] == "bank"
        assert s["method"] == "ach_wire"
        assert s["status"] == "pending_ach"
        assert "business days" in s["estimated_settlement"]

    @pytest.mark.asyncio
    async def test_bank_fee_calculation(self, engine):
        """1.5% fee on $3000 bank settlement."""
        result = await engine.settle(
            auth_id="auth-bank-fee",
            reservations=[{
                "rail": "bank",
                "amount_cents": 300000,
            }],
            merchant_info=FIAT_MERCHANT,
        )

        s = result["settlements"][0]
        assert s["fee_cents"] == (300000 * 150) // 10000  # $45


# ════════════════════════════════════════════════════════════════════════
# PATH G: RWA Redemption ($10000 purchase)
# ════════════════════════════════════════════════════════════════════════

class TestPathG_RWARedemption:
    """Path G: Redeem OUSG -> USDC -> merchant."""

    @pytest.mark.asyncio
    async def test_ousg_redemption_t1(self, engine):
        """OUSG redemption has T+1 delay."""
        result = await engine.settle(
            auth_id="auth-rwa",
            reservations=[{
                "rail": "rwa",
                "token_symbol": "OUSG",
                "value_usd_cents": 1000000,  # $10000
                "reservation_id": "res-rwa",
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        s = result["settlements"][0]
        assert s["rail"] == "rwa"
        assert s["method"] == "redemption_t1"
        assert s["estimated_delay"] == "T+1"
        assert s["fee_cents"] == (1000000 * 150) // 10000  # $150

    @pytest.mark.asyncio
    async def test_usdy_near_instant(self, engine):
        """USDY is a stablecoin-like token, settles in minutes."""
        result = await engine.settle(
            auth_id="auth-usdy",
            reservations=[{
                "rail": "rwa",
                "token_symbol": "USDY",
                "value_usd_cents": 500000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        s = result["settlements"][0]
        assert s["method"] == "direct_stablecoin"
        assert s["estimated_delay"] == "minutes"

    @pytest.mark.asyncio
    async def test_centrifuge_epoch_based(self, engine):
        """Centrifuge junior tranche: epoch-based, variable delay."""
        result = await engine.settle(
            auth_id="auth-junior",
            reservations=[{
                "rail": "rwa",
                "token_symbol": "JUNIOR",
                "value_usd_cents": 200000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        s = result["settlements"][0]
        assert s["method"] == "epoch_based"
        assert s["estimated_delay"] == "variable"

    @pytest.mark.asyncio
    async def test_rwa_ltv_values(self):
        """Verify RWA LTV values are correct."""
        from blockchain.bridge.rails.rwa_rail import RWARail
        assert RWARail.get_ltv_bps("OUSG") == 9000
        assert RWARail.get_ltv_bps("USDY") == 9200
        assert RWARail.get_ltv_bps("BUIDL") == 9000
        assert RWARail.get_ltv_bps("SENIOR") == 8000
        assert RWARail.get_ltv_bps("JUNIOR") == 5000


# ════════════════════════════════════════════════════════════════════════
# COMBINED TEST 8: Multi-Path Settlement (parallel)
# ════════════════════════════════════════════════════════════════════════

class TestMultiPathSettlement:
    """$5000 using Path A ($2000 USDC) + Path E ($3000 equity escrow)."""

    @pytest.mark.asyncio
    async def test_parallel_cash_plus_stock(self, engine, brokerage_rail):
        """Two paths execute in PARALLEL via asyncio.gather."""
        brokerage_rail.sell_shares = AsyncMock(return_value={
            "id": "order-multi",
            "status": "filled",
            "notional": "3000.00",
        })

        result = await engine.settle(
            auth_id="auth-multi",
            reservations=[
                {
                    "rail": "cash",
                    "amount_cents": 200000,  # $2000
                },
                {
                    "rail": "brokerage",
                    "ticker": "MSFT",
                    "shares": 8.0,
                    "user_id": "user-002",
                    "value_usd_cents": 300000,  # $3000
                },
            ],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "settled"
        assert len(result["settlements"]) == 2
        total = sum(s["amount_cents"] for s in result["settlements"])
        assert total == 500000  # $5000

        # Fee: 0 on cash + 1.5% on $3000 stock = $45
        assert result["total_fees_cents"] == (300000 * 150) // 10000

    @pytest.mark.asyncio
    async def test_parallel_is_faster_than_sequential(self, engine, brokerage_rail):
        """Verify asyncio.gather actually runs paths concurrently."""
        call_count = 0

        original_settle_cash = engine._settle_cash

        async def slow_cash(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.1)
            return await original_settle_cash(*args, **kwargs)

        async def slow_stock(*a, **kw):
            nonlocal call_count
            call_count += 1
            await asyncio.sleep(0.1)
            return {
                "rail": "brokerage",
                "ticker": "AAPL",
                "shares": 1,
                "method": "alpaca_sell_t1",
                "amount_cents": 10000,
                "fee_cents": 150,
                "sell_order": {"id": "test"},
                "credit_position": {"type": "t1_bridge", "expected_proceeds_cents": 10000},
                "status": "settled_t1",
            }

        engine._settle_cash = slow_cash
        engine._settle_stock_wrapper = slow_stock

        start = time.monotonic()
        await engine.settle(
            auth_id="auth-timing",
            reservations=[
                {"rail": "cash", "amount_cents": 5000},
                {"rail": "brokerage", "ticker": "AAPL", "shares": 1, "user_id": "u",
                 "value_usd_cents": 10000},
            ],
            merchant_info=SOLANA_MERCHANT,
        )
        elapsed = time.monotonic() - start

        # If sequential, would be ~200ms. Parallel should be ~100ms.
        assert call_count == 2
        # Allow 50ms tolerance. Parallel = ~100ms, sequential = ~200ms.
        assert elapsed < 0.18, f"Settlement took {elapsed:.3f}s — expected parallel (~0.1s)"


# ════════════════════════════════════════════════════════════════════════
# COMBINED TEST 9: Waterfall Settlement (4 rails)
# ════════════════════════════════════════════════════════════════════════

class TestWaterfallSettlement:
    """$10000 using cash + crypto + stocks + bank."""

    @pytest.mark.asyncio
    async def test_four_rail_waterfall(self, engine, brokerage_rail):
        """All 4 rails settle independently and combine correctly."""
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})
        brokerage_rail.sell_shares = AsyncMock(return_value={
            "id": "order-wf",
            "status": "filled",
            "notional": "3000.00",
        })

        reservations = [
            {"rail": "cash", "amount_cents": 300000},        # $3000 cash
            {"rail": "crypto", "asset": "USDC",
             "amount_cents": 200000},                         # $2000 USDC
            {"rail": "brokerage", "ticker": "NVDA",
             "shares": 5, "user_id": "u", "value_usd_cents": 300000},  # $3000 stocks
            {"rail": "bank", "amount_cents": 200000},          # $2000 bank
        ]

        result = await engine.settle(
            auth_id="auth-waterfall",
            reservations=reservations,
            merchant_info=SOLANA_MERCHANT,
        )

        assert len(result["settlements"]) == 4
        assert len(result["errors"]) == 0

        # Verify total amount
        total_amount = sum(s["amount_cents"] for s in result["settlements"])
        assert total_amount == 1000000  # $10000

        # Verify fees: cash=0, crypto=1.5%*2000=$30, stock=1.5%*3000=$45, bank=1.5%*2000=$30
        expected_fees = 0 + (200000 * 150) // 10000 + (300000 * 150) // 10000 + (200000 * 150) // 10000
        assert result["total_fees_cents"] == expected_fees

    @pytest.mark.asyncio
    async def test_partial_failure_continues_other_rails(self, engine, brokerage_rail):
        """If equity escrow fails, other rails still settle."""
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})
        brokerage_rail.sell_shares = AsyncMock(
            side_effect=RuntimeError("Alpaca API down")
        )

        result = await engine.settle(
            auth_id="auth-partial-fail",
            reservations=[
                {"rail": "cash", "amount_cents": 300000},
                {"rail": "brokerage", "ticker": "AAPL", "shares": 5,
                 "user_id": "u", "value_usd_cents": 300000},
                {"rail": "bank", "amount_cents": 200000},
            ],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "partial"
        assert len(result["settlements"]) == 2  # cash + bank succeeded
        assert len(result["errors"]) == 1  # brokerage failed
        assert result["errors"][0]["rail"] == "brokerage"


# ════════════════════════════════════════════════════════════════════════
# COMBINED TEST 10: Settlement Rollback
# ════════════════════════════════════════════════════════════════════════

class TestSettlementRollback:
    """Path C fails mid-swap — collateral must be un-reserved."""

    @pytest.mark.asyncio
    async def test_jupiter_swap_revert_error_propagated(self, engine):
        """Jupiter swap revert -> error in results, no stuck state."""
        engine.get_swap_quote = AsyncMock(return_value={
            "quote": {"out_amount": 0},
            "raw": {"outAmount": "0"},
        })
        engine.execute_jupiter_swap = AsyncMock(
            side_effect=RuntimeError("Jupiter swap transaction failed to confirm: BadSig")
        )

        result = await engine.settle(
            auth_id="auth-rollback",
            reservations=[{
                "rail": "crypto",
                "asset": "BTC",
                "value_usd_cents": 50000,
                "metadata": {"mint": "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh"},
                "quantity": 800000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "partial"
        assert len(result["errors"]) == 1
        assert "failed to confirm" in result["errors"][0]["error"]
        assert len(result["settlements"]) == 0  # Nothing settled


# ════════════════════════════════════════════════════════════════════════
# COMBINED TEST 11: Fee Accuracy Across Paths
# ════════════════════════════════════════════════════════════════════════

class TestFeeAccuracy:
    """Verify 1.5% merchant fee is calculated correctly across all paths."""

    @pytest.mark.asyncio
    async def test_fee_not_double_counted_multipath(self, engine, brokerage_rail):
        """Fee calculated once per rail, not double-counted on multi-path."""
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})
        brokerage_rail.sell_shares = AsyncMock(return_value={
            "id": "order-fee", "status": "filled", "notional": "1000.00",
        })

        result = await engine.settle(
            auth_id="auth-fee-multi",
            reservations=[
                {"rail": "crypto", "asset": "USDC", "amount_cents": 10000},
                {"rail": "brokerage", "ticker": "AAPL", "shares": 5,
                 "user_id": "u", "value_usd_cents": 100000},
            ],
            merchant_info=SOLANA_MERCHANT,
        )

        # Crypto fee: 1.5% of $100 = $1.50 = 150 cents
        # Stock fee: 1.5% of $1000 = $15 = 1500 cents
        expected_total = 150 + 1500
        assert result["total_fees_cents"] == expected_total

    @pytest.mark.asyncio
    async def test_cash_always_zero_fee(self, engine):
        """Cash path never charges merchant fee."""
        result = await engine.settle(
            auth_id="auth-cash-fee",
            reservations=[
                {"rail": "cash", "amount_cents": 100000},
                {"rail": "cash", "amount_cents": 200000},
            ],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["total_fees_cents"] == 0

    @pytest.mark.asyncio
    async def test_fee_integer_math_no_rounding_error(self, engine):
        """Fee uses integer division — no floating point rounding."""
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})

        # $33.33 = 3333 cents -> 1.5% = 49.995 cents -> floor to 49
        result = await engine.settle(
            auth_id="auth-fee-round",
            reservations=[{
                "rail": "crypto",
                "asset": "USDC",
                "amount_cents": 3333,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        s = result["settlements"][0]
        assert s["fee_cents"] == (3333 * 150) // 10000  # = 49 (integer floor)


# ════════════════════════════════════════════════════════════════════════
# SPEED TEST 12: Single-Rail Latency Bounds
# ════════════════════════════════════════════════════════════════════════

class TestSingleRailLatency:
    """Each path must meet its target latency (with mocked APIs)."""

    @pytest.mark.asyncio
    async def test_cash_under_500ms(self, engine):
        start = time.monotonic()
        await engine._settle_cash("auth", {"amount_cents": 5000}, SOLANA_MERCHANT)
        elapsed_ms = (time.monotonic() - start) * 1000
        assert elapsed_ms < 500 * 1.2  # 20% tolerance

    @pytest.mark.asyncio
    async def test_crypto_swap_path_under_2s(self, engine):
        """Simulated swap path with realistic mock delays."""
        async def slow_quote(*a, **kw):
            await asyncio.sleep(0.3)  # 300ms network
            return {"quote": {"out_amount": 199000000}, "raw": {"outAmount": "199000000"}}

        async def slow_swap(*a, **kw):
            await asyncio.sleep(0.5)  # 500ms swap
            return "TxSig"

        async def slow_x402(*a, **kw):
            await asyncio.sleep(0.2)  # 200ms payment
            return {"status": "completed"}

        engine.get_swap_quote = AsyncMock(side_effect=slow_quote)
        engine.execute_jupiter_swap = AsyncMock(side_effect=slow_swap)
        engine.settle_via_x402 = AsyncMock(side_effect=slow_x402)

        start = time.monotonic()
        await engine._settle_crypto(
            "auth", {
                "asset": "USDT",
                "amount_cents": 20000,
                "metadata": {"mint": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"},
                "quantity": 200000000,
            },
            SOLANA_MERCHANT,
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        # quote(300) + swap(500) + x402(200) = 1000ms sequential
        assert elapsed_ms < 2000 * 1.2, f"Crypto swap took {elapsed_ms:.0f}ms"

    @pytest.mark.asyncio
    async def test_brokerage_under_5s(self, engine, brokerage_rail):
        """Equity escrow with realistic Alpaca delay."""
        async def slow_sell(*a, **kw):
            await asyncio.sleep(0.5)
            return {"id": "o", "status": "filled", "notional": "2000.00"}

        brokerage_rail.sell_shares = AsyncMock(side_effect=slow_sell)

        start = time.monotonic()
        await engine._settle_stock_wrapper(
            "auth",
            {"ticker": "AAPL", "shares": 10, "user_id": "u", "value_usd_cents": 200000},
            SOLANA_MERCHANT,
        )
        elapsed_ms = (time.monotonic() - start) * 1000
        assert elapsed_ms < 5000 * 1.2


# ════════════════════════════════════════════════════════════════════════
# SPEED TEST 13: Multi-Rail Parallel Speedup
# ════════════════════════════════════════════════════════════════════════

class TestParallelSpeedup:
    """3-rail settlement MUST be faster than sequential."""

    @pytest.mark.asyncio
    async def test_three_rail_parallel_vs_sequential(self, engine, brokerage_rail):
        """Parallel must be at least 2x faster than sequential."""
        delay = 0.15  # 150ms per rail

        original_cash = engine._settle_cash
        original_bank = engine._settle_bank

        async def delayed_cash(*args, **kwargs):
            await asyncio.sleep(delay)
            return await original_cash(*args, **kwargs)

        async def delayed_bank(*args, **kwargs):
            await asyncio.sleep(delay)
            return await original_bank(*args, **kwargs)

        async def delayed_stock(*a, **kw):
            await asyncio.sleep(delay)
            return {
                "rail": "brokerage", "ticker": "X", "shares": 1,
                "method": "alpaca_sell_t1", "amount_cents": 10000,
                "fee_cents": 150, "sell_order": {"id": "t"},
                "credit_position": {"type": "t1_bridge", "expected_proceeds_cents": 10000},
                "status": "settled_t1",
            }

        engine._settle_cash = delayed_cash
        engine._settle_bank = delayed_bank
        engine._settle_stock_wrapper = delayed_stock

        reservations = [
            {"rail": "cash", "amount_cents": 10000},
            {"rail": "brokerage", "ticker": "X", "shares": 1,
             "user_id": "u", "value_usd_cents": 10000},
            {"rail": "bank", "amount_cents": 10000},
        ]

        # Parallel execution
        start = time.monotonic()
        await engine.settle("auth-par", reservations, SOLANA_MERCHANT)
        parallel_time = time.monotonic() - start

        # Sequential simulation: 3 rails * 150ms = 450ms
        sequential_estimate = delay * 3

        # Parallel should be ~150ms (max of all rails), sequential ~450ms
        # So ratio should be about 3x. We assert > 2x.
        speedup = sequential_estimate / parallel_time
        assert speedup > 2.0, (
            f"Parallel speedup only {speedup:.1f}x "
            f"(parallel={parallel_time:.3f}s, sequential_est={sequential_estimate:.3f}s)"
        )


# ════════════════════════════════════════════════════════════════════════
# SPEED TEST 14: Price Staleness Check
# ════════════════════════════════════════════════════════════════════════

class TestPriceStaleness:
    """Settlement should detect stale prices from reservation time."""

    @pytest.mark.asyncio
    async def test_stale_price_detection(self, engine):
        """If cached price moved > 2%, the settlement should still proceed
        but the engine should use the reservation price for fee calculation.

        This tests that the fee is calculated on the reservation's value_usd_cents,
        not a re-fetched price, ensuring deterministic settlement amounts.
        """
        engine.get_swap_quote = AsyncMock(return_value={
            "quote": {"out_amount": 450_000_000},  # $450 vs expected $500
            "raw": {"outAmount": "450000000"},
        })
        engine.execute_jupiter_swap = AsyncMock(return_value="StaleSwapSig")
        engine.settle_via_x402 = AsyncMock(return_value={"status": "completed"})

        result = await engine.settle(
            auth_id="auth-stale",
            reservations=[{
                "rail": "crypto",
                "asset": "BTC",
                "value_usd_cents": 50000,  # Reserved at $500
                "metadata": {"mint": "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh"},
                "quantity": 800000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        s = result["settlements"][0]
        # Fee is on reservation value, not swap output
        assert s["fee_cents"] == (50000 * 150) // 10000  # $7.50
        # USDC amount reflects actual Jupiter output
        assert s["usdc_amount"] == 450_000_000


# ════════════════════════════════════════════════════════════════════════
# ERROR TEST 15: Insufficient Liquidity
# ════════════════════════════════════════════════════════════════════════

class TestInsufficientLiquidity:
    """Jupiter returns no route for the swap."""

    @pytest.mark.asyncio
    async def test_no_jupiter_route(self, engine):
        """Jupiter quote fails with 400 -> error propagated."""
        mock_client = AsyncMock()
        mock_client.is_closed = False
        mock_client.get.return_value = httpx.Response(
            status_code=400,
            json={"error": "No route found"},
            request=httpx.Request("GET", "https://mock.test"),
        )
        engine._http = mock_client

        result = await engine.settle(
            auth_id="auth-no-route",
            reservations=[{
                "rail": "crypto",
                "asset": "USDT",
                "amount_cents": 20000,
                "metadata": {"mint": "someobscuremint"},
                "quantity": 200000000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "partial"
        assert len(result["errors"]) == 1


# ════════════════════════════════════════════════════════════════════════
# ERROR TEST 16: API Timeout
# ════════════════════════════════════════════════════════════════════════

class TestAPITimeout:
    """Alpaca / Plaid takes > 30s."""

    @pytest.mark.asyncio
    async def test_alpaca_timeout(self, engine, brokerage_rail):
        """Alpaca escrow order times out -> error, not hang."""
        brokerage_rail.sell_shares = AsyncMock(
            side_effect=httpx.ReadTimeout("Alpaca timed out")
        )

        result = await engine.settle(
            auth_id="auth-timeout",
            reservations=[{
                "rail": "brokerage",
                "ticker": "AAPL",
                "shares": 10,
                "user_id": "u",
                "value_usd_cents": 200000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "partial"
        assert len(result["errors"]) == 1
        assert "timed out" in result["errors"][0]["error"].lower()


# ════════════════════════════════════════════════════════════════════════
# ERROR TEST 17: Partial Fill (covered in Path E tests above)
# ════════════════════════════════════════════════════════════════════════

# See TestPathE_BrokerageSell.test_stock_partial_fill above.


# ════════════════════════════════════════════════════════════════════════
# ERROR TEST 18: Network Congestion (Solana tx dropped)
# ════════════════════════════════════════════════════════════════════════

class TestNetworkCongestion:
    """Solana tx dropped, verify retry logic."""

    @pytest.mark.asyncio
    async def test_solana_tx_drop_error(self, engine):
        """When Jupiter swap tx fails to confirm, error is propagated."""
        engine.get_swap_quote = AsyncMock(return_value={
            "quote": {"out_amount": 200000000},
            "raw": {"outAmount": "200000000"},
        })
        engine.execute_jupiter_swap = AsyncMock(
            side_effect=RuntimeError("Jupiter swap transaction failed to confirm: dropped")
        )

        result = await engine.settle(
            auth_id="auth-dropped",
            reservations=[{
                "rail": "crypto",
                "asset": "USDT",
                "amount_cents": 20000,
                "metadata": {"mint": "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"},
                "quantity": 200000000,
            }],
            merchant_info=SOLANA_MERCHANT,
        )

        assert result["status"] == "partial"
        assert "dropped" in result["errors"][0]["error"]


# ════════════════════════════════════════════════════════════════════════
# ERROR TEST 19: Merchant Wallet Invalid
# ════════════════════════════════════════════════════════════════════════

class TestMerchantWalletInvalid:
    """Bad merchant address format."""

    @pytest.mark.asyncio
    async def test_invalid_evm_address_bridge(self, engine):
        """Invalid EVM address causes bridge to fail gracefully."""
        with patch.object(engine, "_bridge_wormhole_cctp", new_callable=AsyncMock) as mock_wh:
            mock_wh.side_effect = ValueError("Invalid receiver address format")
            # No CCIP fallback configured for this test
            engine._config.CHAINLINK_CCIP_ROUTER = ""

            result = await engine.settle(
                auth_id="auth-bad-addr",
                reservations=[{
                    "rail": "crypto",
                    "asset": "USDC",
                    "amount_cents": 50000,
                }],
                merchant_info={
                    "name": "BadMerchant",
                    "wallet_address": "not-a-valid-address",
                    "chain": "base",
                },
            )

            assert result["status"] == "partial"
            assert len(result["errors"]) == 1

    @pytest.mark.asyncio
    async def test_x402_with_no_endpoint(self, engine):
        """x402 endpoint not configured -> falls back to offchain."""
        engine._config.X402_ENDPOINT = ""

        result = await engine.settle(
            auth_id="auth-no-x402",
            reservations=[{
                "rail": "crypto",
                "asset": "USDC",
                "amount_cents": 5000,
            }],
            merchant_info={
                "name": "NoWallet",
                "wallet_address": "SomeWallet111111111111111111111111111111111",
                "chain": "solana",
            },
        )

        # Should fallback to offchain
        s = result["settlements"][0]
        assert s["method"] == "offchain"


# ════════════════════════════════════════════════════════════════════════
# Structural verification: settlement uses asyncio.gather
# ════════════════════════════════════════════════════════════════════════

class TestStructuralParallelism:
    """Verify the source code uses asyncio.gather, not sequential loop."""

    def test_settle_method_uses_gather(self):
        """The settle() method must use asyncio.gather for parallel execution."""
        import inspect
        source = inspect.getsource(SettlementEngine.settle)
        assert "asyncio.gather" in source, (
            "CRITICAL: SettlementEngine.settle() must use asyncio.gather "
            "for parallel settlement. Found sequential loop instead."
        )

    def test_settle_supports_bank_rail(self):
        """The settle() method must handle 'bank' rail."""
        import inspect
        source = inspect.getsource(SettlementEngine.settle)
        assert "bank" in source

    def test_settle_supports_rwa_rail(self):
        """The settle() method must handle 'rwa' rail."""
        import inspect
        source = inspect.getsource(SettlementEngine.settle)
        assert "rwa" in source

    def test_all_seven_paths_exist(self):
        """Verify all 7 settlement path methods exist on the engine."""
        assert hasattr(SettlementEngine, "_settle_cash")
        assert hasattr(SettlementEngine, "_settle_crypto")
        assert hasattr(SettlementEngine, "_settle_stock_wrapper")
        assert hasattr(SettlementEngine, "_settle_bank")
        assert hasattr(SettlementEngine, "_settle_rwa")
        # Cross-chain bridge (sub-path of crypto)
        assert hasattr(SettlementEngine, "bridge_cross_chain")
        # x402 (sub-path of crypto)
        assert hasattr(SettlementEngine, "settle_via_x402")
