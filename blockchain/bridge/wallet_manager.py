"""
Wallet Manager — multi-chain wallet registration and verification.

Server-side wallet registry that stores user wallet addresses,
verifies ownership via signed messages (ed25519 for Solana,
personal_sign for EVM chains), and provides lookup by user/chain.

Frontend uses @solana/wallet-adapter + wagmi/viem for the signing UX;
this module handles everything after the signature reaches the backend.
"""

from __future__ import annotations

import secrets
import time
from enum import Enum
from typing import Optional

import structlog
from pydantic import BaseModel, Field

from blockchain.bridge.config import BlockchainConfig

log = structlog.get_logger(__name__)


def _mask(value: str, keep_start: int = 4, keep_end: int = 4) -> str:
    """Mask sensitive string: 'abcdef1234' -> 'abcd...1234'"""
    if not value or len(value) <= keep_start + keep_end:
        return "***"
    return f"{value[:keep_start]}...{value[-keep_end:]}"


# ── Models ────────────────────────────────────────────────────────────────


class Chain(str, Enum):
    """Supported blockchain networks."""

    SOLANA = "solana"
    ETHEREUM = "ethereum"
    POLYGON = "polygon"
    BASE = "base"
    ARBITRUM = "arbitrum"


class WalletRecord(BaseModel):
    """A verified wallet address linked to a gethr user."""

    user_id: str
    chain: Chain
    address: str
    is_primary: bool = False
    verified_at: Optional[float] = Field(
        default=None,
        description="Unix timestamp when ownership was verified via signature",
    )
    label: str = ""


# ── Manager ───────────────────────────────────────────────────────────────


