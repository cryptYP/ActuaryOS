"""
Thin async Solana RPC client for the gethr bridge layer.

Wraps solders/solana-py primitives so the rest of the bridge never
touches raw RPC JSON directly.
"""

from __future__ import annotations

import asyncio
import hashlib
import uuid as _uuid
from typing import Optional

import structlog
from solana.rpc.async_api import AsyncClient
from solana.rpc.commitment import Confirmed
from solders.compute_budget import set_compute_unit_limit, set_compute_unit_price  # type: ignore[import-untyped]
from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
from solders.message import Message  # type: ignore[import-untyped]
from solders.signature import Signature  # type: ignore[import-untyped]
from solders.transaction import Transaction  # type: ignore[import-untyped]
from solders.keypair import Keypair  # type: ignore[import-untyped]
from solders.pubkey import Pubkey  # type: ignore[import-untyped]

log = structlog.get_logger(__name__)

_DEFAULT_COMPUTE_UNITS = 200_000
_DEFAULT_COMPUTE_UNIT_PRICE = 1  # microlamports
_MAX_RETRIES = 3
_RETRY_BASE_DELAY = 0.1  # seconds


def _mask(value: str, keep_start: int = 4, keep_end: int = 4) -> str:
    """Mask sensitive string: 'abcdef1234' -> 'abcd...1234'"""
    if not value or len(value) <= keep_start + keep_end:
        return "***"
    return f"{value[:keep_start]}...{value[-keep_end:]}"


def _mask_url(url: str) -> str:
    """Mask RPC URL to hide any auth tokens in path or query params."""
    from urllib.parse import urlparse
    parsed = urlparse(url)
    # If the URL has a path with potential auth tokens or query params, mask them
    if parsed.query or len(parsed.path) > 20:
        return f"{parsed.scheme}://{parsed.hostname}/***/***"
    return f"{parsed.scheme}://{parsed.hostname}{parsed.path}"


def _is_retryable(exc: Exception) -> bool:
    exc_str = str(exc).lower()
    if "429" in exc_str or "too many requests" in exc_str:
        return True
    if "503" in exc_str or "service unavailable" in exc_str:
        return True
    if any(kw in exc_str for kw in ("connection", "timeout", "reset", "eof")):
        return True
    return False


async def _retry_rpc(coro_factory, *, max_retries: int = _MAX_RETRIES, base_delay: float = _RETRY_BASE_DELAY):
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries + 1):
        try:
            return await coro_factory()
        except Exception as exc:
            last_exc = exc
            if attempt < max_retries and _is_retryable(exc):
                delay = base_delay * (2 ** attempt)
                log.warning(
                    "rpc_retry",
                    attempt=attempt + 1,
                    max_retries=max_retries,
                    delay=delay,
                    error=str(exc),
                )
                await asyncio.sleep(delay)
            else:
                raise
    raise last_exc  # type: ignore[misc]


def _decompile_instructions(tx: Transaction) -> list[Instruction]:
    """Extract full Instruction objects from a compiled Transaction message."""
    msg = tx.message
    header = msg.header
    keys = msg.account_keys
    n_keys = len(keys)

    instructions: list[Instruction] = []
    for ci in msg.instructions:
        program_id = keys[ci.program_id_index]
        account_metas: list[AccountMeta] = []
        for idx in ci.accounts:
            key = keys[idx]
            is_signer = idx < header.num_required_signatures
            if is_signer:
                is_writable = idx < (header.num_required_signatures - header.num_readonly_signed_accounts)
            else:
                is_writable = idx < (n_keys - header.num_readonly_unsigned_accounts)
            account_metas.append(AccountMeta(key, is_signer=is_signer, is_writable=is_writable))
        instructions.append(Instruction(program_id, bytes(ci.data), account_metas))
    return instructions


