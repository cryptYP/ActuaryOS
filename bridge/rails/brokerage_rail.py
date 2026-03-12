"""
Brokerage collateral rail — stock positions via Alpaca Markets API.

Handles reserve / release / settle for equity collateral with sector-based
LTV, blue-chip bonuses, and after-hours / weekend haircuts.
"""

from __future__ import annotations

import datetime as _dt
from enum import IntEnum
from typing import Any, Optional

import httpx
import structlog

from blockchain.bridge.config import BlockchainConfig

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from blockchain.bridge.privacy import PrivacyLayer

log = structlog.get_logger(__name__)


def _mask(value: str, keep_start: int = 4, keep_end: int = 4) -> str:
    """Mask sensitive string: 'abcdef1234' -> 'abcd...1234'"""
    if not value or len(value) <= keep_start + keep_end:
        return "***"
    return f"{value[:keep_start]}...{value[-keep_end:]}"


def _magnitude(cents: int) -> str:
    """Convert cents to order of magnitude: 50000 -> '$100-$1K'"""
    usd = cents / 100
    if usd < 10: return "<$10"
    if usd < 100: return "$10-$100"
    if usd < 1000: return "$100-$1K"
    if usd < 10000: return "$1K-$10K"
    if usd < 100000: return "$10K-$100K"
    return ">$100K"


def _hash_id(value: str) -> str:
    """Hash a user_id for logging — irreversible but consistent."""
    import hashlib
    return hashlib.sha256(value.encode()).hexdigest()[:12]

# ── LTV by sector (basis points) ────────────────────────────────────────
SECTOR_LTV_BPS: dict[str, int] = {
    "technology": 7500,
    "healthcare": 7000,
    "financials": 7000,
    "consumer_discretionary": 6500,
    "consumer_staples": 7000,
    "industrials": 6500,
    "energy": 6000,
    "utilities": 7000,
    "real_estate": 6000,
    "materials": 6000,
    "communication_services": 6500,
}

BLUE_CHIP_TICKERS: frozenset[str] = frozenset(
    {"AAPL", "AMZN", "GOOG", "GOOGL", "META", "MSFT", "NFLX", "NVDA", "TSLA"}
)

BLUE_CHIP_BONUS_BPS = 500
AFTER_HOURS_HAIRCUT_BPS = 500
WEEKEND_HAIRCUT_BPS = 500

# US market hours in ET
_MARKET_OPEN_HOUR = 9   # 9:30 ET
_MARKET_OPEN_MIN = 30
_MARKET_CLOSE_HOUR = 16  # 4:00 PM ET


class ReservationStatus(IntEnum):
    ACTIVE = 0
    RELEASED = 1
    SETTLED = 2


