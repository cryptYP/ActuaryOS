"""
Cash collateral rail — wraps the existing LedgerV2Service.

Cash has 100% LTV (direct spend, no collateral math needed).
This rail exists so that cash has the same interface as crypto
and brokerage rails in the UnifiedCollateralManager.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Optional

import structlog

log = structlog.get_logger(__name__)


class CashRail:
    """
    Cash rail that delegates to the existing LedgerV2Service.

    In production, the ledger_service parameter should be the real
    LedgerV2Service instance from the FastAPI dependency container.
    """

    LTV_BPS = 10000  # 100% — cash is cash

    def __init__(self, ledger_service: Optional[Any] = None) -> None:
        self._ledger = ledger_service
        # In-memory fallback for when ledger_service is not yet wired
        self._holds: dict[str, dict[str, Any]] = {}

    async def reserve(
        self,
        user_id: str,
        auth_id: str,
        amount_cents: int,
    ) -> dict[str, Any]:
        """
        Place a hold on the user's cash balance.

        Delegates to LedgerV2Service.create_hold if available,
        otherwise uses an in-memory stub.
        """
        if amount_cents <= 0:
            raise ValueError("Reserve amount must be positive")

        log.info(
            "cash_reserve",
            user_id=user_id,
            auth_id=auth_id,
            amount_cents=amount_cents,
        )

        if self._ledger is not None:
            hold = await self._ledger.create_hold(
                user_id=user_id,
                auth_id=auth_id,
                amount_cents=amount_cents,
            )
            return {
                "rail": "cash",
                "status": "reserved",
                "reservation_id": auth_id,
                "amount_cents": amount_cents,
                "ltv_bps": self.LTV_BPS,
                "hold_id": hold.get("hold_id"),
            }

        # Stub fallback
        self._holds[auth_id] = {
            "user_id": user_id,
            "amount_cents": amount_cents,
            "status": "active",
            "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        }

        return {
            "rail": "cash",
            "status": "reserved",
            "reservation_id": auth_id,
            "amount_cents": amount_cents,
            "ltv_bps": self.LTV_BPS,
        }

    async def release(self, reservation_id: str) -> dict[str, Any]:
        """Release a cash hold."""
        log.info("cash_release", reservation_id=reservation_id)

        if self._ledger is not None:
            await self._ledger.release_hold(reservation_id)
            return {
                "rail": "cash",
                "status": "released",
                "reservation_id": reservation_id,
            }

        hold = self._holds.get(reservation_id)
        if hold is None:
            raise ValueError(f"Cash hold not found: {reservation_id}")
        hold["status"] = "released"

        return {
            "rail": "cash",
            "status": "released",
            "reservation_id": reservation_id,
        }

    async def get_balance(self, user_id: str) -> int:
        """
        Get the user's available cash balance in cents.

        Returns:
            Available balance in cents (after subtracting active holds).
        """
        if self._ledger is not None:
            balance = await self._ledger.get_available_balance(user_id)
            return int(balance)

        # Stub: return 0 when no ledger is connected
        log.warning("cash_balance_stub", user_id=user_id)
        return 0