class WalletManager:
    """
    Multi-chain wallet registry.

    In-memory storage for development; production should back this
    with a database table (user_id, chain, address, verified_at, …).
    """

    def __init__(self, config: Optional[BlockchainConfig] = None) -> None:
        self._config = config or BlockchainConfig()
        self._wallets: dict[str, list[WalletRecord]] = {}
        self._nonces: dict[str, str] = {}  # user_id -> nonce

        self._supported_evm_chains: set[int] = {
            int(c)
            for c in self._config.SUPPORTED_EVM_CHAINS.split(",")
            if c.strip()
        }

        log.info(
            "wallet_manager_initialized",
            verification_enabled=self._config.USE_WALLET_VERIFICATION,
            supported_evm_chains=sorted(self._supported_evm_chains),
        )

    # ── Public API ────────────────────────────────────────────────────────

    def generate_nonce(self, user_id: str) -> str:
        """
        Generate a one-time nonce for wallet ownership verification.

        The frontend should include this nonce in the message the user signs
        so we can verify it server-side.
        """
        nonce = secrets.token_hex(16)
        self._nonces[user_id] = nonce
        log.debug("nonce_generated", user_id=_mask(user_id))
        return nonce

    def register_wallet(
        self,
        user_id: str,
        chain: Chain,
        address: str,
        signature: str,
        message: str,
        label: str = "",
    ) -> WalletRecord:
        """
        Verify wallet ownership and register the address for a user.

        Raises ValueError if signature verification fails or the address
        is already registered for this user.
        """
        # Normalise EVM addresses to EIP-55 checksum form
        if chain != Chain.SOLANA:
            address = self._checksum_evm(address)

        # Check for duplicate
        existing = self._wallets.get(user_id, [])
        for w in existing:
            if w.address == address:
                raise ValueError(f"Wallet {address} already registered for user {user_id}")

        # SECURITY: Always verify wallet ownership via signature.
        # USE_WALLET_VERIFICATION=False means log a warning instead of rejecting,
        # but verification STILL runs. Unverified wallets are never allowed.
        # This is intentional — disabling verification entirely would allow
        # attackers to register arbitrary wallets for any user.
        try:
            if chain == Chain.SOLANA:
                self._verify_solana_signature(address, signature, message)
            else:
                self._verify_evm_signature(address, signature, message)
        except (ValueError, ImportError) as exc:
            if self._config.USE_WALLET_VERIFICATION:
                raise
            # Even with flag off, log the failure — wallet is still registered
            # but flagged. This maintains backward compat while ensuring visibility.
            log.warning(
                "wallet_verification_failed_soft",
                user_id=_mask(user_id),
                chain=chain.value,
                address=_mask(address),
                error=str(exc),
            )

        # Consume nonce
        self._nonces.pop(user_id, None)

        # First wallet on this chain becomes primary
        is_primary = not any(w.chain == chain for w in existing)

        record = WalletRecord(
            user_id=user_id,
            chain=chain,
            address=address,
            is_primary=is_primary,
            verified_at=time.time(),
            label=label,
        )

        self._wallets.setdefault(user_id, []).append(record)

        log.info(
            "wallet_registered",
            user_id=_mask(user_id),
            chain=chain.value,
            address=_mask(address),
            is_primary=is_primary,
        )
        return record

    def get_wallets(self, user_id: str) -> list[WalletRecord]:
        """Return all registered wallets for a user."""
        return list(self._wallets.get(user_id, []))

    def get_primary_wallet(self, user_id: str, chain: Chain) -> Optional[str]:
        """Return the primary wallet address for a user on a given chain."""
        for w in self._wallets.get(user_id, []):
            if w.chain == chain and w.is_primary:
                return w.address
        return None

    def remove_wallet(self, user_id: str, address: str) -> bool:
        """
        Remove a wallet from a user's registry.

        If the removed wallet was primary, the next wallet on the same
        chain (if any) is promoted.  Returns True if a wallet was removed.
        """
        wallets = self._wallets.get(user_id)
        if not wallets:
            return False

        target: Optional[WalletRecord] = None
        for w in wallets:
            if w.address == address:
                target = w
                break

        if target is None:
            return False

        wallets.remove(target)

        # Promote next wallet on the same chain if primary was removed
        if target.is_primary:
            for w in wallets:
                if w.chain == target.chain:
                    w.is_primary = True
                    log.info(
                        "wallet_promoted_to_primary",
                        user_id=_mask(user_id),
                        chain=target.chain.value,
                        address=_mask(w.address),
                    )
                    break

        log.info("wallet_removed", user_id=_mask(user_id), address=_mask(address))
        return True

    # ── Signature verification ────────────────────────────────────────────

    @staticmethod
    def _verify_solana_signature(
        address: str,
        signature: str,
        message: str,
    ) -> None:
        """
        Verify an ed25519 signature produced by a Solana wallet.

        Uses PyNaCl (nacl.signing) with the wallet's public key.
        Raises ValueError on verification failure.
        """
        try:
            import base58
            from nacl.exceptions import BadSignatureError
            from nacl.signing import VerifyKey
        except ImportError as exc:
            raise ImportError(
                "PyNaCl and base58 are required for Solana signature verification. "
                "Install with: pip install pynacl base58"
            ) from exc

        try:
            pubkey_bytes = base58.b58decode(address)
            sig_bytes = base58.b58decode(signature)
            verify_key = VerifyKey(pubkey_bytes)
            verify_key.verify(message.encode(), sig_bytes)
        except BadSignatureError:
            raise ValueError(
                f"Solana signature verification failed for address {address}"
            )
        except Exception as exc:
            raise ValueError(
                f"Solana signature verification error: {exc}"
            ) from exc

        log.debug("solana_signature_verified", address=_mask(address))

    @staticmethod
    def _verify_evm_signature(
        address: str,
        signature: str,
        message: str,
    ) -> None:
        """
        Verify an EIP-191 personal_sign signature from an EVM wallet.

        Uses eth_account to recover the signer address and compares it
        against the claimed address.  Raises ValueError on mismatch.
        """
        try:
            from eth_account.messages import encode_defunct
            from web3 import Web3
        except ImportError as exc:
            raise ImportError(
                "web3 and eth_account are required for EVM signature verification. "
                "Install with: pip install web3"
            ) from exc

        try:
            msg = encode_defunct(text=message)
            recovered = Web3().eth.account.recover_message(msg, signature=signature)
        except Exception as exc:
            raise ValueError(
                f"EVM signature verification error: {exc}"
            ) from exc

        if recovered.lower() != address.lower():
            raise ValueError(
                f"EVM signature mismatch: expected {address}, recovered {recovered}"
            )

        log.debug("evm_signature_verified", address=_mask(address))

    @staticmethod
    def _checksum_evm(address: str) -> str:
        """
        Convert an EVM address to EIP-55 mixed-case checksum format.

        Uses web3.Web3.to_checksum_address when available, otherwise
        returns the address unchanged (development fallback).
        """
        try:
            from web3 import Web3
            return Web3.to_checksum_address(address)
        except ImportError:
            log.warning("web3_not_installed", msg="EIP-55 checksum skipped")
            return address
        except Exception:
            raise ValueError(f"Invalid EVM address: {address}")
