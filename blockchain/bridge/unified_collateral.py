"""
Unified Collateral Manager — single entry point for all collateral operations.

Orchestrates cash, crypto, and brokerage rails with waterfall allocation,
margin checks, and spending power calculation.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Optional

import structlog

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.cash_rail import CashRail
from blockchain.bridge.rails.crypto_rail import CryptoRail, LTV_BPS
from blockchain.bridge.rails.bank_rail import BankRail
from blockchain.bridge.rails.multi_brokerage_rail import MultiBrokerageRail
from blockchain.bridge.rails.rwa_rail import RWARail, RWA_LTV_BPS
from blockchain.bridge.wallet_manager import WalletManager, Chain

log = structlog.get_logger(__name__)

# ── TRANSACTION ROUTING — minimum-rail paths for common scenarios ──────
#
# SINGLE RAIL (fastest — skip waterfall entirely):
#   Cash-only:       cash.reserve()                    -> cash.settle()           ~50ms
#   USDC-only:       crypto.reserve(USDC)              -> direct transfer         ~200ms
#   BTC-only:        crypto.reserve(BTC)               -> Jupiter swap->USDC      ~500ms
#   Bank-only:       bank.reserve()                    -> ACH/wire               ~300ms + 1-3 days
#   Stock-only:      brokerage.reserve()               -> escrow->T+1 throughput  ~200ms + T+1
#   RWA-only:        rwa.reserve()                     -> redeem->USDC           ~300ms + T+1-3
#
# TWO RAILS (parallel — still fast):
#   Cash + USDC:     gather(cash, crypto)              -> parallel settle         ~200ms
#   Cash + Stock:    gather(cash, brokerage)            -> parallel settle         ~200ms
#   USDC + BTC:      gather(crypto x2)                 -> swap BTC, direct USDC   ~500ms
#   Bank + Crypto:   gather(bank, crypto)              -> parallel settle         ~400ms
#
# THREE+ RAILS (full waterfall):
#   Any combination: gather(all enabled rails)         -> parallel settle         ~400ms-1s
#
# RWA HANDLING:
#   USDY/OUSG:       Treated same as stablecoin for fast path (90%+ LTV)
#   Centrifuge:      Falls to waterfall (epoch-based redemption)

# Fast-path rail identifiers for _try_fast_path
_FAST_PATH_CRYPTO_SYMBOLS = {"USDC", "USDT", "BTC", "ETH", "SOL"}
_FAST_PATH_STABLECOINS = {"USDC", "USDT"}

# ── Waterfall priority tiers ────────────────────────────────────────────

class AssetTier(IntEnum):
    CASH = 0
    BANK_CASH = 1         # Linked bank account funds — 100% LTV
    STABLECOIN = 2        # USDC, USDT — 95% LTV
    RWA_TREASURY = 3      # OUSG, USDY, BUIDL — 90% LTV (yield-bearing!)
    MAJOR_CRYPTO = 4      # BTC, ETH — 65% LTV
    BLUE_CHIP_STOCK = 5   # AAPL, MSFT, etc. — 75% LTV
    RWA_CREDIT = 6        # Centrifuge senior tranche — 80% LTV
    MID_CRYPTO = 7        # SOL, etc. — 50-65% LTV
    SECTOR_STOCK = 8      # Non-blue-chip equities — 60-70% LTV
    RWA_JUNIOR = 9        # Centrifuge junior tranche — 50% LTV
    ALT_CRYPTO = 10       # Everything else — 25-50% LTV


@dataclass
class AvailableAsset:
    """An asset available for collateral."""
    rail: str                # "cash", "crypto", "brokerage"
    symbol: str              # "USD", "USDC", "AAPL", etc.
    tier: AssetTier
    balance_raw: int         # Raw balance (cents for cash, smallest unit for crypto, cents for stocks)
    balance_usd_cents: int   # USD value in cents
    ltv_bps: int             # Effective LTV in basis points
    metadata: dict[str, Any] # Rail-specific metadata (mint, sector, shares, etc.)


# ── Allocation constraints ──────────────────────────────────────────────
MAX_SINGLE_HOLDING_PCT = 50     # Max 50% of any single holding
MAX_CRYPTO_ASSETS = 3           # Max 3 crypto assets per authorization
MAX_STOCK_POSITIONS = 5         # Max 5 stock positions per authorization

# Stablecoins
STABLECOINS = {"USDC", "USDT"}
# Major crypto
MAJOR_CRYPTO = {"BTC", "ETH"}
# Mid-cap crypto
MID_CRYPTO = {"SOL"}

# Blue chip tickers (imported from brokerage rail)
from blockchain.bridge.rails.brokerage_rail import BLUE_CHIP_TICKERS


class UnifiedCollateralManager:
    """
    Single entry point for all collateral operations across all asset rails.
    Replaces the placeholder in CollateralService.
    """

    def __init__(
        self,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        cash_rail: CashRail,
        config: BlockchainConfig,
        bank_rail: Optional[BankRail] = None,
        multi_brokerage_rail: Optional[MultiBrokerageRail] = None,
        rwa_rail: Optional[RWARail] = None,
        wallet_manager: Optional[WalletManager] = None,
    ) -> None:
        self.crypto = crypto_rail
        self.brokerage = brokerage_rail
        self.cash = cash_rail
        self.config = config
        self.bank = bank_rail
        self.multi_brokerage = multi_brokerage_rail
        self.rwa = rwa_rail
        self.wallets = wallet_manager

    # ── Reserve ─────────────────────────────────────────────────────────

    async def reserve_collateral(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
        preferred_assets: Optional[list[str]] = None,
        user_wallet: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Waterfall allocation across all rails.

        Priority order:
        1. Cash (if available, instant)
        2. Stablecoins USDC -> USDT (95% LTV)
        3. BTC/ETH (65% LTV)
        4. Blue chip stocks (75% LTV, market hours only)
        5. Mid-cap crypto (50-65% LTV)
        6. Sector stocks (60-70% LTV)
        7. Alt crypto (25-50% LTV)

        Returns:
            dict with reservations list, total_reserved_cents, health_factor, tx_signatures.
        """
        log.info(
            "reserve_collateral_start",
            user_id=user_id,
            auth_id=auth_id,
            usd_amount_cents=usd_amount_cents,
        )

        # FAST PATH: If user specifies a single preferred asset type, skip the full waterfall
        fast_result = await self._try_fast_path(
            user_id, auth_id, usd_amount_cents, preferred_assets, user_wallet,
        )
        if fast_result is not None:
            return fast_result

        # FULL WATERFALL: Only if fast path doesn't cover it
        # Gather available assets across all rails
        available = await self._gather_available_assets(user_id, user_wallet)

        # Apply preference ordering if specified
        if preferred_assets:
            available = self._apply_preferences(available, preferred_assets)

        # Waterfall allocate
        allocations = self._waterfall_allocate(usd_amount_cents, available)

        if not allocations:
            log.warning("insufficient_collateral", user_id=user_id, needed=usd_amount_cents)
            return {
                "reservations": [],
                "total_reserved_cents": 0,
                "shortfall_cents": usd_amount_cents,
                "health_factor": 0.0,
                "tx_signatures": [],
                "status": "insufficient_collateral",
            }

        # FIX: Execute reservations across all rails IN PARALLEL via asyncio.gather
        # instead of sequentially.  Each rail reservation is independent.
        reservation_coros = [
            self._execute_reservation(
                user_id=user_id,
                auth_id=auth_id,
                allocation=alloc,
                user_wallet=user_wallet,
            )
            for alloc in allocations
        ]

        reservation_results = await asyncio.gather(
            *reservation_coros, return_exceptions=True
        )

        reservations: list[dict[str, Any]] = []
        tx_signatures: list[str] = []
        total_reserved_cents = 0

        for alloc, result in zip(allocations, reservation_results):
            if isinstance(result, Exception):
                log.exception(
                    "reservation_failed",
                    rail=alloc["rail"],
                    asset=alloc["symbol"],
                    error=str(result),
                )
                continue
            reservations.append(result)
            total_reserved_cents += alloc["amount_cents"]
            if result.get("tx_sig"):
                tx_signatures.append(result["tx_sig"])

        # Calculate health factor
        total_adjusted = sum(
            (r.get("value_usd_cents", 0) * r.get("ltv_bps", 0)) // 10000
            for r in reservations
        )
        health_factor = total_adjusted / max(usd_amount_cents, 1)

        shortfall = max(0, usd_amount_cents - total_reserved_cents)

        log.info(
            "reserve_collateral_done",
            user_id=user_id,
            auth_id=auth_id,
            total_reserved_cents=total_reserved_cents,
            health_factor=round(health_factor, 4),
            reservation_count=len(reservations),
            shortfall_cents=shortfall,
        )

        return {
            "reservations": reservations,
            "total_reserved_cents": total_reserved_cents,
            "shortfall_cents": shortfall,
            "health_factor": round(health_factor, 4),
            "tx_signatures": tx_signatures,
            "status": "reserved" if shortfall == 0 else "partial",
        }

    # ── Release ─────────────────────────────────────────────────────────

    async def release_collateral(
        self,
        reservation_ids: list[dict[str, Any]],
        reason: str,
    ) -> dict[str, Any]:
        """
        Release all reservations across all rails.

        Args:
            reservation_ids: List of dicts with {rail, reservation_id, ...} from reserve response.
            reason: Reason for release (e.g., "auth_declined", "auth_expired").
        """
        log.info("release_collateral", count=len(reservation_ids), reason=reason)

        # FIX: Release all reservations in parallel
        async def _release_one(res: dict[str, Any]) -> dict[str, Any]:
            rail = res.get("rail", "")
            rid = res.get("reservation_id", res.get("auth_id", ""))
            if rail == "cash":
                return await self.cash.release(rid)
            elif rail == "bank":
                return await self.bank.release(rid)
            elif rail == "crypto":
                user_wallet = res.get("user_wallet", "")
                return await self.crypto.release(user_wallet, rid)
            elif rail == "rwa":
                return await self.rwa.release(rid)
            elif rail == "brokerage":
                return await self.brokerage.release(rid)
            else:
                raise ValueError(f"Unknown rail: {rail}")

        release_results = await asyncio.gather(
            *[_release_one(res) for res in reservation_ids],
            return_exceptions=True,
        )

        results: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        for res, result in zip(reservation_ids, release_results):
            if isinstance(result, Exception):
                rail = res.get("rail", "")
                rid = res.get("reservation_id", res.get("auth_id", ""))
                log.exception("release_failed", rail=rail, reservation_id=rid, error=str(result))
                errors.append({"rail": rail, "reservation_id": rid, "error": str(result)})
            else:
                results.append(result)

        return {
            "released": results,
            "errors": errors,
            "reason": reason,
        }

    # ── Settle ──────────────────────────────────────────────────────────

    async def settle_collateral(
        self,
        reservation_ids: list[dict[str, Any]],
        credit_position_id: str,
    ) -> dict[str, Any]:
        """Settle all reservations — triggers sells/swaps as needed."""
        log.info(
            "settle_collateral",
            count=len(reservation_ids),
            credit_position_id=credit_position_id,
        )

        # FIX: Settle all reservations in parallel
        async def _settle_one(res: dict[str, Any]) -> dict[str, Any]:
            rail = res.get("rail", "")
            rid = res.get("reservation_id", res.get("auth_id", ""))
            if rail == "cash":
                return {"rail": "cash", "status": "settled", "reservation_id": rid}
            elif rail == "bank":
                return {"rail": "bank", "status": "settled", "reservation_id": rid}
            elif rail == "crypto":
                user_wallet = res.get("user_wallet", "")
                return await self.crypto.settle(user_wallet, rid, credit_position_id)
            elif rail == "rwa":
                return await self.rwa.settle(rid, credit_position_id)
            elif rail == "brokerage":
                return await self.brokerage.settle(rid, credit_position_id)
            else:
                raise ValueError(f"Unknown rail: {rail}")

        settle_results = await asyncio.gather(
            *[_settle_one(res) for res in reservation_ids],
            return_exceptions=True,
        )

        results: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        for res, result in zip(reservation_ids, settle_results):
            if isinstance(result, Exception):
                rail = res.get("rail", "")
                rid = res.get("reservation_id", res.get("auth_id", ""))
                log.exception("settle_failed", rail=rail, reservation_id=rid, error=str(result))
                errors.append({"rail": rail, "reservation_id": rid, "error": str(result)})
            else:
                results.append(result)

        return {
            "settled": results,
            "errors": errors,
            "credit_position_id": credit_position_id,
        }

    # ── Margin check ────────────────────────────────────────────────────

    async def check_margin(
        self,
        user_id: str,
        user_wallet: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Unified health factor across all rails.

        health_factor = total_adjusted_collateral / total_debt
        Values > 1.0 are healthy. < 1.0 means under-collateralized.
        """
        # FIX: Fetch brokerage margin AND cash balance in parallel
        # (previously cash balance was fetched sequentially after brokerage)
        tasks = [
            self.brokerage.check_margin(user_id),
            self.cash.get_balance(user_id),
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        brokerage_margin = results[0] if not isinstance(results[0], Exception) else {}
        cash_balance = results[1] if not isinstance(results[1], Exception) else 0

        total_collateral_cents = 0
        total_adjusted_cents = 0

        # Brokerage component
        if isinstance(brokerage_margin, dict):
            total_collateral_cents += brokerage_margin.get("total_collateral_cents", 0)
            total_adjusted_cents += brokerage_margin.get("total_adjusted_cents", 0)

        # Cash component (always 100% LTV)
        if isinstance(cash_balance, int) and cash_balance > 0:
            total_collateral_cents += cash_balance
            total_adjusted_cents += cash_balance

        health_factor = total_adjusted_cents / max(total_collateral_cents, 1) if total_collateral_cents > 0 else 0.0

        return {
            "health_factor": round(health_factor, 4),
            "healthy": health_factor >= 1.0,
            "total_collateral_cents": total_collateral_cents,
            "total_adjusted_cents": total_adjusted_cents,
            "brokerage": brokerage_margin if isinstance(brokerage_margin, dict) else {},
        }

    # ── Spending power ──────────────────────────────────────────────────

    async def calculate_spending_power(
        self,
        user_id: str,
        user_wallet: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Total spending power = cash + crypto_eligible + stock_eligible + uncollateralized_credit.

        Applies proper LTV, haircuts, and freshness discounts.
        """
        available = await self._gather_available_assets(user_id, user_wallet)

        cash_power = 0
        bank_power = 0
        crypto_power = 0
        stock_power = 0
        rwa_power = 0
        breakdown: list[dict[str, Any]] = []

        for asset in available:
            eligible_cents = (asset.balance_usd_cents * asset.ltv_bps) // 10000

            entry = {
                "symbol": asset.symbol,
                "rail": asset.rail,
                "balance_usd_cents": asset.balance_usd_cents,
                "ltv_bps": asset.ltv_bps,
                "eligible_cents": eligible_cents,
            }
            breakdown.append(entry)

            if asset.rail == "cash":
                cash_power += eligible_cents
            elif asset.rail == "bank":
                bank_power += eligible_cents
            elif asset.rail == "crypto":
                crypto_power += eligible_cents
            elif asset.rail == "rwa":
                rwa_power += eligible_cents
            elif asset.rail == "brokerage":
                stock_power += eligible_cents

        total = cash_power + bank_power + crypto_power + stock_power + rwa_power

        return {
            "total_spending_power_cents": total,
            "cash_cents": cash_power,
            "bank_cents": bank_power,
            "crypto_cents": crypto_power,
            "stock_cents": stock_power,
            "rwa_cents": rwa_power,
            "breakdown": breakdown,
        }

    # ── Private: fast path ─────────────────────────────────────────────

    async def _try_fast_path(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
        preferred_assets: Optional[list[str]],
        user_wallet: Optional[str],
    ) -> Optional[dict[str, Any]]:
        """
        Attempt single-rail reservation without gathering all assets.

        Returns None if fast path can't cover the full amount (falls through
        to the full waterfall).  This is a pure optimization — the returned
        dict has the same shape as ``reserve_collateral``'s normal return.
        """
        if not preferred_assets or len(preferred_assets) != 1:
            return None

        preferred = preferred_assets[0].upper()

        # ── A. Cash-only (~50 ms) ────────────────────────────────────────
        if preferred in ("USD", "CASH"):
            return await self._fast_path_cash(user_id, auth_id, usd_amount_cents)

        # ── B. Stablecoin-only (~200 ms) ─────────────────────────────────
        if preferred in _FAST_PATH_STABLECOINS:
            return await self._fast_path_crypto(
                user_id, auth_id, usd_amount_cents, preferred, user_wallet,
            )

        # ── C. Crypto-only (~200 ms) ─────────────────────────────────────
        if preferred in _FAST_PATH_CRYPTO_SYMBOLS:
            return await self._fast_path_crypto(
                user_id, auth_id, usd_amount_cents, preferred, user_wallet,
            )

        # ── D. Bank-only (~150 ms) ───────────────────────────────────────
        if preferred == "BANK" and self.bank and self.config.USE_BANK_RAIL:
            return await self._fast_path_bank(user_id, auth_id, usd_amount_cents)

        # ── E. Brokerage-only (single ticker, ~200 ms) ───────────────────
        # If the preferred asset isn't a known crypto/cash/bank symbol,
        # treat it as a stock ticker.
        if preferred not in _FAST_PATH_CRYPTO_SYMBOLS and preferred not in (
            "USD", "CASH", "BANK", "BANK_USD",
        ):
            return await self._fast_path_brokerage(
                user_id, auth_id, usd_amount_cents, preferred,
            )

        return None

    # ── Fast path: cash ──────────────────────────────────────────────────

    async def _fast_path_cash(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
    ) -> Optional[dict[str, Any]]:
        """Reserve from cash rail only.  Returns None if insufficient."""
        try:
            cash_balance = await self.cash.get_balance(user_id)
        except Exception:
            log.warning("fast_path_cash_balance_failed", user_id=user_id)
            return None

        # Cash has 100 % LTV
        if cash_balance < usd_amount_cents:
            log.debug(
                "fast_path_cash_insufficient",
                available=cash_balance,
                needed=usd_amount_cents,
            )
            return None

        try:
            result = await self.cash.reserve(
                user_id=user_id,
                auth_id=auth_id,
                amount_cents=usd_amount_cents,
            )
        except Exception:
            log.warning("fast_path_cash_reserve_failed", user_id=user_id)
            return None

        result["value_usd_cents"] = usd_amount_cents
        result["ltv_bps"] = CashRail.LTV_BPS
        result["auth_id"] = auth_id
        result["user_wallet"] = ""

        log.info(
            "fast_path_cash_reserved",
            user_id=user_id,
            auth_id=auth_id,
            amount_cents=usd_amount_cents,
        )

        return {
            "reservations": [result],
            "total_reserved_cents": usd_amount_cents,
            "shortfall_cents": 0,
            "health_factor": 1.0,
            "tx_signatures": [result["tx_sig"]] if result.get("tx_sig") else [],
            "status": "reserved",
            "fast_path": "cash_only",
        }

    # ── Fast path: crypto (stablecoin / major / mid) ─────────────────────

    async def _fast_path_crypto(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
        symbol: str,
        user_wallet: Optional[str],
    ) -> Optional[dict[str, Any]]:
        """Reserve from a single crypto asset.  Returns None if insufficient."""
        if not (user_wallet and self.config.BLOCKCHAIN_ENABLED):
            return None

        mint_map = {
            "USDC": self.config.USDC_MINT,
            "USDT": self.config.USDT_MINT,
            "BTC": self.config.WBTC_MINT,
            "ETH": self.config.WETH_MINT,
            "SOL": self.config.WSOL_MINT,
        }

        mint = mint_map.get(symbol)
        if not mint:
            return None

        try:
            balance = await self.crypto.get_balance(user_wallet, mint)
        except Exception:
            log.warning("fast_path_crypto_balance_failed", symbol=symbol)
            return None

        if balance <= 0:
            return None

        # Convert balance to USD cents (stablecoins have 6 decimals)
        if symbol in _FAST_PATH_STABLECOINS:
            balance_usd_cents = balance // 10_000
        else:
            balance_usd_cents = balance  # Assumed already in cents for non-stablecoins

        ltv_bps = CryptoRail.get_ltv_bps(symbol)
        eligible_cents = (balance_usd_cents * ltv_bps) // 10000

        # Apply max-50%-of-holding constraint
        max_from_holding = (balance_usd_cents * MAX_SINGLE_HOLDING_PCT) // 100
        eligible_cents = min(eligible_cents, (max_from_holding * ltv_bps) // 10000)

        if eligible_cents < usd_amount_cents:
            log.debug(
                "fast_path_crypto_insufficient",
                symbol=symbol,
                eligible=eligible_cents,
                needed=usd_amount_cents,
            )
            return None

        # Back-calculate collateral needed
        collateral_needed = (usd_amount_cents * 10000 + ltv_bps - 1) // ltv_bps

        try:
            result = await self.crypto.reserve(
                user_pubkey=user_wallet,
                auth_id=auth_id,
                asset_symbol=symbol,
                quantity=collateral_needed,
                value_usd_cents=usd_amount_cents,
            )
        except Exception:
            log.warning("fast_path_crypto_reserve_failed", symbol=symbol)
            return None

        result["value_usd_cents"] = usd_amount_cents
        result["ltv_bps"] = ltv_bps
        result["auth_id"] = auth_id
        result["user_wallet"] = user_wallet or ""

        log.info(
            "fast_path_crypto_reserved",
            user_id=user_id,
            auth_id=auth_id,
            symbol=symbol,
            amount_cents=usd_amount_cents,
        )

        return {
            "reservations": [result],
            "total_reserved_cents": usd_amount_cents,
            "shortfall_cents": 0,
            "health_factor": round(eligible_cents / max(usd_amount_cents, 1), 4),
            "tx_signatures": [result["tx_sig"]] if result.get("tx_sig") else [],
            "status": "reserved",
            "fast_path": f"{symbol.lower()}_only",
        }

    # ── Fast path: bank ──────────────────────────────────────────────────

    async def _fast_path_bank(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
    ) -> Optional[dict[str, Any]]:
        """Reserve from bank rail only.  Returns None if insufficient."""
        if not self.bank:
            return None

        try:
            bank_balance = await self.bank.get_balance(user_id)
        except Exception:
            log.warning("fast_path_bank_balance_failed", user_id=user_id)
            return None

        ltv_bps = BankRail.LTV_BPS
        eligible_cents = (bank_balance * ltv_bps) // 10000

        if eligible_cents < usd_amount_cents:
            log.debug(
                "fast_path_bank_insufficient",
                available=bank_balance,
                eligible=eligible_cents,
                needed=usd_amount_cents,
            )
            return None

        try:
            result = await self.bank.reserve(
                user_id=user_id,
                auth_id=auth_id,
                amount_cents=usd_amount_cents,
            )
        except Exception:
            log.warning("fast_path_bank_reserve_failed", user_id=user_id)
            return None

        result["value_usd_cents"] = usd_amount_cents
        result["ltv_bps"] = ltv_bps
        result["auth_id"] = auth_id
        result["user_wallet"] = ""

        log.info(
            "fast_path_bank_reserved",
            user_id=user_id,
            auth_id=auth_id,
            amount_cents=usd_amount_cents,
        )

        return {
            "reservations": [result],
            "total_reserved_cents": usd_amount_cents,
            "shortfall_cents": 0,
            "health_factor": 1.0,
            "tx_signatures": [result["tx_sig"]] if result.get("tx_sig") else [],
            "status": "reserved",
            "fast_path": "bank_only",
        }

    # ── Fast path: brokerage (single ticker) ─────────────────────────────

    async def _fast_path_brokerage(
        self,
        user_id: str,
        auth_id: str,
        usd_amount_cents: int,
        ticker: str,
    ) -> Optional[dict[str, Any]]:
        """Reserve from a single brokerage position.  Returns None if insufficient."""
        if not self.config.USE_BROKERAGE_RAIL:
            return None

        # Fetch the single position
        try:
            if self.multi_brokerage and self.config.USE_MULTI_BROKERAGE:
                positions = await self.multi_brokerage.get_all_positions(user_id)
            else:
                positions = await self.brokerage.get_positions(user_id)
        except Exception:
            log.warning("fast_path_brokerage_fetch_failed", ticker=ticker)
            return None

        # Find the matching ticker
        target_pos = None
        for pos in positions:
            sym = pos.get("ticker", pos.get("symbol", "")).upper()
            if sym == ticker:
                target_pos = pos
                break

        if not target_pos:
            return None

        shares = float(target_pos.get("shares", target_pos.get("qty", 0)))
        market_value_cents = int(
            float(target_pos.get("market_value_usd", target_pos.get("market_value", 0))) * 100
        )
        sector = target_pos.get("sector", "technology")
        price = float(target_pos.get("current_price", 0))

        if shares <= 0 or market_value_cents <= 0:
            return None

        ltv_bps = BrokerageRail.get_ltv_bps(ticker, sector)

        # Apply max-50%-of-holding constraint
        max_from_holding = (market_value_cents * MAX_SINGLE_HOLDING_PCT) // 100
        eligible_cents = (max_from_holding * ltv_bps) // 10000

        if eligible_cents < usd_amount_cents:
            log.debug(
                "fast_path_brokerage_insufficient",
                ticker=ticker,
                eligible=eligible_cents,
                needed=usd_amount_cents,
            )
            return None

        # Back-calculate collateral and shares needed
        collateral_needed_cents = (usd_amount_cents * 10000 + ltv_bps - 1) // ltv_bps
        if price > 0:
            shares_needed = (collateral_needed_cents / 100) / price
            shares_needed = min(shares_needed, shares * MAX_SINGLE_HOLDING_PCT / 100)
        else:
            shares_needed = shares * MAX_SINGLE_HOLDING_PCT / 100

        try:
            result = await self.brokerage.reserve(
                user_id=user_id,
                auth_id=auth_id,
                ticker=ticker,
                shares=round(shares_needed, 6),
                value_usd_cents=usd_amount_cents,
                sector=sector,
            )
        except Exception:
            log.warning("fast_path_brokerage_reserve_failed", ticker=ticker)
            return None

        result["value_usd_cents"] = usd_amount_cents
        result["ltv_bps"] = ltv_bps
        result["auth_id"] = auth_id
        result["user_wallet"] = ""

        log.info(
            "fast_path_brokerage_reserved",
            user_id=user_id,
            auth_id=auth_id,
            ticker=ticker,
            amount_cents=usd_amount_cents,
        )

        return {
            "reservations": [result],
            "total_reserved_cents": usd_amount_cents,
            "shortfall_cents": 0,
            "health_factor": round(eligible_cents / max(usd_amount_cents, 1), 4),
            "tx_signatures": [result["tx_sig"]] if result.get("tx_sig") else [],
            "status": "reserved",
            "fast_path": "brokerage_only",
        }

    # ── Transaction classification ───────────────────────────────────────

    @staticmethod
    def _classify_transaction_type(reservations: list[dict[str, Any]]) -> str:
        """Classify the transaction for settlement routing."""
        rails_used = {r.get("rail") for r in reservations}
        if rails_used == {"cash"}:
            return "cash_only"
        if rails_used == {"crypto"}:
            symbols = {r.get("symbol", r.get("asset", "")).upper() for r in reservations}
            if symbols <= {"USDC", "USDT"}:
                return "stablecoin_only"
            return "crypto_only"
        if rails_used == {"brokerage"}:
            return "stock_only"
        if rails_used == {"bank"}:
            return "bank_only"
        if rails_used == {"rwa"}:
            return "rwa_only"
        if len(rails_used) == 2:
            return "dual_rail"
        return "multi_rail"

    # ── Private: gather assets ──────────────────────────────────────────

    async def _gather_available_assets(
        self,
        user_id: str,
        user_wallet: Optional[str],
    ) -> list[AvailableAsset]:
        """Collect all available assets across rails, sorted by waterfall priority.

        FIX: All rail balance fetches now run in parallel via asyncio.gather()
        instead of sequentially.  This reduces gather latency from
        sum(all_latencies) to max(all_latencies).
        """
        assets: list[AvailableAsset] = []

        # Build coroutines for all rails in parallel
        async def _fetch_cash() -> list[AvailableAsset]:
            result: list[AvailableAsset] = []
            try:
                cash_balance = await self.cash.get_balance(user_id)
                if cash_balance > 0:
                    result.append(AvailableAsset(
                        rail="cash",
                        symbol="USD",
                        tier=AssetTier.CASH,
                        balance_raw=cash_balance,
                        balance_usd_cents=cash_balance,
                        ltv_bps=CashRail.LTV_BPS,
                        metadata={},
                    ))
            except Exception:
                log.warning("cash_balance_unavailable", user_id=user_id)
            return result

        async def _fetch_bank() -> list[AvailableAsset]:
            result: list[AvailableAsset] = []
            if not (self.bank and self.config.USE_BANK_RAIL):
                return result
            try:
                bank_balance = await self.bank.get_balance(user_id)
                if bank_balance > 0:
                    result.append(AvailableAsset(
                        rail="bank",
                        symbol="BANK_USD",
                        tier=AssetTier.BANK_CASH,
                        balance_raw=bank_balance,
                        balance_usd_cents=bank_balance,
                        ltv_bps=BankRail.LTV_BPS,
                        metadata={},
                    ))
            except Exception:
                log.warning("bank_balance_unavailable", user_id=user_id)
            return result

        async def _fetch_crypto() -> list[AvailableAsset]:
            result: list[AvailableAsset] = []
            if not (user_wallet and self.config.BLOCKCHAIN_ENABLED):
                return result
            mint_map = {
                "USDC": self.config.USDC_MINT,
                "USDT": self.config.USDT_MINT,
                "BTC": self.config.WBTC_MINT,
                "ETH": self.config.WETH_MINT,
                "SOL": self.config.WSOL_MINT,
            }

            # Batch fetch all crypto balances in a single RPC call
            try:
                balances = await self.crypto.get_balances(
                    user_wallet, list(mint_map.values())
                )
            except Exception:
                # Fallback to individual balance checks
                balances = {}
                for sym, mint in mint_map.items():
                    try:
                        balances[mint] = await self.crypto.get_balance(user_wallet, mint)
                    except Exception:
                        balances[mint] = 0

            for symbol, mint in mint_map.items():
                balance = balances.get(mint, 0)
                if balance <= 0:
                    continue
                if symbol in STABLECOINS:
                    usd_cents = balance // 10_000
                    tier = AssetTier.STABLECOIN
                elif symbol in MAJOR_CRYPTO:
                    usd_cents = balance
                    tier = AssetTier.MAJOR_CRYPTO
                elif symbol in MID_CRYPTO:
                    usd_cents = balance
                    tier = AssetTier.MID_CRYPTO
                else:
                    usd_cents = balance
                    tier = AssetTier.ALT_CRYPTO

                ltv_bps = CryptoRail.get_ltv_bps(symbol)
                result.append(AvailableAsset(
                    rail="crypto",
                    symbol=symbol,
                    tier=tier,
                    balance_raw=balance,
                    balance_usd_cents=usd_cents,
                    ltv_bps=ltv_bps,
                    metadata={"mint": mint, "wallet": user_wallet},
                ))
            return result

        async def _fetch_rwa() -> list[AvailableAsset]:
            result: list[AvailableAsset] = []
            if not (self.rwa and self.config.USE_RWA_RAIL):
                return result
            evm_address = None
            if self.wallets:
                for chain in (Chain.ETHEREUM, Chain.POLYGON, Chain.BASE, Chain.ARBITRUM):
                    evm_address = self.wallets.get_primary_wallet(user_id, chain)
                    if evm_address:
                        break
            if not evm_address:
                return result
            try:
                rwa_positions = await self.rwa.get_positions(user_id, evm_address)
                for pos in rwa_positions:
                    symbol = pos.get("symbol", "")
                    value_usd_cents = pos.get("value_usd_cents", 0)
                    ltv_bps = pos.get("ltv_bps", RWARail.get_ltv_bps(symbol))

                    if value_usd_cents <= 0:
                        continue

                    symbol_upper = symbol.upper()
                    if symbol_upper in ("OUSG", "USDY", "BUIDL", "TREASURY"):
                        tier = AssetTier.RWA_TREASURY
                    elif symbol_upper == "SENIOR":
                        tier = AssetTier.RWA_CREDIT
                    elif symbol_upper == "JUNIOR":
                        tier = AssetTier.RWA_JUNIOR
                    else:
                        tier = AssetTier.RWA_CREDIT

                    result.append(AvailableAsset(
                        rail="rwa",
                        symbol=symbol,
                        tier=tier,
                        balance_raw=pos.get("balance_raw", pos.get("balance", 0)),
                        balance_usd_cents=value_usd_cents,
                        ltv_bps=ltv_bps,
                        metadata={
                            "source": pos.get("source", ""),
                            "evm_address": evm_address,
                            "contract": pos.get("contract", ""),
                            "pool_id": pos.get("pool_id", ""),
                        },
                    ))
            except Exception:
                log.warning("rwa_positions_unavailable", user_id=user_id)
            return result

        async def _fetch_brokerage() -> list[AvailableAsset]:
            result: list[AvailableAsset] = []
            if self.multi_brokerage and self.config.USE_MULTI_BROKERAGE:
                try:
                    positions = await self.multi_brokerage.get_all_positions(user_id)
                    for pos in positions:
                        ticker = pos.get("ticker", "")
                        shares = float(pos.get("shares", 0))
                        market_value_cents = int(float(pos.get("market_value_usd", 0)) * 100)
                        sector = pos.get("sector", "technology")

                        if shares > 0 and market_value_cents > 0:
                            is_blue_chip = ticker.upper() in BLUE_CHIP_TICKERS
                            tier = AssetTier.BLUE_CHIP_STOCK if is_blue_chip else AssetTier.SECTOR_STOCK
                            ltv_bps = BrokerageRail.get_ltv_bps(ticker, sector)

                            result.append(AvailableAsset(
                                rail="brokerage",
                                symbol=ticker,
                                tier=tier,
                                balance_raw=int(shares * 10000),
                                balance_usd_cents=market_value_cents,
                                ltv_bps=ltv_bps,
                                metadata={
                                    "shares": shares,
                                    "sector": sector,
                                    "current_price": float(pos.get("current_price", 0)),
                                    "source": pos.get("source", ""),
                                    "tradeable": pos.get("tradeable", True),
                                },
                            ))
                except Exception:
                    log.warning("multi_brokerage_positions_unavailable", user_id=user_id)
            elif self.config.USE_BROKERAGE_RAIL:
                try:
                    positions = await self.brokerage.get_positions(user_id)
                    for pos in positions:
                        ticker = pos.get("symbol", "")
                        shares = float(pos.get("qty", 0))
                        market_value_cents = int(float(pos.get("market_value", 0)) * 100)
                        sector = pos.get("sector", "technology")

                        if shares > 0 and market_value_cents > 0:
                            is_blue_chip = ticker.upper() in BLUE_CHIP_TICKERS
                            tier = AssetTier.BLUE_CHIP_STOCK if is_blue_chip else AssetTier.SECTOR_STOCK
                            ltv_bps = BrokerageRail.get_ltv_bps(ticker, sector)

                            result.append(AvailableAsset(
                                rail="brokerage",
                                symbol=ticker,
                                tier=tier,
                                balance_raw=int(shares * 10000),
                                balance_usd_cents=market_value_cents,
                                ltv_bps=ltv_bps,
                                metadata={
                                    "shares": shares,
                                    "sector": sector,
                                    "current_price": float(pos.get("current_price", 0)),
                                },
                            ))
                except Exception:
                    log.warning("brokerage_positions_unavailable", user_id=user_id)
            return result

        # FIX: Run ALL rail fetches in parallel
        results = await asyncio.gather(
            _fetch_cash(),
            _fetch_bank(),
            _fetch_crypto(),
            _fetch_rwa(),
            _fetch_brokerage(),
        )
        for rail_assets in results:
            assets.extend(rail_assets)

        # Sort by waterfall tier priority
        assets.sort(key=lambda a: a.tier)
        return assets

    def _waterfall_allocate(
        self,
        amount_cents: int,
        available_assets: list[AvailableAsset],
    ) -> list[dict[str, Any]]:
        """
        Greedy waterfall allocation.

        Constraints:
        - Max 50% of any single holding
        - Max 3 crypto assets
        - Max 5 stock positions
        """
        remaining = amount_cents
        allocations: list[dict[str, Any]] = []
        crypto_count = 0
        stock_count = 0

        for asset in available_assets:
            if remaining <= 0:
                break

            # Enforce per-rail limits
            if asset.rail == "crypto" and crypto_count >= MAX_CRYPTO_ASSETS:
                continue
            if asset.rail == "brokerage" and stock_count >= MAX_STOCK_POSITIONS:
                continue

            # Max 50% of any single holding
            max_from_holding = (asset.balance_usd_cents * MAX_SINGLE_HOLDING_PCT) // 100

            # How much collateral value can this asset cover?
            # We need: collateral_value * (ltv_bps / 10000) >= needed_coverage
            # So: collateral_value = needed_coverage * 10000 / ltv_bps
            if asset.ltv_bps <= 0:
                continue

            # The eligible amount (after LTV) from this asset
            eligible_cents = (max_from_holding * asset.ltv_bps) // 10000

            # How much of the remaining amount can this cover?
            cover_amount = min(eligible_cents, remaining)

            if cover_amount <= 0:
                continue

            # Back-calculate how much raw collateral we need
            # collateral_needed_cents = cover_amount * 10000 / ltv_bps
            collateral_needed_cents = (cover_amount * 10000 + asset.ltv_bps - 1) // asset.ltv_bps

            alloc = {
                "rail": asset.rail,
                "symbol": asset.symbol,
                "tier": asset.tier,
                "amount_cents": cover_amount,
                "collateral_value_cents": collateral_needed_cents,
                "ltv_bps": asset.ltv_bps,
                "metadata": asset.metadata,
            }
            allocations.append(alloc)
            remaining -= cover_amount

            if asset.rail == "crypto":
                crypto_count += 1
            elif asset.rail == "brokerage":
                stock_count += 1

        return allocations

    @staticmethod
    def _apply_preferences(
        assets: list[AvailableAsset],
        preferred: list[str],
    ) -> list[AvailableAsset]:
        """Re-order assets so preferred symbols come first within each tier."""
        preferred_set = {s.upper() for s in preferred}

        def sort_key(a: AvailableAsset) -> tuple[int, int]:
            is_preferred = 0 if a.symbol.upper() in preferred_set else 1
            return (a.tier, is_preferred)

        return sorted(assets, key=sort_key)

    # ── Private: execute reservation ────────────────────────────────────

    async def _execute_reservation(
        self,
        user_id: str,
        auth_id: str,
        allocation: dict[str, Any],
        user_wallet: Optional[str],
    ) -> dict[str, Any]:
        """Execute a single reservation on the appropriate rail."""
        rail = allocation["rail"]
        symbol = allocation["symbol"]
        meta = allocation["metadata"]

        if rail == "cash":
            result = await self.cash.reserve(
                user_id=user_id,
                auth_id=auth_id,
                amount_cents=allocation["amount_cents"],
            )
        elif rail == "crypto":
            wallet = meta.get("wallet", user_wallet or "")
            result = await self.crypto.reserve(
                user_pubkey=wallet,
                auth_id=auth_id,
                asset_symbol=symbol,
                quantity=allocation["collateral_value_cents"],
                value_usd_cents=allocation["amount_cents"],
            )
        elif rail == "bank":
            result = await self.bank.reserve(
                user_id=user_id,
                auth_id=auth_id,
                amount_cents=allocation["amount_cents"],
            )
        elif rail == "rwa":
            evm_address = meta.get("evm_address", "")
            result = await self.rwa.reserve(
                user_id=user_id,
                auth_id=auth_id,
                token_symbol=symbol,
                amount_raw=allocation["collateral_value_cents"],
                value_usd_cents=allocation["amount_cents"],
                evm_address=evm_address,
            )
        elif rail == "brokerage":
            shares = meta.get("shares", 0)
            sector = meta.get("sector", "technology")
            # Calculate shares needed proportional to allocation
            price = meta.get("current_price", 0)
            if price > 0:
                shares_needed = (allocation["collateral_value_cents"] / 100) / price
                shares_needed = min(shares_needed, shares * MAX_SINGLE_HOLDING_PCT / 100)
            else:
                shares_needed = shares * MAX_SINGLE_HOLDING_PCT / 100

            result = await self.brokerage.reserve(
                user_id=user_id,
                auth_id=auth_id,
                ticker=symbol,
                shares=round(shares_needed, 6),
                value_usd_cents=allocation["amount_cents"],
                sector=sector,
            )
        else:
            raise ValueError(f"Unknown rail: {rail}")

        # Normalize output — propagate auth_id and user_wallet so
        # release_collateral / settle_collateral can pass them back to the rail.
        result["value_usd_cents"] = allocation["amount_cents"]
        result["ltv_bps"] = allocation["ltv_bps"]
        result["auth_id"] = auth_id
        result["user_wallet"] = user_wallet or ""
        return result
