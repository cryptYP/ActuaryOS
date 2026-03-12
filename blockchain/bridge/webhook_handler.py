"""
Webhook handler for card processor events.

Routes authorization, clearing, and reversal webhooks from Stripe Issuing
(Ashmit's backend) to the blockchain settlement engine. Handles HMAC-SHA256
signature verification, idempotency, and sub-2-second authorization decisions.

Usage:
    from blockchain.bridge.webhook_handler import WebhookHandler
    from blockchain.bridge.config import BlockchainConfig

    handler = WebhookHandler(
        collateral=unified_collateral_manager,
        settlement=settlement_engine,
        lending=lending_bridge,
        store=transaction_store,
        config=BlockchainConfig(),
    )

    # Stripe webhook endpoint
    result = await handler.handle_stripe_webhook(stripe_event)

    # Generic card processor
    result = await handler.handle_authorization(payload)
"""

from __future__ import annotations

import hashlib
import hmac
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

import structlog

log = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

class WebhookEventType(str, Enum):
    AUTHORIZATION = "authorization"
    CLEARING = "clearing"
    REVERSAL = "reversal"


class AuthDecision(str, Enum):
    APPROVED = "approved"
    DECLINED = "declined"


class DeclineReason(str, Enum):
    INSUFFICIENT_COLLATERAL = "insufficient_collateral"
    KYC_REQUIRED = "kyc_required"
    VELOCITY_LIMIT = "velocity_limit"
    SIGNATURE_INVALID = "signature_invalid"
    TIMEOUT = "timeout"
    INTERNAL_ERROR = "internal_error"
    DUPLICATE = "duplicate"


@dataclass
class MerchantInfo:
    merchant_id: str
    name: str
    mcc: str  # Merchant Category Code
    city: str = ""
    country: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AuthorizationResult:
    auth_id: str
    decision: AuthDecision
    decline_reason: Optional[DeclineReason] = None
    collateral_reservations: List[Dict[str, Any]] = field(default_factory=list)
    spending_power_remaining_cents: int = 0
    latency_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ClearingResult:
    auth_id: str
    settlement_id: str
    credit_position_id: Optional[str] = None
    gusd_minted: int = 0  # cents
    fee_breakdown: Dict[str, int] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ReversalResult:
    auth_id: str
    collateral_released: List[str] = field(default_factory=list)
    position_reversed: bool = False
    gusd_burned: int = 0  # cents
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Stripe event mapping
# ---------------------------------------------------------------------------

_STRIPE_EVENT_MAP: Dict[str, WebhookEventType] = {
    "issuing_authorization.created": WebhookEventType.AUTHORIZATION,
    "issuing_authorization.request": WebhookEventType.AUTHORIZATION,
    "issuing_authorization.updated": WebhookEventType.AUTHORIZATION,
    "issuing_transaction.created": WebhookEventType.CLEARING,
    "issuing_transaction.updated": WebhookEventType.CLEARING,
    "issuing_dispute.created": WebhookEventType.REVERSAL,
    "issuing_authorization.reversed": WebhookEventType.REVERSAL,
}


# ---------------------------------------------------------------------------
# WebhookHandler
# ---------------------------------------------------------------------------

