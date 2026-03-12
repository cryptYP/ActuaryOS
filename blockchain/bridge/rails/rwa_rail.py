"""
RWA collateral input rail — accept existing RWA tokens as loan collateral.

gethr accepts existing RWA tokens as collateral — it does NOT tokenize assets.
Users who already hold tokens like Ondo OUSG/USDY or Centrifuge pool tokens can
pledge them as collateral for KYC-based undercollateralized loans escrowed in
stablecoins.

Collateral is valued in stablecoin terms for the KYC-based escrow loan.
Yield continues accruing to locked RWA tokens (pass-through or captured).
Canton Network ($6T+) would require enterprise partnership — Ondo/Centrifuge
are accessible on-ramps.

Settlement paths:
  - USDY: direct stablecoin redemption (near-instant)
  - OUSG: redemption via Ondo (T+1 settlement)
  - Centrifuge: epoch-based redemption (variable)
"""

from __future__ import annotations

import datetime as _dt
import uuid
from enum import IntEnum
from typing import Any, Optional

import httpx
import structlog

from blockchain.bridge.config import BlockchainConfig

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from blockchain.bridge.privacy import PrivacyLayer, LogSanitizer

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

# ── LTV by RWA token type (basis points) ─────────────────────────────────
# Higher LTV = lower risk.  US Treasuries back most of these so they get
# very high LTVs compared to equities.
RWA_LTV_BPS: dict[str, int] = {
    "OUSG": 9000,      # Ondo Short-Term US Government Bonds
    "USDY": 9200,      # Ondo US Dollar Yield — stablecoin-like, highest LTV
    "BUIDL": 9000,     # BlackRock USD Institutional Digital Liquidity Fund
    "SENIOR": 8000,    # Centrifuge senior tranche
    "JUNIOR": 5000,    # Centrifuge junior tranche — subordinated, riskier
    "TREASURY": 9000,  # Generic tokenized treasury
}

# ERC-20 balanceOf(address) selector: keccak256("balanceOf(address)")[:4]
_BALANCE_OF_SELECTOR = "0x70a08231"

# Minimal EVM RPC URL (production: from config or per-chain router)
_DEFAULT_EVM_RPC = "https://eth.llamarpc.com"


class ReservationStatus(IntEnum):
    ACTIVE = 0
    RELEASED = 1
    SETTLED = 2


