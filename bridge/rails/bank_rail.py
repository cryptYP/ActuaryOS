"""
Bank collateral rail — Plaid account linking + Column FBO escrow.

Users link external bank accounts (BofA, Chase, Wells Fargo, Citi, etc.)
via Plaid, then fund their gethr account via ACH.  Escrowed funds are held
in a Column Bank FBO (For Benefit Of) account.

Cash has 100% LTV — a dollar is a dollar.
"""

from __future__ import annotations

import datetime as _dt
import uuid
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

# ── Plaid base URLs by environment ───────────────────────────────────────
_PLAID_BASE_URLS: dict[str, str] = {
    "sandbox": "https://sandbox.plaid.com",
    "development": "https://development.plaid.com",
    "production": "https://production.plaid.com",
}

# ── Column base URLs by environment ──────────────────────────────────────
_COLUMN_BASE_URLS: dict[str, str] = {
    "sandbox": "https://api.column.com/sandbox",
    "production": "https://api.column.com",
}


class BankRail:
    """
    Bank rail backed by Plaid (account linking / ACH) and Column (FBO escrow).

    When Column is not configured, reserve/release fall back to an in-memory
    ledger — useful for local development and tests.
    """

    LTV_BPS = 10000  # 100% — cash is cash

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._plaid_http: Optional[httpx.AsyncClient] = None
        self._column_http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy

        # Per-user linked accounts  {user_id: [{account_id, name, mask, ...}]}
        self._linked_accounts: dict[str, list[dict[str, Any]]] = {}
        # Per-user access tokens  {user_id: access_token}
        self._access_tokens: dict[str, str] = {}
        # In-memory reservation ledger (production: persistent store)
        self._reservations: dict[str, dict[str, Any]] = {}
        # In-memory FBO balances per user (fallback when Column not configured)
        self._fbo_balances: dict[str, int] = {}

    # ── lifecycle ────────────────────────────────────────────────────────

    async def _plaid_client(self) -> httpx.AsyncClient:
        if self._plaid_http is None or self._plaid_http.is_closed:
            base_url = _PLAID_BASE_URLS.get(
                self._config.PLAID_ENV, _PLAID_BASE_URLS["sandbox"]
            )
            self._plaid_http = httpx.AsyncClient(
                base_url=base_url,
                headers={"Content-Type": "application/json"},
                timeout=30.0,
            )
        return self._plaid_http

    async def _column_client(self) -> httpx.AsyncClient:
        if self._column_http is None or self._column_http.is_closed:
            base_url = _COLUMN_BASE_URLS.get(
                self._config.COLUMN_ENV, _COLUMN_BASE_URLS["sandbox"]
            )
            self._column_http = httpx.AsyncClient(
                base_url=base_url,
                headers={
                    "Authorization": f"Bearer {self._config.COLUMN_API_KEY}",
                    "Content-Type": "application/json",
                },
                timeout=30.0,
            )
        return self._column_http

    async def _plaid_post(self, path: str, json: dict[str, Any]) -> httpx.Response:
        """POST to Plaid, routing through secure client if privacy layer is available."""
        if self._privacy is not None:
            base_url = _PLAID_BASE_URLS.get(
                self._config.PLAID_ENV, _PLAID_BASE_URLS["sandbox"]
            )
            return await self._privacy.secure_client.post(
                f"{base_url}{path}",
                json=json,
                headers={"Content-Type": "application/json"},
            )
        client = await self._plaid_client()
        return await client.post(path, json=json)

    async def _column_post(self, path: str, json: dict[str, Any]) -> httpx.Response:
        """POST to Column, routing through secure client if privacy layer is available."""
        if self._privacy is not None:
            base_url = _COLUMN_BASE_URLS.get(
                self._config.COLUMN_ENV, _COLUMN_BASE_URLS["sandbox"]
            )
            return await self._privacy.secure_client.post(
                f"{base_url}{path}",
                json=json,
                headers={
                    "Authorization": f"Bearer {self._config.COLUMN_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
        client = await self._column_client()
        return await client.post(path, json=json)

    async def _column_get(self, path: str) -> httpx.Response:
        """GET from Column, routing through secure client if privacy layer is available."""
        if self._privacy is not None:
            base_url = _COLUMN_BASE_URLS.get(
                self._config.COLUMN_ENV, _COLUMN_BASE_URLS["sandbox"]
            )
            return await self._privacy.secure_client.get(
                f"{base_url}{path}",
                headers={
                    "Authorization": f"Bearer {self._config.COLUMN_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
        client = await self._column_client()
        return await client.get(path)

    @property
    def _column_configured(self) -> bool:
        return bool(self._config.COLUMN_API_KEY and self._config.COLUMN_FBO_ACCOUNT_ID)

    def _plaid_auth_body(self) -> dict[str, str]:
        """Common Plaid authentication fields."""
        return {
            "client_id": self._config.PLAID_CLIENT_ID,
            "secret": self._config.PLAID_SECRET,
        }

    async def close(self) -> None:
        if self._plaid_http is not None:
            await self._plaid_http.aclose()
        if self._column_http is not None:
            await self._column_http.aclose()

    # ── Plaid Link flow ──────────────────────────────────────────────────

    async def create_link_token(self, user_id: str) -> dict[str, Any]:
        """
        Create a Plaid Link token for the frontend to launch the Link widget.

        Returns:
            Dict with ``link_token`` and ``expiration``.
        """
        products = [p.strip() for p in self._config.PLAID_PRODUCTS.split(",") if p.strip()]

        payload = {
            **self._plaid_auth_body(),
            "user": {"client_user_id": user_id},
            "client_name": "gethr",
            "products": products,
            "country_codes": ["US"],
            "language": "en",
        }

        resp = await self._plaid_post("/link/token/create", json=payload)
        resp.raise_for_status()
        data = resp.json()

        log.info("plaid_link_token_created", user_id=_mask(user_id))

        return {
            "link_token": data["link_token"],
            "expiration": data["expiration"],
        }

    async def exchange_public_token(
        self,
        user_id: str,
        public_token: str,
    ) -> dict[str, Any]:
        """
        Exchange a Plaid public token (from Link callback) for an access token,
        then fetch and store the linked accounts.

        Returns:
            Dict with ``accounts`` list and ``institution``.
        """
        # Exchange public token → access token
        resp = await self._plaid_post(
            "/item/public_token/exchange",
            json={**self._plaid_auth_body(), "public_token": public_token},
        )
        resp.raise_for_status()
        exchange_data = resp.json()
        access_token = exchange_data["access_token"]
        self._access_tokens[user_id] = access_token

        # Fetch auth data (accounts + routing numbers)
        auth_resp = await self._plaid_post(
            "/auth/get",
            json={**self._plaid_auth_body(), "access_token": access_token},
        )
        auth_resp.raise_for_status()
        auth_data = auth_resp.json()

        accounts = []
        for acct in auth_data.get("accounts", []):
            account_info = {
                "account_id": acct["account_id"],
                "name": acct.get("name", ""),
                "official_name": acct.get("official_name", ""),
                "type": acct.get("type", ""),
                "subtype": acct.get("subtype", ""),
                "mask": acct.get("mask", ""),
            }
            accounts.append(account_info)

        self._linked_accounts[user_id] = accounts

        log.info(
            "plaid_accounts_linked",
            user_id=_mask(user_id),
            num_accounts=len(accounts),
        )

        return {
            "accounts": accounts,
            "institution": auth_data.get("item", {}).get("institution_id", ""),
        }

    # ── Balance ──────────────────────────────────────────────────────────

    async def get_balance(self, user_id: str) -> int:
        """
        Get the user's available balance in the FBO account (cents).

        When Column is configured, queries the real FBO sub-account.
        Otherwise returns the in-memory balance.
        """
        if self._column_configured:
            try:
                resp = await self._column_get(
                    f"/bank-accounts/{self._config.COLUMN_FBO_ACCOUNT_ID}"
                    f"/sub-accounts/{user_id}/balance",
                )
                resp.raise_for_status()
                data = resp.json()
                # Column returns amounts in cents
                return int(data.get("available_balance", 0))
            except Exception:
                log.warning("column_balance_fallback", user_id=_mask(user_id))

        balance = self._fbo_balances.get(user_id, 0)
        # Subtract active holds
        active_holds = sum(
            r["amount_cents"]
            for r in self._reservations.values()
            if r["user_id"] == user_id and r["status"] == "active"
        )
        return max(balance - active_holds, 0)

    async def get_accounts(self, user_id: str) -> list[dict[str, Any]]:
        """
        Return the user's linked bank accounts.

        If accounts are cached locally, return those.  Otherwise re-fetch
        from Plaid using the stored access token.
        """
        if user_id in self._linked_accounts:
            return self._linked_accounts[user_id]

        access_token = self._access_tokens.get(user_id)
        if access_token is None:
            return []

        resp = await self._plaid_post(
            "/accounts/get",
            json={**self._plaid_auth_body(), "access_token": access_token},
        )
        resp.raise_for_status()
        data = resp.json()

        accounts = [
            {
                "account_id": a["account_id"],
                "name": a.get("name", ""),
                "official_name": a.get("official_name", ""),
                "type": a.get("type", ""),
                "subtype": a.get("subtype", ""),
                "mask": a.get("mask", ""),
            }
            for a in data.get("accounts", [])
        ]
        self._linked_accounts[user_id] = accounts
        return accounts

    # ── ACH funding (Plaid Transfer API) ─────────────────────────────────

    async def fund_account(
        self,
        user_id: str,
        account_id: str,
        amount_cents: int,
    ) -> dict[str, Any]:
        """
        Pull funds from the user's linked bank account into the FBO account
        via Plaid Transfer API (ACH debit).

        Steps:
            1. Authorize the transfer (risk check)
            2. Create the transfer

        Returns:
            Dict with transfer details including ``transfer_id`` and ``status``.
        """
        if amount_cents <= 0:
            raise ValueError("Fund amount must be positive")

        access_token = self._access_tokens.get(user_id)
        if access_token is None:
            raise ValueError(f"No linked account for user {user_id}")

        amount_dollars = f"{amount_cents / 100:.2f}"

        # Step 1: Authorize
        auth_payload = {
            **self._plaid_auth_body(),
            "access_token": access_token,
            "account_id": account_id,
            "type": "debit",
            "network": "ach",
            "amount": amount_dollars,
            "ach_class": "ppd",
            "user": {"legal_name": user_id},  # production: real legal name
        }

        auth_resp = await self._plaid_post("/transfer/authorization/create", json=auth_payload)
        auth_resp.raise_for_status()
        auth_data = auth_resp.json()

        authorization = auth_data["authorization"]
        authorization_id = authorization["id"]
        decision = authorization["decision"]

        if decision != "approved":
            log.warning(
                "plaid_transfer_declined",
                user_id=_mask(user_id),
                decision=decision,
            )
            return {
                "rail": "bank",
                "status": "declined",
                "decision": decision,
                "reason": authorization.get("decision_rationale"),
            }

        # Step 2: Create transfer
        transfer_payload = {
            **self._plaid_auth_body(),
            "access_token": access_token,
            "account_id": account_id,
            "authorization_id": authorization_id,
            "description": "gethr account funding",
        }

        transfer_resp = await self._plaid_post("/transfer/create", json=transfer_payload)
        transfer_resp.raise_for_status()
        transfer_data = transfer_resp.json()
        transfer = transfer_data["transfer"]

        # Update in-memory balance (Column webhook would handle this in production)
        self._fbo_balances[user_id] = self._fbo_balances.get(user_id, 0) + amount_cents

        log.info(
            "bank_fund_account",
            user_id=_mask(user_id),
            account_id=_mask(account_id, 0, 4),
            amount_magnitude=_magnitude(amount_cents),
            transfer_id=transfer["id"],
            status=transfer["status"],
        )

        return {
            "rail": "bank",
            "status": "funded",
            "transfer_id": transfer["id"],
            "transfer_status": transfer["status"],
            "amount_cents": amount_cents,
            "authorization_id": authorization_id,
        }

    # ── Reserve / Release (Column FBO) ───────────────────────────────────

    async def reserve(
        self,
        user_id: str,
        auth_id: str,
        amount_cents: int,
    ) -> dict[str, Any]:
        """
        Place a hold on the user's FBO balance.

        When Column is configured, creates a book transfer hold via the
        Column API.  Otherwise uses an in-memory ledger.
        """
        if amount_cents <= 0:
            raise ValueError("Reserve amount must be positive")

        log.info(
            "bank_reserve",
            user_id=_mask(user_id),
            auth_id=auth_id,
            amount_magnitude=_magnitude(amount_cents),
        )

        if self._column_configured:
            try:
                resp = await self._column_post(
                    "/book-transfers",
                    json={
                        "amount": amount_cents,
                        "currency_code": "USD",
                        "sender_bank_account_id": f"sub_{user_id}",
                        "receiver_bank_account_id": (
                            f"{self._config.COLUMN_FBO_ACCOUNT_ID}_hold"
                        ),
                        "description": f"gethr collateral hold {auth_id}",
                    },
                )
                resp.raise_for_status()
                column_data = resp.json()

                self._reservations[auth_id] = {
                    "user_id": user_id,
                    "amount_cents": amount_cents,
                    "status": "active",
                    "column_transfer_id": column_data.get("id"),
                    "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                }

                return {
                    "rail": "bank",
                    "status": "reserved",
                    "reservation_id": auth_id,
                    "amount_cents": amount_cents,
                    "ltv_bps": self.LTV_BPS,
                    "column_transfer_id": column_data.get("id"),
                }
            except Exception:
                log.warning("column_reserve_fallback", auth_id=auth_id)

        # In-memory fallback
        self._reservations[auth_id] = {
            "user_id": user_id,
            "amount_cents": amount_cents,
            "status": "active",
            "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        }

        return {
            "rail": "bank",
            "status": "reserved",
            "reservation_id": auth_id,
            "amount_cents": amount_cents,
            "ltv_bps": self.LTV_BPS,
        }

    async def release(self, reservation_id: str) -> dict[str, Any]:
        """Release a bank collateral hold."""
        res = self._reservations.get(reservation_id)
        if res is None:
            raise ValueError(f"Bank hold not found: {reservation_id}")
        if res["status"] != "active":
            raise ValueError(f"Cannot release hold in status {res['status']}")

        log.info("bank_release", reservation_id=reservation_id)

        if self._column_configured and res.get("column_transfer_id"):
            try:
                # Reverse the book transfer to release the hold
                resp = await self._column_post(
                    f"/book-transfers/{res['column_transfer_id']}/reverse",
                    json={"description": f"gethr hold release {reservation_id}"},
                )
                resp.raise_for_status()
            except Exception:
                log.warning("column_release_fallback", reservation_id=reservation_id)

        res["status"] = "released"

        return {
            "rail": "bank",
            "status": "released",
            "reservation_id": reservation_id,
        }

    # ── Wire transfers (Column API) ──────────────────────────────────────

    async def send_wire(
        self,
        amount_cents: int,
        recipient_name: str,
        routing_number: str,
        account_number: str,
        wire_type: str = "domestic",
        swift_code: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Send a wire transfer via Column Bank.

        Args:
            amount_cents: Amount in cents.
            recipient_name: Beneficiary name.
            routing_number: ABA routing number (domestic) or equivalent.
            account_number: Beneficiary account number.
            wire_type: ``"domestic"`` or ``"international"``.
            swift_code: Required for international wires.

        Returns:
            Dict with wire transfer details.
        """
        if amount_cents <= 0:
            raise ValueError("Wire amount must be positive")

        if wire_type == "international" and not swift_code:
            raise ValueError("SWIFT code required for international wires")

        if not self._column_configured:
            wire_id = f"wire_{uuid.uuid4().hex[:12]}"
            log.warning(
                "wire_stub",
                wire_id=wire_id,
                amount_magnitude=_magnitude(amount_cents),
                recipient="[REDACTED]",
            )
            return {
                "rail": "bank",
                "type": "wire",
                "status": "stub",
                "wire_id": wire_id,
                "amount_cents": amount_cents,
                "recipient_name": recipient_name,
                "wire_type": wire_type,
            }

        payload: dict[str, Any] = {
            "amount": amount_cents,
            "currency_code": "USD",
            "sender_bank_account_id": self._config.COLUMN_FBO_ACCOUNT_ID,
            "description": f"gethr wire to {recipient_name}",
            "counterparty": {
                "routing_number": routing_number,
                "account_number": account_number,
                "name": recipient_name,
            },
        }

        if wire_type == "international":
            payload["counterparty"]["swift_code"] = swift_code
            endpoint = "/wire-transfers/international"
        else:
            endpoint = "/wire-transfers"

        resp = await self._column_post(endpoint, json=payload)
        resp.raise_for_status()
        wire_data = resp.json()

        log.info(
            "bank_wire_sent",
            wire_id=wire_data.get("id"),
            amount_magnitude=_magnitude(amount_cents),
            recipient="[REDACTED]",
            wire_type=wire_type,
        )

        return {
            "rail": "bank",
            "type": "wire",
            "status": "submitted",
            "wire_id": wire_data.get("id"),
            "amount_cents": amount_cents,
            "recipient_name": recipient_name,
            "wire_type": wire_type,
        }