class SolanaClient:
    """Lightweight async wrapper around Solana JSON-RPC."""

    def __init__(
        self,
        rpc_url: str,
        authority_keypair: str,
        compute_units: int = _DEFAULT_COMPUTE_UNITS,
        compute_unit_price: int = _DEFAULT_COMPUTE_UNIT_PRICE,
    ) -> None:
        self._rpc_url = rpc_url
        self._client: Optional[AsyncClient] = None
        self._authority = self._load_keypair(authority_keypair)
        self._compute_units = compute_units
        self._compute_unit_price = compute_unit_price

    # ── lifecycle ───────────────────────────────────────────────────────

    async def _ensure_client(self) -> AsyncClient:
        if self._client is None:
            self._client = AsyncClient(self._rpc_url, commitment=Confirmed)
        return self._client

    def _ws_url(self) -> str:
        url = self._rpc_url
        if url.startswith("https://"):
            return url.replace("https://", "wss://", 1)
        if url.startswith("http://"):
            return url.replace("http://", "ws://", 1)
        return url

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None

    # ── public helpers ──────────────────────────────────────────────────

    @property
    def authority(self) -> Keypair:
        return self._authority

    @property
    def authority_pubkey(self) -> Pubkey:
        return self._authority.pubkey()

    def _build_compute_budget_ixs(self) -> list[Instruction]:
        return [
            set_compute_unit_limit(self._compute_units),
            set_compute_unit_price(self._compute_unit_price),
        ]

    def derive_pda(
        self,
        seeds: list[bytes],
        program_id: Pubkey,
    ) -> tuple[Pubkey, int]:
        """Derive a program-derived address and its bump seed."""
        pubkey, bump = Pubkey.find_program_address(seeds, program_id)
        return pubkey, bump

    @staticmethod
    def uuid_to_bytes(uid: str) -> bytes:
        """Convert a UUID string to a 16-byte representation for PDA seeds."""
        return _uuid.UUID(uid).bytes

    @staticmethod
    def uuid_to_u64(uid: str) -> int:
        """
        Convert a UUID to a deterministic u64 (first 8 bytes as little-endian).

        The on-chain program uses u64 auth_id, so we hash the UUID and take
        the lower 8 bytes to get a collision-resistant u64.
        """
        digest = hashlib.sha256(uid.encode()).digest()
        return int.from_bytes(digest[:8], "little")

    async def get_account_data(self, pubkey: Pubkey) -> Optional[bytes]:
        """Fetch raw account data, returning None if the account doesn't exist."""
        client = await self._ensure_client()
        resp = await _retry_rpc(
            lambda: client.get_account_info(pubkey, commitment=Confirmed)
        )
        account = resp.value
        if account is None:
            return None
        return bytes(account.data)

    async def get_multiple_accounts(self, pubkeys: list[Pubkey]) -> list[Optional[bytes]]:
        """Fetch multiple accounts in a single RPC call, returning raw data or None per key."""
        client = await self._ensure_client()
        resp = await _retry_rpc(
            lambda: client.get_multiple_accounts(pubkeys, commitment=Confirmed)
        )
        results: list[Optional[bytes]] = []
        for account in resp.value:
            if account is None:
                results.append(None)
            else:
                results.append(bytes(account.data))
        return results

    async def send_transaction(self, tx: Transaction) -> str:
        """Sign and send a transaction, returning the base-58 signature."""
        client = await self._ensure_client()

        # Fetch a recent blockhash
        bh_resp = await _retry_rpc(
            lambda: client.get_latest_blockhash(commitment=Confirmed)
        )
        blockhash = bh_resp.value.blockhash

        # Decompile original instructions and prepend compute budget
        original_ixs = _decompile_instructions(tx)
        all_ixs = self._build_compute_budget_ixs() + original_ixs

        # Rebuild transaction with compute budget instructions
        msg = Message.new_with_blockhash(all_ixs, self._authority.pubkey(), blockhash)
        new_tx = Transaction.new_unsigned(msg)
        new_tx.sign([self._authority], msg.recent_blockhash)

        resp = await _retry_rpc(
            lambda: client.send_transaction(new_tx, self._authority)
        )
        sig = str(resp.value)
        log.info("transaction_sent", tx_ref=sig)
        return sig

    async def confirm_transaction(self, signature: str, timeout: float = 30.0) -> bool:
        """Wait for transaction confirmation."""
        client = await self._ensure_client()
        try:
            resp = await _retry_rpc(
                lambda: client.confirm_transaction(
                    signature,
                    commitment=Confirmed,
                    sleep_seconds=0.5,
                )
            )
            return resp.value is not None
        except Exception as exc:
            log.warning("confirm_timeout", signature=signature, error=str(exc))
            return False

    async def confirm_transaction_ws(self, signature: str, timeout: float = 30.0) -> bool:
        """Wait for transaction confirmation via WebSocket subscription."""
        from solana.rpc.websocket_api import connect

        ws_url = self._ws_url()
        try:
            async with connect(ws_url) as ws:
                sig_obj = Signature.from_string(signature)
                await ws.signature_subscribe(sig_obj, commitment=Confirmed)

                # First message is the subscription acknowledgement
                first_msg = await asyncio.wait_for(ws.__anext__(), timeout=timeout)
                _ = first_msg

                # Second message is the actual confirmation notification
                confirmation = await asyncio.wait_for(ws.__anext__(), timeout=timeout)
                if hasattr(confirmation, "result"):
                    err = getattr(confirmation.result, "err", None) if hasattr(confirmation.result, "err") else None
                    if err is not None:
                        log.warning("ws_confirm_error", signature=signature, error=str(err))
                        return False
                log.info("ws_confirmed", signature=signature)
                return True
        except asyncio.TimeoutError:
            log.warning("ws_confirm_timeout", signature=signature)
            return False
        except Exception as exc:
            log.warning("ws_confirm_failed", signature=signature, error=str(exc))
            return await self.confirm_transaction(signature, timeout=timeout)

    async def health_check(self) -> bool:
        """Validate RPC connectivity by fetching the node version."""
        client = await self._ensure_client()
        try:
            resp = await _retry_rpc(lambda: client.get_version())
            version = resp.value
            log.info("health_check_ok", solana_version=str(version))
            return True
        except Exception as exc:
            log.error("health_check_failed", error=str(exc))
            return False

    # ── private ─────────────────────────────────────────────────────────

    @staticmethod
    def _load_keypair(raw: str) -> Keypair:
        """Load a keypair from base-58 string or JSON file path."""
        if not raw:
            raise ValueError(
                "No authority keypair configured. "
                "Set SOLANA_AUTHORITY_KEYPAIR to a base-58 secret key or JSON file path. "
                "Ephemeral keypairs are not allowed in production."
            )

        import json
        from pathlib import Path

        path = Path(raw).expanduser()
        if path.exists():
            data = json.loads(path.read_text())
            return Keypair.from_bytes(bytes(data))

        # Assume base-58 encoded secret key
        from solders.keypair import Keypair as _Kp  # type: ignore[import-untyped]

        return _Kp.from_base58_string(raw)
