"""
Settlement Engine — routes settlement through the correct path based on collateral type.

Handles all 7 settlement paths:
- Cash: traditional Marqeta settlement
- Crypto USDC (same-chain): x402 payment to Solana merchant
- Crypto USDC (cross-chain): Wormhole CCTP bridge to EVM merchant (CCIP fallback)
- Crypto other: Jupiter swap -> USDC -> settle via above paths
- Stock: Alpaca equity escrow -> T+1 value throughput -> Marqeta

Cross-chain bridge strategy:
  Primary: Wormhole CCTP — burns USDC on Solana, mints native USDC on destination EVM chain
  Fallback: Chainlink CCIP — when Chainlink ships native Solana CCIP support
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any, Optional

import httpx
import structlog

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.rails.brokerage_rail import BrokerageRail
from blockchain.bridge.rails.crypto_rail import CryptoRail
from blockchain.bridge.solana_client import SolanaClient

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


# ── x402 Challenge-Response Client ──────────────────────────────────────


class X402PaymentError(Exception):
    """Raised when an x402 payment flow fails."""

    def __init__(
        self,
        message: str,
        status_code: int = 0,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.details = details or {}


class X402Client:
    """
    Implements the Coinbase x402 HTTP payment protocol (challenge-response).

    Flow:
    1. Client makes initial request to a resource endpoint.
    2. Server responds with HTTP 402 Payment Required + ``X-Payment-Required``
       header containing JSON payment details (network, token, amount,
       recipient, extra).
    3. Client constructs and signs a payment transaction matching the
       requirements.
    4. Client retries the request with ``X-Payment`` header containing the
       base-64 encoded signed transaction payload.
    5. Server verifies payment, facilitates on-chain settlement, and returns
       the requested resource.
    """

    def __init__(
        self,
        solana: SolanaClient,
        http_client: httpx.AsyncClient,
        config: BlockchainConfig,
    ) -> None:
        self._solana = solana
        self._http = http_client
        self._config = config

    # ── public ───────────────────────────────────────────────────────────

    async def request(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        max_retries: int = 1,
    ) -> httpx.Response:
        """
        Make an x402-aware HTTP request.

        If the server responds with 402, this method automatically constructs
        a payment, signs it, and retries with the ``X-Payment`` header.
        Returns the final successful response or raises ``X402PaymentError``.
        """
        req_headers = dict(headers or {})
        if self._config.X402_API_KEY:
            req_headers["Authorization"] = f"Bearer {self._config.X402_API_KEY}"

        resp = await self._send(url, method=method, body=body, headers=req_headers)

        if resp.status_code != 402:
            resp.raise_for_status()
            return resp

        # ── 402 challenge loop ───────────────────────────────────────────
        for attempt in range(max_retries + 1):
            payment_requirements = self._parse_payment_required(resp)
            log.info(
                "x402_challenge_received",
                url=url,
                network=payment_requirements.get("network"),
                token=payment_requirements.get("token"),
                amount=payment_requirements.get("amount"),
                recipient=_mask(str(payment_requirements.get("recipient", ""))),
                attempt=attempt,
            )

            signed_payload = await self._construct_and_sign_payment(payment_requirements)
            req_headers["X-Payment"] = signed_payload

            resp = await self._send(url, method=method, body=body, headers=req_headers)

            if resp.status_code == 402:
                log.warning("x402_payment_rejected", url=url, attempt=attempt)
                continue

            if resp.status_code >= 400:
                raise X402PaymentError(
                    f"x402 resource request failed after payment: HTTP {resp.status_code}",
                    status_code=resp.status_code,
                    details={"body": resp.text},
                )

            log.info("x402_payment_accepted", url=url, status=resp.status_code)
            return resp

        raise X402PaymentError(
            "x402 payment rejected after all retries",
            status_code=402,
            details={"url": url, "retries": max_retries},
        )

    async def pay(
        self,
        resource_url: str,
        *,
        recipient: str,
        amount_usd: float,
        memo: str = "",
    ) -> dict[str, Any]:
        """
        High-level helper used by ``SettlementEngine.settle_via_x402``.

        Performs the full x402 challenge-response flow and returns a
        structured settlement result.
        """
        body = {
            "recipient": recipient,
            "amount": str(amount_usd),
            "currency": "USDC",
            "memo": memo,
        }

        resp = await self.request(
            resource_url,
            method="POST",
            body=body,
            headers={"X-Payment-Protocol": "x402"},
        )

        result = resp.json()
        return {
            "status": "settled",
            "protocol": "x402",
            "http_status": resp.status_code,
            "tx_hash": result.get("tx_hash", result.get("transaction_hash", "")),
            "settlement": result,
        }

    # ── private helpers ──────────────────────────────────────────────────

    async def _send(
        self,
        url: str,
        *,
        method: str,
        body: Optional[dict[str, Any]],
        headers: dict[str, str],
    ) -> httpx.Response:
        """Send an HTTP request without raising on status."""
        if method.upper() == "GET":
            return await self._http.get(url, headers=headers)
        return await self._http.request(method.upper(), url, json=body, headers=headers)

    @staticmethod
    def _parse_payment_required(resp: httpx.Response) -> dict[str, Any]:
        """
        Parse the ``X-Payment-Required`` header from a 402 response.

        Expected JSON fields: network, token, amount, recipient, extra.
        Falls back to response body if header is absent.
        """
        raw = resp.headers.get("X-Payment-Required", "")
        if raw:
            try:
                return json.loads(raw)  # type: ignore[no-any-return]
            except json.JSONDecodeError as exc:
                raise X402PaymentError(
                    f"Malformed X-Payment-Required header: {exc}",
                    status_code=402,
                    details={"header": raw},
                ) from exc

        # Some x402 servers put payment details in the response body
        try:
            body_json = resp.json()
            if "network" in body_json and "amount" in body_json:
                return body_json  # type: ignore[no-any-return]
        except Exception:
            pass

        raise X402PaymentError(
            "402 response missing X-Payment-Required header and "
            "no payment details in body",
            status_code=402,
        )

    async def _construct_and_sign_payment(
        self,
        requirements: dict[str, Any],
    ) -> str:
        """
        Construct and sign a payment transaction matching the server's
        requirements.

        Returns a base-64 encoded JSON string for the ``X-Payment`` header.
        """
        network = requirements.get("network", "solana")
        token_address = requirements.get("token", self._config.USDC_MINT)
        amount_raw = requirements.get("amount", "0")
        recipient = requirements.get("recipient", "")
        decimals = int(requirements.get("decimals", 6))  # USDC = 6

        if not recipient:
            raise X402PaymentError("Payment requirements missing recipient address")

        # Normalize amount: if the server sends a human-readable float, scale
        # to token base units; otherwise treat as already in base units.
        amount_int = (
            int(float(amount_raw) * (10 ** decimals))
            if "." in str(amount_raw)
            else int(amount_raw)
        )

        if network in ("solana", "solana-devnet", "solana-mainnet"):
            return await self._sign_solana_payment(
                token_mint=token_address,
                recipient=recipient,
                amount=amount_int,
                decimals=decimals,
                extra=requirements.get("extra"),
            )
        elif network in ("base", "base-mainnet", "base-sepolia", "evm"):
            return self._sign_evm_attestation(
                requirements=requirements,
                amount=amount_int,
            )
        else:
            raise X402PaymentError(
                f"Unsupported x402 payment network: {network}",
                details={"network": network},
            )

    async def _sign_solana_payment(
        self,
        *,
        token_mint: str,
        recipient: str,
        amount: int,
        decimals: int,
        extra: Optional[dict[str, Any]] = None,
    ) -> str:
        """Build, sign, and serialize a Solana SPL token transfer for x402."""
        from solana.rpc.commitment import Confirmed
        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.pubkey import Pubkey  # type: ignore[import-untyped]
        from spl.token.constants import TOKEN_PROGRAM_ID  # type: ignore[import-untyped]
        from spl.token.instructions import (  # type: ignore[import-untyped]
            TransferCheckedParams,
            transfer_checked,
        )

        mint_pubkey = Pubkey.from_string(token_mint)
        recipient_pubkey = Pubkey.from_string(recipient)
        authority_pubkey = self._solana.authority_pubkey

        # Derive associated token accounts for source and destination
        source_ata = self._derive_ata(authority_pubkey, mint_pubkey)
        dest_ata = self._derive_ata(recipient_pubkey, mint_pubkey)

        ix = transfer_checked(
            TransferCheckedParams(
                program_id=TOKEN_PROGRAM_ID,
                source=source_ata,
                mint=mint_pubkey,
                dest=dest_ata,
                owner=authority_pubkey,
                amount=amount,
                decimals=decimals,
            )
        )

        tx = Transaction()

        # If the server provided a reference key for on-chain tracking,
        # embed it via a memo instruction.
        if extra and extra.get("reference"):
            from solders.instruction import Instruction as SoldersInstruction  # type: ignore[import-untyped]
            from solders.pubkey import Pubkey as _Pk  # type: ignore[import-untyped]

            memo_data = json.dumps({"ref": extra["reference"]}).encode()
            memo_ix = SoldersInstruction(
                program_id=_Pk.from_string(
                    "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
                ),
                accounts=[],
                data=memo_data,
            )
            tx.add(memo_ix)

        tx.add(ix)

        # Sign with authority keypair
        rpc_client = await self._solana._ensure_client()
        bh_resp = await rpc_client.get_latest_blockhash(commitment=Confirmed)
        tx.recent_blockhash = bh_resp.value.blockhash
        tx.sign(self._solana.authority)

        signed_bytes = bytes(tx.serialize())
        sig = str(tx.signatures[0]) if tx.signatures else ""

        payload = {
            "network": "solana",
            "token": token_mint,
            "amount": str(amount),
            "recipient": recipient,
            "payer": str(authority_pubkey),
            "signature": sig,
            "transaction": base64.b64encode(signed_bytes).decode("ascii"),
        }
        return base64.b64encode(json.dumps(payload).encode()).decode("ascii")

    def _sign_evm_attestation(
        self,
        *,
        requirements: dict[str, Any],
        amount: int,
    ) -> str:
        """
        Construct a signed attestation for EVM-based x402 payments (Base, etc.).

        The x402 server expects a signed message proving the payer's intent;
        the actual on-chain transfer is facilitated server-side after
        verification.
        """
        message = json.dumps(
            {
                "network": requirements.get("network"),
                "token": requirements.get("token"),
                "amount": str(amount),
                "recipient": requirements.get("recipient"),
                "payer": str(self._solana.authority_pubkey),
                "extra": requirements.get("extra"),
            },
            sort_keys=True,
        )

        message_bytes = message.encode()
        sig = self._solana.authority.sign_message(message_bytes)

        payload = {
            "network": requirements.get("network"),
            "token": requirements.get("token"),
            "amount": str(amount),
            "recipient": requirements.get("recipient"),
            "payer": str(self._solana.authority_pubkey),
            "signature": str(sig),
            "message": base64.b64encode(message_bytes).decode("ascii"),
        }
        return base64.b64encode(json.dumps(payload).encode()).decode("ascii")

    @staticmethod
    def _derive_ata(owner: Any, mint: Any) -> Any:
        """Derive the associated token account address for an owner + mint."""
        from solders.pubkey import Pubkey as _Pk  # type: ignore[import-untyped]

        ASSOCIATED_TOKEN_PROGRAM_ID = _Pk.from_string(
            "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL"
        )
        TOKEN_PROGRAM_ID = _Pk.from_string(
            "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"
        )
        seeds = [bytes(owner), bytes(TOKEN_PROGRAM_ID), bytes(mint)]
        ata, _bump = _Pk.find_program_address(seeds, ASSOCIATED_TOKEN_PROGRAM_ID)
        return ata


# ── Settlement Engine ───────────────────────────────────────────────────


class SettlementEngine:
    """Routes settlement through the correct path based on collateral type."""

    def __init__(
        self,
        crypto_rail: CryptoRail,
        brokerage_rail: BrokerageRail,
        config: BlockchainConfig,
        solana: Optional["SolanaClient"] = None,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._crypto = crypto_rail
        self._brokerage = brokerage_rail
        self._config = config
        self._solana = solana
        self._privacy = privacy
        self._http: Optional[httpx.AsyncClient] = None
        self._x402: Optional[X402Client] = None

    async def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=30.0)
        return self._http

    async def _get_x402_client(self) -> X402Client:
        """Lazily initialize and return the X402Client."""
        if self._x402 is not None:
            return self._x402

        if self._solana is None:
            raise RuntimeError(
                "SolanaClient is required for x402 payments. "
                "Pass solana= to SettlementEngine.__init__."
            )

        http = await self._client()
        self._x402 = X402Client(
            solana=self._solana,
            http_client=http,
            config=self._config,
        )
        return self._x402

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()

    # ── Fee schedule per settlement path ────────────────────────────────

    # Fee basis points by (rail, method) — override MERCHANT_FEE_BPS where
    # the settlement path has lower intrinsic cost.
    FEE_SCHEDULE_BPS: dict[str, int] = {
        "cash": 0,              # No conversion, no fee
        "usdc_direct": 0,       # Native SPL/x402 transfer, no fee
        "usdt_swap": 50,        # USDT->USDC Jupiter swap, minimal slippage
        "crypto_swap": 150,     # Generic crypto->USDC swap (Jupiter slippage)
        "stock_sell": 150,      # Market execution cost
        "bank_ach": 150,        # ACH processing
        "rwa_usdy": 0,          # USDY ~ stablecoin, near-instant Ondo redemption
        "rwa_redemption": 150,  # OUSG/BUIDL T+1 redemption
        "rwa_epoch": 150,       # Centrifuge epoch-based
        "cross_chain": 150,     # Bridge cost passed through
    }

    def _calculate_fee(self, amount_cents: int, fee_key: str) -> int:
        """Return fee in cents for a given amount and fee schedule key."""
        bps = self.FEE_SCHEDULE_BPS.get(fee_key, self._config.MERCHANT_FEE_BPS)
        return (amount_cents * bps) // 10000

    # ── Optimal path selection ──────────────────────────────────────────

    @staticmethod
    def _classify_transaction_type(reservations: list[dict[str, Any]]) -> str:
        """
        Classify the reservation set to pick the optimal settlement strategy.

        Returns one of: cash_only, stablecoin_only, crypto_only, stock_only,
        bank_only, rwa_only, or multi_rail.
        """
        rails_used: set[str] = set()
        for res in reservations:
            rail = res.get("rail", "")
            if rail == "brokerage":
                rails_used.add("stock")
            elif rail:
                rails_used.add(rail)

        if len(rails_used) == 1:
            single_rail = next(iter(rails_used))

            if single_rail == "cash":
                return "cash_only"

            if single_rail == "crypto":
                symbols = {
                    res.get("asset", res.get("symbol", "")).upper()
                    for res in reservations
                }
                if symbols <= {"USDC", "USDT"}:
                    return "stablecoin_only"
                return "crypto_only"

            if single_rail == "stock":
                return "stock_only"

            if single_rail == "bank":
                return "bank_only"

            if single_rail == "rwa":
                # USDY is effectively a stablecoin (92% LTV, near-instant
                # Ondo redemption) — route through the stablecoin fast path.
                symbols = {
                    res.get(
                        "token_symbol",
                        res.get("asset", res.get("symbol", "")),
                    ).upper()
                    for res in reservations
                }
                if symbols <= {"USDY"}:
                    return "stablecoin_only"
                return "rwa_only"

        return "multi_rail"

    # ── Main settlement entry point ─────────────────────────────────────

    async def settle(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Settle all reservations for an authorization.

        Classifies the transaction type and routes through the most efficient
        settlement path:
        - Single-rail transactions use dedicated fast paths (cash, stablecoin,
          crypto, stock, bank, RWA).
        - Multi-rail transactions group by settlement speed and settle
          instant/fast rails first, then initiate delayed rails.

        Fee schedule varies by path — see FEE_SCHEDULE_BPS.
        """
        tx_type = self._classify_transaction_type(reservations)

        log.info(
            "settlement_start",
            auth_id=auth_id,
            reservation_count=len(reservations),
            merchant=merchant_info.get("name", "unknown"),
            tx_type=tx_type,
        )

        # Fast paths for single-rail settlements
        if tx_type == "cash_only":
            return await self._settle_cash_fast(auth_id, reservations, merchant_info)
        elif tx_type == "stablecoin_only":
            return await self._settle_stablecoin_fast(auth_id, reservations, merchant_info)
        elif tx_type == "crypto_only":
            return await self._settle_crypto_fast(auth_id, reservations, merchant_info)
        elif tx_type == "stock_only":
            return await self._settle_stock_fast(auth_id, reservations, merchant_info)
        elif tx_type == "bank_only":
            return await self._settle_bank_fast(auth_id, reservations, merchant_info)
        elif tx_type == "rwa_only":
            return await self._settle_rwa_fast(auth_id, reservations, merchant_info)
        else:
            # Multi-rail: classify by speed, settle in phases
            return await self._settle_multi_rail(auth_id, reservations, merchant_info)

    # ── Single-rail fast paths ───────────────────────────────────────────

    async def _settle_cash_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Cash-only fast path — no swap, no bridge, no escrow conversion.

        Just update the ledger (debit cash, credit merchant).
        Target: <50ms.
        """
        total_cents = sum(r.get("amount_cents", 0) for r in reservations)
        log.info("settle_cash_fast", auth_id=auth_id, total_magnitude=_magnitude(total_cents))

        settlements = []
        for res in reservations:
            amount = res.get("amount_cents", 0)
            settlements.append({
                "rail": "cash",
                "method": "marqeta",
                "amount_cents": amount,
                "fee_cents": self._calculate_fee(amount, "cash"),
                "status": "settled",
            })

        return {
            "auth_id": auth_id,
            "tx_type": "cash_only",
            "instant_settled_cents": total_cents,
            "pending_cents": 0,
            "settlements": settlements,
            "errors": [],
            "total_fees_cents": sum(s["fee_cents"] for s in settlements),
            "status": "settled",
        }

    async def _settle_stablecoin_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Stablecoin-only fast path — USDC/USDT/USDY direct transfer.

        - USDC: direct SPL transfer to merchant Solana wallet (or x402 for EVM).
        - USDT: Jupiter USDT->USDC swap, then transfer.
        - USDY: Ondo near-instant redemption to USDC, then transfer.
        - Single chain, no bridge unless merchant is on a different chain.
        Target: <500ms same-chain, <15min cross-chain.
        """
        log.info("settle_stablecoin_fast", auth_id=auth_id, count=len(reservations))

        settlements: list[dict[str, Any]] = []
        errors: list[str] = []

        for res in reservations:
            symbol = res.get(
                "asset",
                res.get("token_symbol", res.get("symbol", "")),
            ).upper()
            amount_cents = res.get("value_usd_cents", res.get("amount_cents", 0))

            try:
                if symbol == "USDC":
                    # Direct transfer — zero fee
                    fee_cents = self._calculate_fee(amount_cents, "usdc_direct")
                    result = await self._settle_crypto(auth_id, res, merchant_info)
                    result["fee_cents"] = fee_cents
                    settlements.append(result)

                elif symbol == "USDT":
                    # Jupiter USDT->USDC swap, then transfer
                    fee_cents = self._calculate_fee(amount_cents, "usdt_swap")
                    result = await self._settle_crypto(auth_id, res, merchant_info)
                    result["fee_cents"] = fee_cents
                    settlements.append(result)

                elif symbol == "USDY":
                    # USDY near-instant redemption via Ondo, then treat as USDC
                    fee_cents = self._calculate_fee(amount_cents, "rwa_usdy")
                    usdc_res = dict(res)
                    usdc_res["rail"] = "crypto"
                    usdc_res["asset"] = "USDC"
                    result = await self._settle_crypto(auth_id, usdc_res, merchant_info)
                    result["fee_cents"] = fee_cents
                    result["conversion"] = "usdy_to_usdc"
                    settlements.append(result)

                else:
                    # Unknown stablecoin — fall through to generic crypto
                    fee_cents = self._calculate_fee(amount_cents, "crypto_swap")
                    result = await self._settle_crypto(auth_id, res, merchant_info)
                    result["fee_cents"] = fee_cents
                    settlements.append(result)

            except Exception as exc:
                log.exception("stablecoin_fast_error", symbol=symbol, error=str(exc))
                errors.append(str(exc))

        total_settled = sum(s.get("amount_cents", 0) for s in settlements)
        return {
            "auth_id": auth_id,
            "tx_type": "stablecoin_only",
            "instant_settled_cents": total_settled,
            "pending_cents": 0,
            "settlements": settlements,
            "errors": errors,
            "total_fees_cents": sum(s.get("fee_cents", 0) for s in settlements),
            "status": "settled" if not errors else "partial",
        }

    async def _settle_crypto_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Crypto-only fast path — Jupiter swap to USDC, then direct transfer
        or x402.

        Target: <2s.
        """
        log.info("settle_crypto_fast", auth_id=auth_id, count=len(reservations))

        # All crypto swaps are independent — run in parallel
        async def _do_one(res: dict[str, Any]) -> dict[str, Any]:
            amount_cents = res.get("value_usd_cents", res.get("amount_cents", 0))
            fee_cents = self._calculate_fee(amount_cents, "crypto_swap")
            result = await self._settle_crypto(auth_id, res, merchant_info)
            result["fee_cents"] = fee_cents
            return result

        outcomes = await asyncio.gather(
            *[_do_one(res) for res in reservations],
            return_exceptions=True,
        )

        settlements = [r for r in outcomes if not isinstance(r, Exception)]
        errors = [str(r) for r in outcomes if isinstance(r, Exception)]
        total_settled = sum(s.get("amount_cents", 0) for s in settlements)

        return {
            "auth_id": auth_id,
            "tx_type": "crypto_only",
            "instant_settled_cents": total_settled,
            "pending_cents": 0,
            "settlements": settlements,
            "errors": errors,
            "total_fees_cents": sum(s.get("fee_cents", 0) for s in settlements),
            "status": "settled" if not errors else "partial",
        }

    async def _settle_stock_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Stock-only fast path — equity escrow via Alpaca/Schwab/IBKR, T+1 credit.

        Target: <200ms (order placed), actual settlement T+1.
        """
        log.info("settle_stock_fast", auth_id=auth_id, count=len(reservations))

        # All escrow orders are independent — run in parallel
        async def _do_one(res: dict[str, Any]) -> dict[str, Any]:
            amount_cents = res.get("value_usd_cents", res.get("amount_cents", 0))
            fee_cents = self._calculate_fee(amount_cents, "stock_sell")
            result = await self._settle_stock_wrapper(auth_id, res, merchant_info)
            result["fee_cents"] = fee_cents
            return result

        outcomes = await asyncio.gather(
            *[_do_one(res) for res in reservations],
            return_exceptions=True,
        )

        settlements = [r for r in outcomes if not isinstance(r, Exception)]
        errors = [str(r) for r in outcomes if isinstance(r, Exception)]
        total_pending = sum(s.get("amount_cents", 0) for s in settlements)

        return {
            "auth_id": auth_id,
            "tx_type": "stock_only",
            "instant_settled_cents": 0,
            "pending_cents": total_pending,
            "settlements": settlements,
            "errors": errors,
            "total_fees_cents": sum(s.get("fee_cents", 0) for s in settlements),
            "status": "settled_t1" if not errors else "partial",
        }

    async def _settle_bank_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Bank-only fast path — Plaid ACH or Column wire to merchant.

        Target: <300ms (initiated), actual settlement 1-3 business days.
        """
        log.info("settle_bank_fast", auth_id=auth_id, count=len(reservations))

        settlements: list[dict[str, Any]] = []
        errors: list[str] = []

        for res in reservations:
            try:
                amount_cents = res.get("amount_cents", 0)
                fee_cents = self._calculate_fee(amount_cents, "bank_ach")
                result = await self._settle_bank(auth_id, res, merchant_info)
                result["fee_cents"] = fee_cents
                settlements.append(result)
            except Exception as exc:
                log.exception("bank_fast_error", error=str(exc))
                errors.append(str(exc))

        total_pending = sum(s.get("amount_cents", 0) for s in settlements)

        return {
            "auth_id": auth_id,
            "tx_type": "bank_only",
            "instant_settled_cents": 0,
            "pending_cents": total_pending,
            "settlements": settlements,
            "errors": errors,
            "total_fees_cents": sum(s.get("fee_cents", 0) for s in settlements),
            "status": "pending_ach" if not errors else "partial",
        }

    async def _settle_rwa_fast(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        RWA-only fast path — redemption timeline depends on token type.

        - USDY: near-instant (routed to stablecoin path by classifier).
        - OUSG/BUIDL: T+1 redemption queue.
        - Centrifuge (SENIOR/JUNIOR): epoch-based, variable.
        Target: depends on token type.
        """
        log.info("settle_rwa_fast", auth_id=auth_id, count=len(reservations))

        settlements: list[dict[str, Any]] = []
        errors: list[str] = []

        for res in reservations:
            try:
                token_symbol = res.get(
                    "token_symbol", res.get("asset", ""),
                ).upper()
                amount_cents = res.get("value_usd_cents", res.get("amount_cents", 0))

                if token_symbol in ("OUSG", "BUIDL", "TREASURY"):
                    fee_key = "rwa_redemption"
                elif token_symbol in ("SENIOR", "JUNIOR"):
                    fee_key = "rwa_epoch"
                else:
                    fee_key = "rwa_redemption"

                fee_cents = self._calculate_fee(amount_cents, fee_key)
                result = await self._settle_rwa(auth_id, res, merchant_info)
                result["fee_cents"] = fee_cents
                settlements.append(result)
            except Exception as exc:
                log.exception("rwa_fast_error", error=str(exc))
                errors.append(str(exc))

        total_pending = sum(s.get("amount_cents", 0) for s in settlements)

        return {
            "auth_id": auth_id,
            "tx_type": "rwa_only",
            "instant_settled_cents": 0,
            "pending_cents": total_pending,
            "settlements": settlements,
            "errors": errors,
            "total_fees_cents": sum(s.get("fee_cents", 0) for s in settlements),
            "status": "pending_redemption" if not errors else "partial",
        }

    # ── Multi-rail smart parallel settler ────────────────────────────────

    async def _settle_multi_rail(
        self,
        auth_id: str,
        reservations: list[dict[str, Any]],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Multi-rail settlement — groups reservations by settlement speed and
        settles in phases:

        Phase 1 (instant + fast): cash, USDC, USDT, USDY, crypto swaps
                                  — settled in parallel.
        Phase 2 (delayed):        stocks (T+1), bank (1-3 days), RWA epochs
                                  — initiated in parallel, don't block.
        """
        log.info("settle_multi_rail", auth_id=auth_id, count=len(reservations))

        instant: list[dict[str, Any]] = []  # cash, USDC — settle now
        fast: list[dict[str, Any]] = []     # crypto swap — settle in seconds
        delayed: list[dict[str, Any]] = []  # stocks, bank, RWA — T+1 or longer

        for res in reservations:
            rail = res.get("rail", "")
            symbol = res.get(
                "asset",
                res.get("token_symbol", res.get("symbol", "")),
            ).upper()

            if rail == "cash":
                instant.append(res)
            elif rail == "crypto" and symbol in ("USDC", "USDT"):
                instant.append(res)
            elif rail == "rwa" and symbol == "USDY":
                instant.append(res)
            elif rail == "crypto":
                fast.append(res)
            else:
                # brokerage, bank, rwa (non-USDY)
                delayed.append(res)

        results: list[dict[str, Any]] = []
        errors: list[str] = []

        # Phase 1: Settle instant + fast in parallel
        if instant or fast:
            phase1 = await asyncio.gather(
                *[self._settle_one(auth_id, res, merchant_info) for res in instant + fast],
                return_exceptions=True,
            )
            for outcome in phase1:
                if isinstance(outcome, Exception):
                    errors.append(str(outcome))
                else:
                    results.append(outcome)

        # Phase 2: Initiate delayed settlements in parallel
        if delayed:
            phase2 = await asyncio.gather(
                *[self._settle_one(auth_id, res, merchant_info) for res in delayed],
                return_exceptions=True,
            )
            for outcome in phase2:
                if isinstance(outcome, Exception):
                    errors.append(str(outcome))
                else:
                    results.append(outcome)

        instant_settled = sum(
            r.get("amount_cents", 0) for r in results
            if r.get("status") == "settled"
        )
        pending = sum(
            r.get("amount_cents", 0) for r in results
            if r.get("status") in (
                "pending", "pending_ach", "pending_redemption", "settled_t1",
            )
        )

        return {
            "auth_id": auth_id,
            "tx_type": "multi_rail",
            "instant_settled_cents": instant_settled,
            "pending_cents": pending,
            "settlements": results,
            "errors": errors,
            "total_fees_cents": sum(r.get("fee_cents", 0) for r in results),
            "status": "settled" if not errors and not pending else "partial",
        }

    async def _settle_one(
        self,
        auth_id: str,
        res: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """Settle a single reservation through its appropriate rail with correct fees."""
        rail = res.get("rail", "")
        symbol = res.get(
            "asset",
            res.get("token_symbol", res.get("symbol", "")),
        ).upper()
        amount_cents = res.get("value_usd_cents", res.get("amount_cents", 0))

        if rail == "cash":
            result = await self._settle_cash(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "cash")
        elif rail == "crypto" and symbol == "USDC":
            result = await self._settle_crypto(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "usdc_direct")
        elif rail == "crypto" and symbol == "USDT":
            result = await self._settle_crypto(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "usdt_swap")
        elif rail == "crypto":
            result = await self._settle_crypto(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "crypto_swap")
        elif rail == "brokerage":
            result = await self._settle_stock_wrapper(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "stock_sell")
        elif rail == "bank":
            result = await self._settle_bank(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "bank_ach")
        elif rail == "rwa" and symbol == "USDY":
            # USDY goes through stablecoin path
            usdc_res = dict(res)
            usdc_res["rail"] = "crypto"
            usdc_res["asset"] = "USDC"
            result = await self._settle_crypto(auth_id, usdc_res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, "rwa_usdy")
            result["conversion"] = "usdy_to_usdc"
        elif rail == "rwa":
            token = res.get("token_symbol", "").upper()
            if token in ("OUSG", "BUIDL", "TREASURY"):
                fee_key = "rwa_redemption"
            elif token in ("SENIOR", "JUNIOR"):
                fee_key = "rwa_epoch"
            else:
                fee_key = "rwa_redemption"
            result = await self._settle_rwa(auth_id, res, merchant_info)
            result["fee_cents"] = self._calculate_fee(amount_cents, fee_key)
        else:
            raise ValueError(f"Unknown rail: {rail}")

        return result

    # ── Settlement paths ────────────────────────────────────────────────

    async def _settle_cash(
        self,
        auth_id: str,
        reservation: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """Cash settlement — delegate to traditional Marqeta flow (no fee)."""
        log.info("settle_cash", auth_id=auth_id, amount_magnitude=_magnitude(reservation.get("amount_cents", 0)))

        return {
            "rail": "cash",
            "method": "marqeta",
            "amount_cents": reservation.get("amount_cents", 0),
            "fee_cents": 0,  # No fee on cash
            "status": "settled",
        }

    async def _settle_bank(
        self,
        auth_id: str,
        reservation: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """Bank ACH settlement — Plaid transfer to Column FBO, then wire to merchant."""
        amount_cents = reservation.get("amount_cents", 0)
        fee_cents = (amount_cents * self._config.MERCHANT_FEE_BPS) // 10000

        log.info("settle_bank", auth_id=auth_id, amount_magnitude=_magnitude(amount_cents))

        return {
            "rail": "bank",
            "method": "ach_wire",
            "amount_cents": amount_cents,
            "fee_cents": fee_cents,
            "status": "pending_ach",
            "estimated_settlement": "1-3 business days",
        }

    async def _settle_rwa(
        self,
        auth_id: str,
        reservation: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """RWA redemption settlement — redeem OUSG/USDY/Centrifuge tokens to USDC."""
        amount_cents = reservation.get("value_usd_cents", reservation.get("amount_cents", 0))
        fee_cents = (amount_cents * self._config.MERCHANT_FEE_BPS) // 10000
        token_symbol = reservation.get("token_symbol", reservation.get("asset", ""))

        # Determine settlement timeline based on token type
        if token_symbol == "USDY":
            settlement_type = "direct_stablecoin"
            estimated_delay = "minutes"
        elif token_symbol in ("OUSG", "BUIDL", "TREASURY"):
            settlement_type = "redemption_t1"
            estimated_delay = "T+1"
        elif token_symbol in ("SENIOR", "JUNIOR"):
            settlement_type = "epoch_based"
            estimated_delay = "variable"
        else:
            settlement_type = "manual"
            estimated_delay = "unknown"

        log.info(
            "settle_rwa",
            auth_id=auth_id,
            token=token_symbol,
            amount_magnitude=_magnitude(amount_cents),
            settlement_type=settlement_type,
        )

        return {
            "rail": "rwa",
            "method": settlement_type,
            "token_symbol": token_symbol,
            "amount_cents": amount_cents,
            "fee_cents": fee_cents,
            "status": "pending_redemption",
            "estimated_delay": estimated_delay,
        }

    async def _settle_crypto(
        self,
        auth_id: str,
        reservation: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Crypto settlement — route based on asset type and merchant capability.

        USDC (same-chain): direct x402 payment
        USDC (cross-chain): Wormhole CCTP bridge (CCIP fallback)
        Other: Jupiter swap to USDC first, then settle via above paths
        """
        asset = reservation.get("asset", "")
        amount_cents = reservation.get("value_usd_cents", reservation.get("amount_cents", 0))
        fee_cents = (amount_cents * self._config.MERCHANT_FEE_BPS) // 10000

        # Non-USDC: swap first
        if asset.upper() not in ("USDC",):
            mint = reservation.get("metadata", {}).get("mint", "")
            quantity = reservation.get("quantity", 0)

            if mint and quantity:
                log.info("settle_crypto_swap", asset=asset, quantity=quantity)
                swap_result = await self.get_swap_quote(
                    input_mint=mint,
                    output_mint=self._config.USDC_MINT,
                    amount=quantity,
                )
                swap_tx_sig = await self.execute_jupiter_swap(
                    quote_response=swap_result["raw"],
                )
                log.info(
                    "jupiter_swap_executed",
                    asset=asset,
                    tx_sig=swap_tx_sig,
                )
                usdc_amount = swap_result.get("quote", {}).get("out_amount", 0)
            else:
                usdc_amount = amount_cents * 10_000  # cents -> 6-decimal USDC

            asset = "USDC"
        else:
            usdc_amount = amount_cents * 10_000  # cents -> 6-decimal USDC

        # Determine settlement method based on merchant capabilities
        merchant_chain = merchant_info.get("chain")
        merchant_address = merchant_info.get("wallet_address")

        if merchant_chain and merchant_chain != "solana" and merchant_address:
            # Cross-chain settlement: Wormhole CCTP (primary), CCIP (fallback)
            result = await self.bridge_cross_chain(
                destination_chain=merchant_chain,
                token="USDC",
                amount=usdc_amount,
                receiver=merchant_address,
                settlement_id=auth_id,
            )
            method = result.get("bridge_method", "wormhole_cctp")
        elif merchant_address and self._config.X402_ENDPOINT:
            # Direct x402 payment
            result = await self.settle_via_x402(
                recipient=merchant_address,
                amount_usd=amount_cents / 100,
                memo=f"gethr-settlement-{auth_id}",
            )
            method = "x402"
        else:
            # Fallback: swap to USDC, transfer off-chain
            result = {"status": "pending_offchain_settlement"}
            method = "offchain"

        return {
            "rail": "crypto",
            "asset": asset,
            "method": method,
            "amount_cents": amount_cents,
            "fee_cents": fee_cents,
            "usdc_amount": usdc_amount,
            "settlement_result": result,
            "status": "settled",
        }

    async def _settle_stock_wrapper(
        self,
        auth_id: str,
        reservation: dict[str, Any],
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """Stock settlement — escrow equity value, create T+1 credit position."""
        ticker = reservation.get("ticker", "")
        shares = reservation.get("shares", 0)
        user_id = reservation.get("user_id", "")
        amount_cents = reservation.get("value_usd_cents", reservation.get("amount_cents", 0))
        fee_cents = (amount_cents * self._config.MERCHANT_FEE_BPS) // 10000

        result = await self.settle_stock(
            user_id=user_id,
            ticker=ticker,
            shares=shares,
            merchant_info=merchant_info,
        )

        return {
            "rail": "brokerage",
            "ticker": ticker,
            "shares": shares,
            "method": "alpaca_sell_t1",
            "amount_cents": amount_cents,
            "fee_cents": fee_cents,
            "sell_order": result.get("sell_order"),
            "credit_position": result.get("credit_position"),
            "status": "settled_t1",
        }

    # ── Jupiter DEX ─────────────────────────────────────────────────────

    async def get_swap_quote(
        self,
        input_mint: str,
        output_mint: str,
        amount: int,
    ) -> dict[str, Any]:
        """Jupiter DEX quote for crypto -> USDC swap."""
        quote_params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": str(amount),
            "slippageBps": "50",
        }

        if self._privacy is not None:
            resp = await self._privacy.secure_client.get(
                f"{self._config.JUPITER_API_URL}/quote",
                params=quote_params,
            )
        else:
            client = await self._client()
            resp = await client.get(
                f"{self._config.JUPITER_API_URL}/quote",
                params=quote_params,
            )
        resp.raise_for_status()
        quote = resp.json()

        return {
            "quote": {
                "input_mint": input_mint,
                "output_mint": output_mint,
                "in_amount": amount,
                "out_amount": int(quote.get("outAmount", 0)),
                "price_impact_pct": quote.get("priceImpactPct"),
            },
            "raw": quote,
        }

    async def execute_jupiter_swap(
        self,
        quote_response: dict[str, Any],
    ) -> str:
        """
        Execute a Jupiter v6 swap: POST the quote to /swap, deserialize the
        returned transaction, sign it with the authority keypair, submit to
        Solana RPC, and wait for confirmation.

        Args:
            quote_response: The raw JSON response from Jupiter /quote endpoint.

        Returns:
            The confirmed transaction signature (base-58).

        Raises:
            RuntimeError: If no SolanaClient is configured.
            httpx.HTTPStatusError: If the Jupiter /swap call fails.
            RuntimeError: If the transaction fails to confirm.
        """
        import base64

        from solders.transaction import Transaction  # type: ignore[import-untyped] as LegacyTransaction
        from solders.transaction import VersionedTransaction  # type: ignore[import-untyped]

        if self._solana is None:
            raise RuntimeError(
                "SolanaClient is required for Jupiter swap execution. "
                "Pass solana= to SettlementEngine.__init__."
            )

        swap_body = {
            "quoteResponse": quote_response,
            "userPublicKey": str(self._solana.authority_pubkey),
            "wrapAndUnwrapSol": True,
        }

        # 1. Request serialized swap transaction from Jupiter
        if self._privacy is not None:
            swap_resp = await self._privacy.secure_client.post(
                f"{self._config.JUPITER_API_URL}/swap",
                json=swap_body,
            )
        else:
            client = await self._client()
            swap_resp = await client.post(
                f"{self._config.JUPITER_API_URL}/swap",
                json=swap_body,
            )
        swap_resp.raise_for_status()
        swap_data = swap_resp.json()

        swap_transaction_b64 = swap_data["swapTransaction"]

        # If privacy layer is available, submit through Jito bundle for MEV protection
        if self._privacy is not None:
            jito_result = await self._privacy.execute_private_swap(
                input_mint=quote_response.get("inputMint", ""),
                output_mint=quote_response.get("outputMint", ""),
                amount=int(quote_response.get("inAmount", 0)),
                slippage_bps=int(quote_response.get("slippageBps", 50)),
                user_id=str(self._solana.authority_pubkey),
            )
            if jito_result.success:
                sig = jito_result.signature or jito_result.bundle_id
                log.info("jupiter_swap_private", signature=sig, route=jito_result.route)
                return sig
            # Fall through to public submission if private swap failed
            log.warning("private_swap_fallback", error=jito_result.error)

        raw_tx = base64.b64decode(swap_transaction_b64)

        # 2. Deserialize, sign, and send
        #    Jupiter v6 returns VersionedTransactions; fall back to legacy
        #    if versioned deserialization fails.
        rpc_client = await self._solana._ensure_client()
        bh_resp = await rpc_client.get_latest_blockhash(commitment="confirmed")
        recent_blockhash = bh_resp.value.blockhash

        try:
            # Versioned transaction path (Jupiter v6 default)
            versioned_tx = VersionedTransaction.from_bytes(raw_tx)

            # VersionedTransaction needs to be re-signed: create a new
            # message with fresh blockhash, then sign with authority.
            from solders.message import MessageV0  # type: ignore[import-untyped]
            from solders.keypair import Keypair as SoldersKeypair  # type: ignore[import-untyped]
            from solders.transaction import VersionedTransaction as VTx  # type: ignore[import-untyped]
            from solders.hash import Hash as SolHash  # type: ignore[import-untyped]

            msg = versioned_tx.message
            # Reconstruct with the fresh blockhash
            new_msg = MessageV0(
                header=msg.header,
                account_keys=msg.account_keys,
                recent_blockhash=SolHash.from_string(str(recent_blockhash)),
                instructions=msg.instructions,
                address_table_lookups=msg.address_table_lookups,
            )
            signed_tx = VTx(new_msg, [self._solana.authority])
            resp = await rpc_client.send_raw_transaction(bytes(signed_tx))
            sig = str(resp.value)
        except Exception:
            # Legacy transaction fallback
            log.debug("jupiter_swap_legacy_fallback")
            tx = LegacyTransaction.deserialize(raw_tx)
            tx.recent_blockhash = recent_blockhash
            tx.sign(self._solana.authority)
            resp = await rpc_client.send_transaction(tx, self._solana.authority)
            sig = str(resp.value)

        log.info("jupiter_swap_submitted", signature=sig)

        # 3. Wait for confirmation
        confirmed = await self._solana.confirm_transaction(sig)
        if not confirmed:
            raise RuntimeError(
                f"Jupiter swap transaction failed to confirm: {sig}"
            )

        log.info("jupiter_swap_confirmed", signature=sig)
        return sig

    # ── x402 (Coinbase) ─────────────────────────────────────────────────

    async def settle_via_x402(
        self,
        recipient: str,
        amount_usd: float,
        memo: str,
    ) -> dict[str, Any]:
        """
        Settle a payment via the Coinbase x402 protocol (HTTP 402 challenge-response).

        1. Makes initial POST to the x402 endpoint.
        2. If the server responds with 402 + X-Payment-Required header,
           the X402Client constructs a signed Solana SPL transfer (or EVM
           attestation) matching the payment requirements.
        3. Retries the request with the X-Payment header containing the
           signed transaction.
        4. Returns the server's response on success.

        Raises:
            ValueError: If x402 endpoint is not configured.
            RuntimeError: If SolanaClient is not available for signing.
            X402PaymentError: If the payment is rejected or the flow fails.
        """
        if not self._config.X402_ENDPOINT:
            raise ValueError("x402 endpoint not configured")

        x402 = await self._get_x402_client()

        result = await x402.pay(
            self._config.X402_ENDPOINT,
            recipient=recipient,
            amount_usd=amount_usd,
            memo=memo,
        )

        log.info(
            "x402_settlement_complete",
            recipient=_mask(recipient),
            status=result.get("status"),
            tx_ref=result.get("tx_hash", ""),
        )

        return result

    # ── Cross-chain bridge (Wormhole CCTP primary, CCIP fallback) ──────

    # Circle CCTP domain IDs for destination chains.
    CCTP_DOMAINS: dict[str, int] = {
        "ethereum": 0,
        "avalanche": 1,
        "optimism": 2,
        "arbitrum": 3,
        "solana": 5,
        "base": 6,
        "polygon": 7,
    }

    # Wormhole chain IDs.
    WORMHOLE_CHAIN_IDS: dict[str, int] = {
        "solana": 1,
        "ethereum": 2,
        "bsc": 4,
        "polygon": 5,
        "avalanche": 6,
        "arbitrum": 23,
        "optimism": 24,
        "base": 30,
    }

    async def bridge_cross_chain(
        self,
        destination_chain: str,
        token: str,
        amount: int,
        receiver: str,
        settlement_id: str,
    ) -> dict[str, Any]:
        """
        Cross-chain USDC transfer from Solana to an EVM destination.

        Strategy:
          1. Try Wormhole CCTP (Circle's native USDC burn/mint via Wormhole).
             This burns USDC on Solana and mints native USDC on the destination.
          2. If Wormhole fails and a CCIP router is configured, fall back to CCIP.
             CCIP on Solana is still emerging; this path activates when available.
        """
        # Attempt Wormhole CCTP first.
        try:
            result = await self._bridge_wormhole_cctp(
                destination_chain=destination_chain,
                amount=amount,
                receiver=receiver,
                settlement_id=settlement_id,
            )
            return result
        except Exception as wh_err:
            log.warning(
                "wormhole_cctp_failed",
                destination=destination_chain,
                error=str(wh_err),
            )

        # Fallback to CCIP if configured.
        if self._config.CHAINLINK_CCIP_ROUTER:
            try:
                result = await self._bridge_ccip_fallback(
                    destination_chain=destination_chain,
                    amount=amount,
                    receiver=receiver,
                    settlement_id=settlement_id,
                )
                return result
            except Exception as ccip_err:
                log.error(
                    "ccip_fallback_failed",
                    destination=destination_chain,
                    error=str(ccip_err),
                )
                raise RuntimeError(
                    f"All cross-chain bridges failed. "
                    f"Wormhole: {wh_err}, CCIP: {ccip_err}"
                ) from ccip_err

        raise RuntimeError(
            f"Wormhole CCTP bridge failed and no CCIP fallback configured: {wh_err}"
        )

    async def _bridge_wormhole_cctp(
        self,
        destination_chain: str,
        amount: int,
        receiver: str,
        settlement_id: str,
    ) -> dict[str, Any]:
        """
        Bridge USDC from Solana to an EVM chain via Wormhole CCTP.

        Flow:
          1. Build and submit a Wormhole CCTP transfer instruction on Solana.
             This calls Circle's TokenMessenger to burn USDC and emits a Wormhole VAA.
          2. Poll Circle's attestation API for the burn attestation.
          3. Return the tx signature and attestation data so the backend can
             relay the mint on the destination chain (or rely on automatic relayers).
        """
        if not self._config.WORMHOLE_CCTP_PROGRAM:
            raise ValueError("Wormhole CCTP program not configured")

        dest_domain = self.CCTP_DOMAINS.get(destination_chain)
        if dest_domain is None:
            raise ValueError(f"Unsupported CCTP destination: {destination_chain}")

        wh_chain_id = self.WORMHOLE_CHAIN_IDS.get(destination_chain)
        if wh_chain_id is None:
            raise ValueError(f"Unsupported Wormhole destination: {destination_chain}")

        if self._solana is None:
            raise RuntimeError("SolanaClient required for Wormhole CCTP bridge")

        log.info(
            "wormhole_cctp_bridge_start",
            destination=destination_chain,
            dest_domain=dest_domain,
            receiver=_mask(receiver),
        )

        # Build the Wormhole CCTP transfer instruction.
        # This instructs the Wormhole CCTP program on Solana to:
        #   1. Burn USDC via Circle TokenMessenger
        #   2. Post a Wormhole message with the burn attestation
        #   3. Relayers deliver the message to the destination chain
        #   4. Circle mints native USDC to the receiver
        from solders.pubkey import Pubkey  # type: ignore[import-untyped]
        from solders.instruction import Instruction, AccountMeta  # type: ignore[import-untyped]
        import struct

        wormhole_cctp_program = Pubkey.from_string(self._config.WORMHOLE_CCTP_PROGRAM)
        usdc_mint = Pubkey.from_string(self._config.USDC_MINT)
        core_bridge = Pubkey.from_string(self._config.WORMHOLE_CORE_BRIDGE)
        token_messenger = Pubkey.from_string(self._config.CIRCLE_TOKEN_MESSENGER)

        authority = self._solana.authority_pubkey

        # Derive the authority's USDC associated token account.
        from spl.token.constants import TOKEN_PROGRAM_ID, ASSOCIATED_TOKEN_PROGRAM_ID  # type: ignore[import-untyped]
        from solders.pubkey import Pubkey as Pk  # type: ignore[import-untyped]

        authority_ata, _ = Pk.find_program_address(
            [bytes(authority), bytes(TOKEN_PROGRAM_ID), bytes(usdc_mint)],
            ASSOCIATED_TOKEN_PROGRAM_ID,
        )

        # Encode instruction data:
        #   u8 instruction discriminator (1 = transfer_tokens_with_payload)
        #   u64 amount
        #   u32 destination_domain
        #   u16 destination_chain (wormhole)
        #   32 bytes mint_recipient (EVM address, left-padded to 32 bytes)
        # The receiver is an EVM hex address — pad to 32 bytes for Wormhole.
        receiver_clean = receiver.lower().replace("0x", "")
        receiver_bytes = bytes.fromhex(receiver_clean).rjust(32, b"\x00")

        ix_data = struct.pack(
            "<BQIh",
            1,              # discriminator: transfer_tokens_with_payload
            amount,         # USDC amount in 6-decimal units
            dest_domain,    # Circle CCTP domain
            wh_chain_id,    # Wormhole chain ID
        ) + receiver_bytes

        accounts = [
            AccountMeta(authority, is_signer=True, is_writable=True),        # payer
            AccountMeta(authority_ata, is_signer=False, is_writable=True),    # source USDC ATA
            AccountMeta(usdc_mint, is_signer=False, is_writable=True),       # USDC mint (burn)
            AccountMeta(core_bridge, is_signer=False, is_writable=False),    # Wormhole core
            AccountMeta(token_messenger, is_signer=False, is_writable=False), # Circle messenger
            AccountMeta(TOKEN_PROGRAM_ID, is_signer=False, is_writable=False),
        ]

        ix = Instruction(wormhole_cctp_program, ix_data, accounts)

        # Submit the transaction.
        tx_sig = await self._solana.send_instruction(ix)
        log.info("wormhole_cctp_tx_submitted", signature=tx_sig)

        # Wait for confirmation.
        confirmed = await self._solana.confirm_transaction(tx_sig)
        if not confirmed:
            raise RuntimeError(f"Wormhole CCTP transaction failed to confirm: {tx_sig}")

        log.info("wormhole_cctp_tx_confirmed", signature=tx_sig)

        # Poll Circle attestation API for the burn message hash.
        attestation = await self._poll_circle_attestation(tx_sig)

        return {
            "bridge_method": "wormhole_cctp",
            "destination_chain": destination_chain,
            "amount": amount,
            "receiver": receiver,
            "tx_signature": tx_sig,
            "circle_attestation": attestation,
            "status": "bridging",
        }

    async def _poll_circle_attestation(
        self,
        tx_signature: str,
        max_attempts: int = 30,
        poll_interval_seconds: float = 2.0,
    ) -> dict[str, Any]:
        """
        Poll Circle's attestation API until the burn attestation is available.

        The attestation is needed to mint USDC on the destination chain.
        Automatic Wormhole relayers handle this, but we fetch the attestation
        for tracking and manual relay if needed.
        """
        import asyncio

        attestation_url = f"{self._config.CIRCLE_ATTESTATION_API}/v1/attestations"

        for attempt in range(max_attempts):
            try:
                if self._privacy is not None:
                    resp = await self._privacy.secure_client.get(
                        attestation_url,
                        params={"transactionHash": tx_signature},
                    )
                else:
                    client = await self._client()
                    resp = await client.get(
                        attestation_url,
                        params={"transactionHash": tx_signature},
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    if data.get("status") == "complete":
                        log.info(
                            "circle_attestation_received",
                            tx_signature=tx_signature,
                            attempt=attempt + 1,
                        )
                        return {
                            "status": "complete",
                            "attestation": data.get("attestation", ""),
                            "message_hash": data.get("messageHash", ""),
                        }
            except Exception as e:
                log.debug(
                    "circle_attestation_poll_error",
                    attempt=attempt + 1,
                    error=str(e),
                )

            if attempt < max_attempts - 1:
                await asyncio.sleep(poll_interval_seconds)

        log.warning(
            "circle_attestation_timeout",
            tx_signature=tx_signature,
            max_attempts=max_attempts,
        )
        return {
            "status": "pending",
            "message": "Attestation not yet available; relayers will complete the mint.",
        }

    async def _bridge_ccip_fallback(
        self,
        destination_chain: str,
        amount: int,
        receiver: str,
        settlement_id: str,
    ) -> dict[str, Any]:
        """
        Fallback cross-chain bridge via Chainlink CCIP.

        This path will become primary once Chainlink ships native Solana CCIP
        support. Until then, it routes through the CRE node's CCIP capability
        endpoint if configured.
        """
        if not self._config.CHAINLINK_CCIP_ROUTER:
            raise ValueError("CCIP router not configured")

        log.info(
            "ccip_fallback_bridge_start",
            destination=destination_chain,
            receiver=_mask(receiver),
        )

        ccip_endpoint = f"{self._config.CHAINLINK_CCIP_ROUTER}/v1/ccip/send"
        ccip_body = {
            "destination_chain_selector": destination_chain,
            "receiver": receiver,
            "token_amounts": [
                {
                    "token": self._config.USDC_MINT,
                    "amount": amount,
                },
            ],
            "data": {
                "settlement_id": settlement_id,
                "source_chain": "solana",
            },
            "fee_token": self._config.USDC_MINT,
            "extra_args": {"gas_limit": 200_000},
        }

        if self._privacy is not None:
            resp = await self._privacy.secure_client.post(
                ccip_endpoint, json=ccip_body,
            )
        else:
            client = await self._client()
            resp = await client.post(
                ccip_endpoint, json=ccip_body, timeout=30.0,
            )
        resp.raise_for_status()

        result = resp.json()
        message_id = result.get("message_id", "")
        if not message_id:
            raise RuntimeError("CCIP returned empty message_id")

        log.info(
            "ccip_fallback_bridge_sent",
            message_id=message_id,
            destination=destination_chain,
        )

        return {
            "bridge_method": "ccip",
            "destination_chain": destination_chain,
            "amount": amount,
            "receiver": receiver,
            "ccip_message_id": message_id,
            "status": "bridging",
        }

    # ── Stock settlement ────────────────────────────────────────────────

    async def settle_stock(
        self,
        user_id: str,
        ticker: str,
        shares: float,
        merchant_info: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Escrow equity value -> T+1 throughput -> create short-term credit position.

        Returns escrow order details and the T+1 credit position to be created.
        """
        log.info("settle_stock", user_id=_mask(user_id), ticker=_mask(ticker, 2, 0))

        # Execute equity escrow via Alpaca
        sell_order = await self._brokerage.sell_shares(user_id, ticker, shares)

        # The cash won't be available until T+1, so we create a short-term
        # credit position that auto-settles when the proceeds arrive
        credit_position = {
            "type": "t1_bridge",
            "user_id": user_id,
            "ticker": ticker,
            "shares": shares,
            "sell_order_id": sell_order.get("id"),
            "expected_proceeds_cents": int(float(sell_order.get("notional", 0)) * 100),
            "settlement_date": "T+1",
            "status": "pending_settlement",
        }

        return {
            "sell_order": sell_order,
            "credit_position": credit_position,
        }