class RWARail:
    """
    RWA token collateral rail for gethr.

    Accepts existing RWA tokens (Ondo OUSG/USDY, Centrifuge pool tokens) as
    collateral input. Tokens are valued in stablecoin terms and used to back
    the user's KYC-based escrow loan.

    Production flow:
      1. User connects EVM wallet containing RWA tokens
      2. gethr reads on-chain balances and Centrifuge API positions
      3. User selects token + amount to pledge
      4. EVM escrow contract locks the tokens (approve + transferFrom)
      5. Loan is issued in stablecoins against the collateral value * LTV

    Yield handling: locked RWA tokens continue accruing yield.  Depending on
    token type, yield is either passed through to the borrower or captured
    by the protocol as an additional margin of safety.
    """

    def __init__(
        self,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._config = config
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy
        # In-memory reservation ledger (production: persistent store)
        self._reservations: dict[str, dict[str, Any]] = {}

    # ── lifecycle ────────────────────────────────────────────────────────

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=30.0)
        return self._http

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()

    # ── public API ───────────────────────────────────────────────────────

    async def get_positions(
        self,
        user_id: str,
        evm_address: str,
    ) -> list[dict[str, Any]]:
        """
        Fetch all RWA token positions for a user.

        Checks on-chain ERC-20 balances for OUSG/USDY and queries the
        Centrifuge API for pool token positions.  Returns a unified list
        with symbol, balance, estimated USD value, and applicable LTV.
        """
        import asyncio

        positions: list[dict[str, Any]] = []

        # ── Ondo tokens (on-chain ERC-20) ────────────────────────────────
        # FIX: Fetch all Ondo token balances + NAVs AND Centrifuge positions
        # in parallel instead of sequentially per-token.
        ondo_tokens = {
            "USDY": self._config.USDY_CONTRACT,
            "OUSG": self._config.OUSG_CONTRACT,
        }

        async def _fetch_ondo(symbol: str, contract: str) -> Optional[dict[str, Any]]:
            if not contract:
                return None
            try:
                # FIX: Fetch balance and NAV in parallel for each token
                balance_raw, nav = await asyncio.gather(
                    self._get_evm_token_balance(evm_address, contract),
                    self._get_ondo_nav(symbol),
                )
                if balance_raw <= 0:
                    return None

                balance_human = balance_raw / 10**18
                value_usd_cents = int(balance_human * nav * 100)

                return {
                    "source": "ondo",
                    "symbol": symbol,
                    "contract": contract,
                    "balance_raw": balance_raw,
                    "balance": balance_human,
                    "nav_usd": nav,
                    "value_usd_cents": value_usd_cents,
                    "ltv_bps": self.get_ltv_bps(symbol),
                    "max_loan_usd_cents": (value_usd_cents * self.get_ltv_bps(symbol)) // 10000,
                }
            except Exception:
                log.warning(
                    "rwa_position_fetch_failed",
                    symbol=symbol,
                    evm_address=_mask(evm_address),
                    exc_info=True,
                )
                return None

        # Run ALL fetches in parallel: all Ondo tokens + Centrifuge
        all_coros = [_fetch_ondo(sym, addr) for sym, addr in ondo_tokens.items()]
        all_coros.append(self._get_centrifuge_positions(user_id, evm_address))

        all_results = await asyncio.gather(*all_coros, return_exceptions=True)

        # Process Ondo results (all but last)
        for result in all_results[:-1]:
            if isinstance(result, Exception) or result is None:
                continue
            positions.append(result)

        # Process Centrifuge result (last)
        cfuge_result = all_results[-1]
        if isinstance(cfuge_result, list):
            positions.extend(cfuge_result)
        elif isinstance(cfuge_result, Exception):
            log.warning(
                "centrifuge_positions_failed",
                user_id=_mask(user_id),
                evm_address=_mask(evm_address),
                exc_info=True,
            )

        log.info(
            "rwa_positions_fetched",
            user_id=_mask(user_id),
            evm_address=_mask(evm_address),
            count=len(positions),
        )
        return positions

    async def reserve(
        self,
        user_id: str,
        auth_id: str,
        token_symbol: str,
        amount_raw: int,
        value_usd_cents: int,
        evm_address: str,
    ) -> dict[str, Any]:
        """
        Reserve RWA token collateral for a loan.

        Records the reservation in the in-memory ledger.  In production,
        the EVM escrow contract would call ``approve`` + ``transferFrom``
        to lock the tokens on-chain.

        gethr accepts existing RWA tokens as collateral — it does NOT
        tokenize assets.  The tokens are locked in escrow and valued in
        stablecoin terms for the KYC-based loan.
        """
        ltv_bps = self.get_ltv_bps(token_symbol)
        reservation_id = auth_id or str(uuid.uuid4())

        reservation = {
            "rail": "rwa",
            "reservation_id": reservation_id,
            "user_id": user_id,
            "token_symbol": token_symbol,
            "amount_raw": amount_raw,
            "value_usd_cents": value_usd_cents,
            "evm_address": evm_address,
            "ltv_bps": ltv_bps,
            "max_loan_usd_cents": (value_usd_cents * ltv_bps) // 10000,
            "status": ReservationStatus.ACTIVE,
            "created_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
            "yield_passthrough": token_symbol in ("USDY", "OUSG", "BUIDL", "TREASURY"),
        }
        self._reservations[reservation_id] = reservation

        log.info(
            "rwa_reserve",
            user_id=_mask(user_id),
            reservation_id=reservation_id,
            token_symbol=token_symbol,
            value_magnitude=_magnitude(value_usd_cents),
            ltv_bps=ltv_bps,
        )

        return reservation

    async def release(self, reservation_id: str) -> dict[str, Any]:
        """
        Release locked RWA token collateral back to the user.

        In production, the EVM escrow contract transfers tokens back to
        the user's wallet.
        """
        res = self._reservations.get(reservation_id)
        if res is None:
            raise ValueError(f"Reservation not found: {reservation_id}")
        if res["status"] != ReservationStatus.ACTIVE:
            raise ValueError(f"Cannot release reservation in status {res['status']}")

        res["status"] = ReservationStatus.RELEASED
        log.info("rwa_release", reservation_id=reservation_id)

        return {
            "rail": "rwa",
            "status": "released",
            "reservation_id": reservation_id,
        }

    async def settle(
        self,
        reservation_id: str,
        credit_position_id: str,
    ) -> dict[str, Any]:
        """
        Settle a reserved RWA collateral position.

        Settlement paths vary by token type:
          - USDY: direct stablecoin (near-instant, already yield-bearing stable)
          - OUSG: redemption via Ondo Finance (T+1 settlement)
          - BUIDL / TREASURY: institutional redemption (T+1)
          - SENIOR: Centrifuge epoch-based redemption (variable, hours to days)
          - JUNIOR: Centrifuge epoch-based redemption (variable, may be delayed
            if senior tranche is underwater)

        Collateral is valued in stablecoin terms for the KYC-based escrow loan.
        """
        res = self._reservations.get(reservation_id)
        if res is None:
            raise ValueError(f"Reservation not found: {reservation_id}")
        if res["status"] != ReservationStatus.ACTIVE:
            raise ValueError(f"Cannot settle reservation in status {res['status']}")

        token = res["token_symbol"]

        # Determine settlement type
        if token == "USDY":
            settlement_type = "direct_stablecoin"
            estimated_delay = "minutes"
        elif token in ("OUSG", "BUIDL", "TREASURY"):
            settlement_type = "redemption_t1"
            estimated_delay = "T+1"
        elif token in ("SENIOR", "JUNIOR"):
            settlement_type = "epoch_based"
            estimated_delay = "variable"
        else:
            settlement_type = "manual"
            estimated_delay = "unknown"

        res["status"] = ReservationStatus.SETTLED
        res["credit_position_id"] = credit_position_id
        res["settlement_type"] = settlement_type

        log.info(
            "rwa_settle",
            reservation_id=reservation_id,
            credit_position_id=credit_position_id,
            token_symbol=token,
            settlement_type=settlement_type,
            estimated_delay=estimated_delay,
        )

        return {
            "rail": "rwa",
            "status": "settled",
            "reservation_id": reservation_id,
            "credit_position_id": credit_position_id,
            "token_symbol": token,
            "settlement_type": settlement_type,
            "estimated_delay": estimated_delay,
            "value_usd_cents": res["value_usd_cents"],
        }

    # ── internal helpers ─────────────────────────────────────────────────

    async def _get_ondo_nav(self, token: str) -> float:
        """
        Fetch the Net Asset Value (NAV) per token from Ondo Finance API.

        Returns price in USD.  Falls back to sensible defaults if the API
        is unavailable (USDY ~1.0, OUSG ~100.0).
        """
        defaults = {"USDY": 1.0, "OUSG": 100.0, "BUIDL": 1.0, "TREASURY": 1.0}

        if not self._config.ONDO_API_KEY:
            log.debug("ondo_nav_no_api_key", token=token, using="default")
            return defaults.get(token, 1.0)

        try:
            if self._privacy is not None:
                resp = await self._privacy.secure_client.get(
                    f"{self._config.ONDO_API_URL}/v1/nav/{token.lower()}",
                    headers={"Authorization": f"Bearer {self._config.ONDO_API_KEY}"},
                )
            else:
                client = await self._client()
                resp = await client.get(
                    f"{self._config.ONDO_API_URL}/v1/nav/{token.lower()}",
                    headers={"Authorization": f"Bearer {self._config.ONDO_API_KEY}"},
                )
            resp.raise_for_status()
            data = resp.json()
            nav = float(data.get("nav", data.get("price", defaults.get(token, 1.0))))
            log.debug("ondo_nav_fetched", token=token, nav=nav)
            return nav
        except Exception:
            log.warning("ondo_nav_failed", token=token, exc_info=True)
            return defaults.get(token, 1.0)

    async def _get_evm_token_balance(
        self,
        address: str,
        contract: str,
    ) -> int:
        """
        Read ERC-20 balanceOf via eth_call.

        Returns the raw token balance (no decimal adjustment).
        Production: use a multi-chain RPC router keyed on the token's chain.
        """
        # Pad address to 32 bytes for the ABI encoding
        padded_address = address.lower().replace("0x", "").zfill(64)
        call_data = f"{_BALANCE_OF_SELECTOR}{padded_address}"

        try:
            rpc_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_call",
                "params": [
                    {"to": contract, "data": call_data},
                    "latest",
                ],
            }
            if self._privacy is not None:
                resp = await self._privacy.secure_client.post(
                    _DEFAULT_EVM_RPC, json=rpc_payload,
                )
            else:
                client = await self._client()
                resp = await client.post(
                    _DEFAULT_EVM_RPC, json=rpc_payload,
                )
            resp.raise_for_status()
            result = resp.json().get("result", "0x0")
            return int(result, 16)
        except Exception:
            log.warning(
                "evm_balance_failed",
                address=_mask(address),
                contract=_mask(contract),
                exc_info=True,
            )
            return 0

    async def _get_centrifuge_positions(
        self,
        user_id: str,
        evm_address: str,
    ) -> list[dict[str, Any]]:
        """
        Query Centrifuge API for pool token positions.

        Returns positions with tranche classification (SENIOR / JUNIOR),
        current value, and applicable LTV.
        """
        if not self._config.CENTRIFUGE_API_KEY:
            log.debug("centrifuge_no_api_key", user_id=user_id)
            return []

        try:
            centrifuge_headers = {
                "Authorization": f"Bearer {self._config.CENTRIFUGE_API_KEY}",
            }
            if self._privacy is not None:
                resp = await self._privacy.secure_client.get(
                    f"{self._config.CENTRIFUGE_API_URL}/v1/positions",
                    params={"address": evm_address},
                    headers=centrifuge_headers,
                )
            else:
                client = await self._client()
                resp = await client.get(
                    f"{self._config.CENTRIFUGE_API_URL}/v1/positions",
                    params={"address": evm_address},
                    headers=centrifuge_headers,
                )
            resp.raise_for_status()
            data = resp.json()

            positions: list[dict[str, Any]] = []
            for pool in data.get("pools", []):
                for tranche in pool.get("tranches", []):
                    tranche_type = tranche.get("type", "senior").upper()
                    symbol = tranche_type  # SENIOR or JUNIOR
                    balance = float(tranche.get("balance", 0))
                    value_usd = float(tranche.get("value_usd", 0))
                    value_usd_cents = int(value_usd * 100)
                    ltv_bps = self.get_ltv_bps(symbol)

                    if balance <= 0:
                        continue

                    positions.append({
                        "source": "centrifuge",
                        "symbol": symbol,
                        "pool_id": pool.get("id"),
                        "pool_name": pool.get("name", ""),
                        "tranche_id": tranche.get("id"),
                        "balance": balance,
                        "value_usd_cents": value_usd_cents,
                        "ltv_bps": ltv_bps,
                        "max_loan_usd_cents": (value_usd_cents * ltv_bps) // 10000,
                        "redemption_type": "epoch_based",
                    })

            return positions
        except Exception:
            log.warning(
                "centrifuge_api_failed",
                user_id=_mask(user_id),
                evm_address=_mask(evm_address),
                exc_info=True,
            )
            return []

    # ── static lookup ────────────────────────────────────────────────────

    @classmethod
    def get_ltv_bps(cls, symbol: str) -> int:
        """
        Get the LTV in basis points for an RWA token symbol.

        RWA tokens backed by US Treasuries get the highest LTVs (90-92%)
        because of their low volatility and high credit quality.  Centrifuge
        junior tranches are subordinated and get a lower LTV (50%).
        """
        return RWA_LTV_BPS.get(symbol.upper(), 7000)