class BrokerageRail:
    """Stock collateral rail backed by Alpaca Markets brokerage API."""

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy
        # In-memory reservation ledger (production: use persistent store)
        self._reservations: dict[str, dict[str, Any]] = {}

    # ── lifecycle ───────────────────────────────────────────────────────

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(
                base_url=self._config.ALPACA_BASE_URL,
                headers={
                    "APCA-API-KEY-ID": self._config.ALPACA_API_KEY,
                    "APCA-API-SECRET-KEY": self._config.ALPACA_API_SECRET,
                },
                timeout=30.0,
            )
        return self._http

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()

    # ── public API ──────────────────────────────────────────────────────

    async def reserve(
        self,
        user_id: str,
        auth_id: str,
        ticker: str,
        shares: float,
        value_usd_cents: int,
        sector: str,
    ) -> dict[str, Any]:
        """
        Reserve stock collateral.

        The shares remain in the user's Alpaca account but are marked as
        pledged in our ledger (no actual transfer until settlement).
        """
        ltv_bps = self.get_ltv_bps(ticker, sector)

        reservation = {
            "rail": "brokerage",
            "reservation_id": auth_id,
            "user_id": user_id,
            "ticker": ticker,
            "shares": shares,
            "value_usd_cents": value_usd_cents,
            "sector": sector,
            "ltv_bps": ltv_bps,
            "status": ReservationStatus.ACTIVE,
            "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        }
        self._reservations[auth_id] = reservation

        # SECURITY: Log ticker and shares separately, never together.
        # Redact user_id to hash.
        log.info(
            "brokerage_reserve",
            user_id=_hash_id(user_id),
            auth_id=auth_id,
            value_magnitude=_magnitude(value_usd_cents),
            ltv_bps=ltv_bps,
        )
        log.info("brokerage_reserve_asset", ticker=_mask(ticker, 2, 0))
        log.info("brokerage_reserve_qty", shares=shares)

        return reservation

    async def release(self, reservation_id: str) -> dict[str, Any]:
        """Release a stock collateral reservation."""
        res = self._reservations.get(reservation_id)
        if res is None:
            raise ValueError(f"Reservation not found: {reservation_id}")
        if res["status"] != ReservationStatus.ACTIVE:
            raise ValueError(f"Cannot release reservation in status {res['status']}")

        res["status"] = ReservationStatus.RELEASED
        log.info("brokerage_release", reservation_id=reservation_id)

        return {
            "rail": "brokerage",
            "status": "released",
            "reservation_id": reservation_id,
        }

    async def settle(
        self,
        reservation_id: str,
        credit_position_id: str,
    ) -> dict[str, Any]:
        """
        Settle a stock reservation by escrowing equity value via Alpaca.

        Equity settlement is T+1, so this creates a short-term credit
        position until the value throughput completes.
        """
        res = self._reservations.get(reservation_id)
        if res is None:
            raise ValueError(f"Reservation not found: {reservation_id}")
        if res["status"] != ReservationStatus.ACTIVE:
            raise ValueError(f"Cannot settle reservation in status {res['status']}")

        # Execute equity escrow via brokerage
        order = await self.sell_shares(
            res["user_id"],
            res["ticker"],
            res["shares"],
        )

        res["status"] = ReservationStatus.SETTLED
        res["credit_position_id"] = credit_position_id
        res["sell_order_id"] = order.get("id")

        log.info(
            "brokerage_settle",
            reservation_id=reservation_id,
            credit_position_id=credit_position_id,
            order_id=order.get("id"),
        )

        return {
            "rail": "brokerage",
            "status": "settled",
            "reservation_id": reservation_id,
            "credit_position_id": credit_position_id,
            "sell_order": order,
            "settlement_type": "T+1",
        }

    async def check_margin(self, user_id: str) -> dict[str, Any]:
        """Check aggregate margin health for all brokerage reservations for a user."""
        user_reservations = [
            r for r in self._reservations.values()
            if r["user_id"] == user_id and r["status"] == ReservationStatus.ACTIVE
        ]

        if not user_reservations:
            return {"healthy": True, "ltv": 0, "reservations": 0}

        total_collateral_cents = 0
        total_adjusted_cents = 0

        for r in user_reservations:
            # Refresh price
            try:
                price = await self.get_price(r["ticker"])
                current_value_cents = int(price * r["shares"] * 100)
            except Exception:
                current_value_cents = r["value_usd_cents"]

            ltv_bps = self.get_ltv_bps(r["ticker"], r["sector"])
            adjusted = (current_value_cents * ltv_bps) // 10000

            total_collateral_cents += current_value_cents
            total_adjusted_cents += adjusted

        avg_ltv = (total_adjusted_cents * 10000) // max(total_collateral_cents, 1)

        return {
            "healthy": avg_ltv <= 8500,
            "ltv": avg_ltv,
            "total_collateral_cents": total_collateral_cents,
            "total_adjusted_cents": total_adjusted_cents,
            "reservations": len(user_reservations),
        }

    async def get_positions(self, user_id: str) -> list[dict[str, Any]]:
        """Fetch all stock positions from Alpaca."""
        if self._privacy is not None:
            resp = await self._privacy.secure_client.get(
                f"{self._config.ALPACA_BASE_URL}/v2/positions",
                headers={
                    "APCA-API-KEY-ID": self._config.ALPACA_API_KEY,
                    "APCA-API-SECRET-KEY": self._config.ALPACA_API_SECRET,
                },
            )
            resp.raise_for_status()
            return resp.json()

        client = await self._client()
        resp = await client.get("/v2/positions")
        resp.raise_for_status()
        return resp.json()

    async def get_price(self, ticker: str) -> float:
        """Get current price for a ticker via Alpaca asset endpoint."""
        if self._privacy is not None:
            resp = await self._privacy.secure_client.get(
                f"{self._config.ALPACA_BASE_URL}/v2/positions/{ticker}",
                headers={
                    "APCA-API-KEY-ID": self._config.ALPACA_API_KEY,
                    "APCA-API-SECRET-KEY": self._config.ALPACA_API_SECRET,
                },
            )
            if resp.status_code == 200:
                pos = resp.json()
                return float(pos.get("current_price", 0))
            raise ValueError(f"No position found for {ticker}; cannot determine price")

        client = await self._client()
        # Use the positions endpoint for current market value, or last trade
        resp = await client.get(f"/v2/positions/{ticker}")
        if resp.status_code == 200:
            pos = resp.json()
            return float(pos.get("current_price", 0))

        # Fallback: use asset endpoint (no real-time price, but confirms tradability)
        resp = await client.get(f"/v2/assets/{ticker}")
        resp.raise_for_status()
        # The assets endpoint doesn't return price; raise for caller to handle
        raise ValueError(f"No position found for {ticker}; cannot determine price")

    async def sell_shares(
        self,
        user_id: str,
        ticker: str,
        shares: float,
    ) -> dict[str, Any]:
        """Execute equity escrow value throughput via Alpaca.

        If a privacy layer is configured, uses order splitting for escrows > $10K
        and routes through the secure API client.
        """
        # If privacy layer is available, use its order splitting logic
        if self._privacy is not None:
            # Estimate order value to decide on splitting
            try:
                price = await self.get_price(ticker)
                price_cents = int(price * 100)
            except Exception:
                price_cents = None

            result = await self._privacy.execute_private_trade(
                provider="alpaca",
                ticker=ticker,
                shares=shares,
                side="sell",
                user_id=user_id,
                price_cents=price_cents,
            )
            if result.success:
                return {
                    "id": result.order_ids[0] if result.order_ids else "",
                    "order_ids": result.order_ids,
                    "status": "filled",
                    "chunks": result.chunks,
                    "total_filled": result.total_filled,
                    "private": True,
                }
            # Fall through to public path if private trade failed
            log.warning("private_trade_failed", error=result.error)

        client = await self._client()
        resp = await client.post(
            "/v2/orders",
            json={
                "symbol": ticker,
                "qty": str(shares),
                "side": "sell",
                "type": "market",
                "time_in_force": "day",
            },
        )
        resp.raise_for_status()
        order = resp.json()

        # SECURITY: Log ticker and shares separately, never together
        log.info(
            "alpaca_sell_order",
            order_id=order.get("id"),
            status=order.get("status"),
        )
        log.info("alpaca_sell_asset", ticker=_mask(ticker, 2, 0))
        log.info("alpaca_sell_qty", shares=shares)

        return order

    def is_market_open(self) -> bool:
        """Check if US stock market is currently open (simplified)."""
        import zoneinfo

        now = _dt.datetime.now(zoneinfo.ZoneInfo("America/New_York"))

        # Weekend check
        if now.weekday() >= 5:
            return False

        # Hours check (9:30 AM - 4:00 PM ET)
        market_open = now.replace(
            hour=_MARKET_OPEN_HOUR, minute=_MARKET_OPEN_MIN, second=0, microsecond=0
        )
        market_close = now.replace(
            hour=_MARKET_CLOSE_HOUR, minute=0, second=0, microsecond=0
        )
        return market_open <= now <= market_close

    # ── helpers ─────────────────────────────────────────────────────────

    @classmethod
    def get_ltv_bps(cls, ticker: str, sector: str) -> int:
        """
        Calculate effective LTV for a stock with all adjustments.

        Base sector LTV + blue chip bonus - after-hours haircut - weekend haircut.
        """
        base = SECTOR_LTV_BPS.get(sector.lower(), 6000)

        # Blue chip bonus
        if ticker.upper() in BLUE_CHIP_TICKERS:
            base += BLUE_CHIP_BONUS_BPS

        # Time-based haircuts
        import zoneinfo

        now = _dt.datetime.now(zoneinfo.ZoneInfo("America/New_York"))

        is_weekend = now.weekday() >= 5
        market_open_time = now.replace(
            hour=_MARKET_OPEN_HOUR, minute=_MARKET_OPEN_MIN, second=0, microsecond=0
        )
        market_close_time = now.replace(
            hour=_MARKET_CLOSE_HOUR, minute=0, second=0, microsecond=0
        )
        is_after_hours = not (market_open_time <= now <= market_close_time) and not is_weekend

        if is_after_hours:
            base -= AFTER_HOURS_HAIRCUT_BPS

        if is_weekend:
            base -= WEEKEND_HAIRCUT_BPS

        # Floor at 0
        return max(base, 0)