class WebhookHandler:
    """Handles card processor webhooks and triggers blockchain settlement.

    Compatible with both Stripe Issuing (Ashmit's backend) and generic
    card processor webhooks. Routes authorization, clearing, and reversal
    events to the appropriate blockchain rails.
    """

    # Max time we allow for an authorization decision (card networks require <2s)
    AUTH_TIMEOUT_MS = 1800

    def __init__(
        self,
        collateral,  # UnifiedCollateralManager
        settlement,  # SettlementEngine
        lending,     # LendingBridge
        store,       # TransactionStore (persistence.py)
        config,      # BlockchainConfig
    ):
        self.collateral = collateral
        self.settlement = settlement
        self.lending = lending
        self.store = store
        self.config = config
        self._hmac_secret: str = getattr(config, "WEBHOOK_HMAC_SECRET", "")

    # ------------------------------------------------------------------
    # Signature verification
    # ------------------------------------------------------------------

    @staticmethod
    def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
        """HMAC-SHA256 webhook signature verification.

        Args:
            payload: Raw request body bytes.
            signature: Hex-encoded HMAC signature from the webhook header.
            secret: Shared HMAC secret.

        Returns:
            True if the signature is valid.
        """
        if not secret or not signature:
            return False
        expected = hmac.new(
            secret.encode("utf-8") if isinstance(secret, str) else secret,
            payload if isinstance(payload, bytes) else payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    # ------------------------------------------------------------------
    # Stripe-specific entry point
    # ------------------------------------------------------------------

    async def handle_stripe_webhook(
        self,
        event: Dict[str, Any],
        raw_body: Optional[bytes] = None,
        stripe_signature: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Parse a Stripe Issuing webhook event and route to the correct handler.

        Args:
            event: Parsed Stripe event dict (``type``, ``data.object``, etc.).
            raw_body: Raw request body for signature verification.
            stripe_signature: ``Stripe-Signature`` header value.

        Returns:
            Standard API envelope: ``{"ok": bool, "data": ..., "error": ..., "meta": ...}``
        """
        event_type = event.get("type", "")
        mapped = _STRIPE_EVENT_MAP.get(event_type)
        if mapped is None:
            log.warning("webhook.unknown_stripe_event", event_type=event_type)
            return _envelope(ok=False, error=f"Unhandled Stripe event: {event_type}")

        obj = event.get("data", {}).get("object", {})

        # Build a generic payload from the Stripe object
        payload = self._stripe_to_generic(event_type, obj)

        # Attach raw body + signature so downstream can verify
        payload["_raw_body"] = raw_body
        payload["_signature"] = stripe_signature
        payload["_stripe_event_id"] = event.get("id", "")

        if mapped == WebhookEventType.AUTHORIZATION:
            result = await self.handle_authorization(payload)
            return _envelope(ok=result.decision == AuthDecision.APPROVED, data=_asdict(result))
        elif mapped == WebhookEventType.CLEARING:
            result = await self.handle_clearing(payload)
            return _envelope(ok=True, data=_asdict(result))
        elif mapped == WebhookEventType.REVERSAL:
            result = await self.handle_reversal(payload)
            return _envelope(ok=True, data=_asdict(result))

        return _envelope(ok=False, error="Routing error")

    # ------------------------------------------------------------------
    # Authorization
    # ------------------------------------------------------------------

    async def handle_authorization(self, payload: Dict[str, Any]) -> AuthorizationResult:
        """Handle a card-tap authorization request.

        Must return within ``AUTH_TIMEOUT_MS`` (~1.8 s). Locks on-chain
        collateral and stores the authorization in the persistence layer.
        """
        t0 = time.monotonic()
        auth_id = payload.get("auth_id") or str(uuid.uuid4())
        user_id = payload.get("user_id", "")
        amount_cents = int(payload.get("amount_cents", 0))
        card_id = payload.get("card_id", "")
        merchant = _parse_merchant(payload.get("merchant_info") or payload.get("merchant", {}))
        user_wallet = payload.get("user_wallet", "")
        preferred = payload.get("preferred_assets", [])

        logger = log.bind(auth_id=auth_id, user_id=user_id, amount_cents=amount_cents)

        # --- Idempotency check ---
        idempotency_key = f"auth:{auth_id}"
        existing = await self.store.check_idempotency(idempotency_key)
        if existing is not None:
            logger.info("webhook.authorization.duplicate")
            return AuthorizationResult(
                auth_id=auth_id,
                decision=AuthDecision(existing.get("decision", "declined")),
                decline_reason=DeclineReason.DUPLICATE,
                latency_ms=_elapsed_ms(t0),
            )

        # --- Signature verification (optional — caller may have already verified) ---
        raw_body = payload.get("_raw_body")
        signature = payload.get("_signature")
        if raw_body and signature and self._hmac_secret:
            if not self.verify_signature(raw_body, signature, self._hmac_secret):
                logger.warning("webhook.authorization.bad_signature")
                result = AuthorizationResult(
                    auth_id=auth_id,
                    decision=AuthDecision.DECLINED,
                    decline_reason=DeclineReason.SIGNATURE_INVALID,
                    latency_ms=_elapsed_ms(t0),
                )
                await self.store.store_authorization(
                    auth_id=auth_id,
                    user_id=user_id,
                    amount=amount_cents,
                    collateral_reservations=[],
                    decision="declined",
                    metadata={"decline_reason": "signature_invalid", "card_id": card_id},
                )
                return result

        # --- Reserve collateral ---
        try:
            reservation = await self.collateral.reserve_collateral(
                user_id=user_id,
                auth_id=auth_id,
                usd_amount_cents=amount_cents,
                preferred_assets=preferred,
                user_wallet=user_wallet,
            )
        except Exception as exc:
            logger.error("webhook.authorization.collateral_failed", error=str(exc))
            result = AuthorizationResult(
                auth_id=auth_id,
                decision=AuthDecision.DECLINED,
                decline_reason=DeclineReason.INSUFFICIENT_COLLATERAL,
                latency_ms=_elapsed_ms(t0),
                metadata={"error": str(exc)},
            )
            await self.store.store_authorization(
                auth_id=auth_id,
                user_id=user_id,
                amount=amount_cents,
                collateral_reservations=[],
                decision="declined",
                metadata={
                    "decline_reason": "insufficient_collateral",
                    "card_id": card_id,
                    "error": str(exc),
                },
            )
            return result

        # Reservation can be a dict or object with reservations list
        reservations_list = (
            reservation.get("reservations", [])
            if isinstance(reservation, dict)
            else getattr(reservation, "reservations", [])
        )

        # --- Timeout guard ---
        elapsed = _elapsed_ms(t0)
        if elapsed > self.AUTH_TIMEOUT_MS:
            logger.error("webhook.authorization.timeout", elapsed_ms=elapsed)
            # Release the collateral we just locked
            try:
                res_ids = [r.get("reservation_id") or r.get("id") for r in reservations_list]
                await self.collateral.release_collateral(res_ids, reason="authorization_timeout")
            except Exception:
                pass
            return AuthorizationResult(
                auth_id=auth_id,
                decision=AuthDecision.DECLINED,
                decline_reason=DeclineReason.TIMEOUT,
                latency_ms=elapsed,
            )

        # --- Build success result ---
        try:
            spending_power = await self.collateral.calculate_spending_power(
                user_id=user_id,
                user_wallet=user_wallet,
            )
            remaining_cents = int(spending_power.get("total_cents", 0)) if isinstance(spending_power, dict) else 0
        except Exception:
            remaining_cents = 0

        result = AuthorizationResult(
            auth_id=auth_id,
            decision=AuthDecision.APPROVED,
            collateral_reservations=reservations_list,
            spending_power_remaining_cents=remaining_cents,
            latency_ms=_elapsed_ms(t0),
            metadata={"card_id": card_id, "merchant": merchant.__dict__},
        )

        # --- Persist ---
        await self.store.store_authorization(
            auth_id=auth_id,
            user_id=user_id,
            amount=amount_cents,
            collateral_reservations=reservations_list,
            decision="approved",
            metadata={"card_id": card_id, "merchant": merchant.__dict__},
        )

        logger.info(
            "webhook.authorization.approved",
            latency_ms=result.latency_ms,
            reservations=len(reservations_list),
        )
        return result

    # ------------------------------------------------------------------
    # Clearing / Settlement
    # ------------------------------------------------------------------

    async def handle_clearing(self, payload: Dict[str, Any]) -> ClearingResult:
        """Handle a clearing (settlement) event.

        Matches to an existing authorization, executes settlement via the
        blockchain engine, creates a credit position if crypto-backed, and
        mints gUSD if applicable.
        """
        auth_id = payload.get("auth_id", "")
        amount_cents = int(payload.get("amount_cents", 0))
        merchant = _parse_merchant(payload.get("merchant_info") or payload.get("merchant", {}))

        logger = log.bind(auth_id=auth_id)

        # --- Idempotency ---
        idempotency_key = f"clear:{auth_id}"
        existing = await self.store.check_idempotency(idempotency_key)
        if existing is not None:
            logger.info("webhook.clearing.duplicate")
            return ClearingResult(auth_id=auth_id, settlement_id=existing.get("settlement_id", ""))

        # --- Look up original authorization ---
        auth_record = await self.store.get_authorization(auth_id)
        if auth_record is None:
            logger.error("webhook.clearing.auth_not_found")
            raise ValueError(f"No authorization found for auth_id={auth_id}")

        reservations = auth_record.get("collateral_reservations", [])

        # --- Settle via blockchain ---
        settlement_result = await self.settlement.settle(
            auth_id=auth_id,
            reservations=reservations,
            merchant_info=merchant.__dict__,
        )

        settlement_id = (
            settlement_result.get("settlement_id")
            if isinstance(settlement_result, dict)
            else getattr(settlement_result, "settlement_id", str(uuid.uuid4()))
        )

        # --- Fee breakdown ---
        fee_breakdown: Dict[str, int] = {}
        if isinstance(settlement_result, dict):
            fee_breakdown = settlement_result.get("fees", {})
        else:
            fee_breakdown = getattr(settlement_result, "fees", {})

        # --- Credit position (if crypto-backed) ---
        credit_position_id: Optional[str] = None
        gusd_minted = 0
        tx_type = auth_record.get("metadata", {}).get("transaction_type", "")
        has_crypto = any(
            r.get("rail") in ("crypto", "stablecoin") or r.get("asset_type") in ("crypto", "stablecoin")
            for r in reservations
        )

        if has_crypto:
            try:
                from blockchain.bridge.lending_bridge import CreatePositionParams

                user_id = auth_record.get("user_id", "")
                collateral_value = sum(r.get("usd_value_cents", 0) for r in reservations)
                ltv_bps = 8500  # 85% LTV

                position_params = CreatePositionParams(
                    user_pubkey=auth_record.get("metadata", {}).get("user_wallet", ""),
                    position_id=str(uuid.uuid4()),
                    auth_id=auth_id,
                    amount_cents=amount_cents,
                    collateral_value_cents=collateral_value,
                    ltv_bps=ltv_bps,
                )
                pos_result = await self.lending.create_position(position_params)
                credit_position_id = (
                    pos_result.get("position_id")
                    if isinstance(pos_result, dict)
                    else getattr(pos_result, "position_id", None)
                )

                # gUSD minting: amount that was credit-funded
                gusd_minted = amount_cents

                logger.info(
                    "webhook.clearing.position_created",
                    position_id=credit_position_id,
                    gusd_minted=gusd_minted,
                )
            except Exception as exc:
                logger.error("webhook.clearing.position_failed", error=str(exc))

        result = ClearingResult(
            auth_id=auth_id,
            settlement_id=settlement_id,
            credit_position_id=credit_position_id,
            gusd_minted=gusd_minted,
            fee_breakdown=fee_breakdown,
            metadata={
                "amount_cents": amount_cents,
                "merchant": merchant.__dict__,
            },
        )

        # --- Persist ---
        await self.store.store_settlement(
            auth_id=auth_id,
            settlement_result={
                "settlement_id": settlement_id,
                "credit_position_id": credit_position_id,
                "gusd_minted": gusd_minted,
                "amount_cents": amount_cents,
            },
            fee_breakdown=fee_breakdown,
        )

        logger.info("webhook.clearing.settled", settlement_id=settlement_id)
        return result

    # ------------------------------------------------------------------
    # Reversal
    # ------------------------------------------------------------------

    async def handle_reversal(self, payload: Dict[str, Any]) -> ReversalResult:
        """Handle a void or refund.

        Releases locked collateral, reverses any credit position, and burns
        gUSD if it was minted during clearing.
        """
        auth_id = payload.get("auth_id", "")
        reason = payload.get("reason", "reversal")

        logger = log.bind(auth_id=auth_id, reason=reason)

        # --- Idempotency ---
        idempotency_key = f"reversal:{auth_id}"
        existing = await self.store.check_idempotency(idempotency_key)
        if existing is not None:
            logger.info("webhook.reversal.duplicate")
            return ReversalResult(auth_id=auth_id)

        # --- Look up authorization ---
        auth_record = await self.store.get_authorization(auth_id)
        if auth_record is None:
            logger.error("webhook.reversal.auth_not_found")
            raise ValueError(f"No authorization found for auth_id={auth_id}")

        reservations = auth_record.get("collateral_reservations", [])
        reservation_ids = [
            r.get("reservation_id") or r.get("id", "")
            for r in reservations
        ]

        # --- Release collateral ---
        released: List[str] = []
        if reservation_ids:
            try:
                await self.collateral.release_collateral(reservation_ids, reason=reason)
                released = reservation_ids
                logger.info("webhook.reversal.collateral_released", count=len(released))
            except Exception as exc:
                logger.error("webhook.reversal.release_failed", error=str(exc))

        # --- Reverse credit position ---
        position_reversed = False
        gusd_burned = 0

        # Check if clearing already happened
        settlement_record = await self.store.get_authorization(auth_id)
        settlement_meta = settlement_record.get("settlement", {}) if settlement_record else {}
        position_id = settlement_meta.get("credit_position_id")

        if position_id:
            try:
                user_wallet = auth_record.get("metadata", {}).get("user_wallet", "")
                await self.lending.close_position(
                    user_pubkey=user_wallet,
                    position_id=position_id,
                )
                position_reversed = True

                gusd_burned = settlement_meta.get("gusd_minted", 0)
                logger.info(
                    "webhook.reversal.position_closed",
                    position_id=position_id,
                    gusd_burned=gusd_burned,
                )
            except Exception as exc:
                logger.error("webhook.reversal.position_close_failed", error=str(exc))

        result = ReversalResult(
            auth_id=auth_id,
            collateral_released=released,
            position_reversed=position_reversed,
            gusd_burned=gusd_burned,
            metadata={"reason": reason},
        )

        # --- Persist (store as a special settlement entry) ---
        await self.store.store_settlement(
            auth_id=auth_id,
            settlement_result={
                "type": "reversal",
                "collateral_released": released,
                "position_reversed": position_reversed,
                "gusd_burned": gusd_burned,
            },
            fee_breakdown={},
        )

        logger.info("webhook.reversal.complete", auth_id=auth_id)
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _stripe_to_generic(self, event_type: str, obj: Dict[str, Any]) -> Dict[str, Any]:
        """Convert a Stripe Issuing object into our generic webhook payload."""

        # Stripe authorization object fields
        if "authorization" in event_type:
            pending = obj.get("pending_request") or {}
            merchant_data = obj.get("merchant_data") or {}
            return {
                "auth_id": obj.get("id", ""),
                "user_id": (obj.get("metadata") or {}).get("user_id", obj.get("cardholder", "")),
                "card_id": obj.get("card", {}).get("id", "") if isinstance(obj.get("card"), dict) else obj.get("card", ""),
                "amount_cents": abs(pending.get("amount", 0) or obj.get("amount", 0)),
                "currency": pending.get("currency", obj.get("currency", "usd")),
                "merchant_info": {
                    "merchant_id": merchant_data.get("network_id", ""),
                    "name": merchant_data.get("name", ""),
                    "mcc": merchant_data.get("category_code", merchant_data.get("category", "")),
                    "city": merchant_data.get("city", ""),
                    "country": merchant_data.get("country", ""),
                },
                "user_wallet": (obj.get("metadata") or {}).get("wallet_address", ""),
                "preferred_assets": [],
            }

        # Stripe transaction (clearing) object
        if "transaction" in event_type:
            merchant_data = obj.get("merchant_data") or {}
            auth = obj.get("authorization", "")
            return {
                "auth_id": auth if isinstance(auth, str) else auth.get("id", ""),
                "amount_cents": abs(obj.get("amount", 0)),
                "currency": obj.get("currency", "usd"),
                "merchant_info": {
                    "merchant_id": merchant_data.get("network_id", ""),
                    "name": merchant_data.get("name", ""),
                    "mcc": merchant_data.get("category_code", merchant_data.get("category", "")),
                    "city": merchant_data.get("city", ""),
                    "country": merchant_data.get("country", ""),
                },
            }

        # Stripe dispute / reversal
        if "dispute" in event_type or "reversed" in event_type:
            auth = obj.get("authorization", "")
            return {
                "auth_id": auth if isinstance(auth, str) else auth.get("id", ""),
                "amount_cents": abs(obj.get("amount", 0)),
                "reason": obj.get("reason", "reversal"),
            }

        return {"raw": obj}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _elapsed_ms(t0: float) -> float:
    return round((time.monotonic() - t0) * 1000, 2)


def _parse_merchant(data: Any) -> MerchantInfo:
    if isinstance(data, MerchantInfo):
        return data
    if isinstance(data, dict):
        return MerchantInfo(
            merchant_id=data.get("merchant_id", ""),
            name=data.get("name", ""),
            mcc=str(data.get("mcc", "")),
            city=data.get("city", ""),
            country=data.get("country", ""),
            raw=data,
        )
    return MerchantInfo(merchant_id="", name="", mcc="")


def _asdict(obj: Any) -> Dict[str, Any]:
    """Convert a dataclass to a JSON-serializable dict."""
    if hasattr(obj, "__dataclass_fields__"):
        result = {}
        for k in obj.__dataclass_fields__:
            v = getattr(obj, k)
            if isinstance(v, Enum):
                v = v.value
            elif isinstance(v, list):
                v = [_asdict(i) if hasattr(i, "__dataclass_fields__") else i for i in v]
            result[k] = v
        return result
    return obj


def _envelope(
    ok: bool,
    data: Any = None,
    error: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build Ashmit's standard API envelope."""
    return {
        "ok": ok,
        "data": data,
        "error": error,
        "meta": meta or {},
    }
