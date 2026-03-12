"""
KYC Bridge — ZK-KYC attestations for uncollateralized credit tiers.

Manages on-chain KYC attestation records that gate access to
uncollateralized lending limits.
"""

from __future__ import annotations

import hashlib
import os
import struct
import time
from enum import IntEnum
from typing import Any, Optional

import structlog
from solders.pubkey import Pubkey  # type: ignore[import-untyped]

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.solana_client import SolanaClient

log = structlog.get_logger(__name__)


def _mask(value: str, keep_start: int = 4, keep_end: int = 4) -> str:
    """Mask sensitive string: 'abcdef1234' -> 'abcd...1234'"""
    if not value or len(value) <= keep_start + keep_end:
        return "***"
    return f"{value[:keep_start]}...{value[-keep_end:]}"


class CreditTier(IntEnum):
    """Uncollateralized credit tiers gated by KYC level."""

    NO_CREDIT = 0
    TIER_1 = 1       # $500 limit
    TIER_2 = 2       # $2,000 limit
    TIER_3 = 3       # $10,000 limit
    INSTITUTIONAL = 4  # $100,000 limit


# Tier -> uncollateralized limit in cents
TIER_LIMITS_CENTS: dict[CreditTier, int] = {
    CreditTier.NO_CREDIT: 0,
    CreditTier.TIER_1: 50_000,       # $500
    CreditTier.TIER_2: 200_000,      # $2,000
    CreditTier.TIER_3: 1_000_000,    # $10,000
    CreditTier.INSTITUTIONAL: 10_000_000,  # $100,000
}

# KYC provider -> minimum tier they can issue
PROVIDER_MAX_TIER: dict[str, CreditTier] = {
    "synaps": CreditTier.TIER_2,
    "sumsub": CreditTier.TIER_3,
    "worldid": CreditTier.TIER_1,
    "polygon_id": CreditTier.TIER_2,
    "manual_review": CreditTier.INSTITUTIONAL,
}


class KycBridge:
    """
    ZK-KYC attestation bridge.

    Creates, queries, and revokes on-chain attestation records that
    determine a user's uncollateralized credit limit.
    """

    def __init__(self, solana: SolanaClient, config: BlockchainConfig) -> None:
        self._solana = solana
        self._config = config
        self._kyc_program = Pubkey.from_string(config.KYC_GATE_PROGRAM_ID)
        # In-memory attestation store (production: on-chain via kyc_gate program)
        self._attestations: dict[str, dict[str, Any]] = {}

    async def create_attestation(
        self,
        user_pubkey: str,
        kyc_level: int,
        provider: str,
        validity_days: int = 365,
    ) -> dict[str, Any]:
        """
        Create a KYC attestation for uncollateralized credit access.

        Args:
            user_pubkey: User's Solana wallet address.
            kyc_level: KYC verification level (1-4).
            provider: KYC provider name (synaps, sumsub, worldid, polygon_id, manual_review).
            validity_days: How many days the attestation is valid.

        Returns:
            dict with attestation details, credit tier, and uncollateralized limit.
        """
        # Validate provider can issue this tier
        credit_tier = CreditTier(min(kyc_level, CreditTier.INSTITUTIONAL))
        provider_max = PROVIDER_MAX_TIER.get(provider.lower(), CreditTier.TIER_1)

        if credit_tier > provider_max:
            log.warning(
                "kyc_tier_exceeds_provider_max",
                user=_mask(user_pubkey),
                provider=provider,
            )
            credit_tier = provider_max

        user_pk = Pubkey.from_string(user_pubkey)
        attestation_pda, bump = self._solana.derive_pda(
            [b"kyc_attestation", bytes(user_pk)],
            self._kyc_program,
        )

        now = int(time.time())
        expires_at = now + (validity_days * 86400)

        # Generate a random salt to prevent brute-forcing of tier from hash.
        # Hash = SHA256(salt + provider + user_pubkey + tier) — non-deterministic
        # per attestation. Salt is stored alongside the hash for verification.
        salt = os.urandom(32)
        attestation_hash = hashlib.sha256(
            salt + provider.encode() + user_pubkey.encode() + struct.pack("<B", credit_tier)
        ).hexdigest()

        attestation = {
            "user_pubkey": user_pubkey,
            "attestation_pda": str(attestation_pda),
            "credit_tier": credit_tier,
            "credit_tier_name": credit_tier.name,
            "uncollateralized_limit_cents": TIER_LIMITS_CENTS[credit_tier],
            "provider": provider,
            "kyc_level": kyc_level,
            "created_at": now,
            "expires_at": expires_at,
            "validity_days": validity_days,
            "bump": bump,
            "status": "active",
            "salt": salt.hex(),
            "attestation_hash": attestation_hash,
        }

        if self._config.USE_ZK_KYC:
            # Build on-chain attestation transaction
            tx_sig = await self._create_onchain_attestation(
                user_pk=user_pk,
                attestation_pda=attestation_pda,
                credit_tier=credit_tier,
                provider=provider,
                expires_at=expires_at,
            )
            attestation["tx_sig"] = tx_sig
        else:
            attestation["tx_sig"] = None

        self._attestations[user_pubkey] = attestation

        # SECURITY: Never log tier + wallet together — log them separately
        log.info(
            "kyc_attestation_created",
            user=_mask(user_pubkey),
            provider=provider,
            expires_at=expires_at,
            attestation_hash=_mask(attestation_hash, 8, 0),
        )

        return attestation

    async def get_attestation(self, user_pubkey: str) -> dict[str, Any]:
        """
        Get a user's KYC attestation and credit tier.

        Returns:
            dict with credit_tier, uncollateralized_limit_cents, and attestation metadata.
            Returns NO_CREDIT tier if no attestation found or attestation expired.
        """
        # Check in-memory first
        attestation = self._attestations.get(user_pubkey)

        if attestation is None:
            # Try on-chain lookup
            if self._config.USE_ZK_KYC:
                attestation = await self._get_onchain_attestation(user_pubkey)

        if attestation is None:
            return {
                "user_pubkey": user_pubkey,
                "credit_tier": CreditTier.NO_CREDIT,
                "credit_tier_name": CreditTier.NO_CREDIT.name,
                "uncollateralized_limit_cents": 0,
                "status": "none",
            }

        # Check expiry
        now = int(time.time())
        if attestation.get("expires_at", 0) < now:
            log.info("kyc_attestation_expired", user=_mask(user_pubkey))
            return {
                "user_pubkey": user_pubkey,
                "credit_tier": CreditTier.NO_CREDIT,
                "credit_tier_name": CreditTier.NO_CREDIT.name,
                "uncollateralized_limit_cents": 0,
                "status": "expired",
                "expired_at": attestation.get("expires_at"),
            }

        # Check revocation
        if attestation.get("status") == "revoked":
            return {
                "user_pubkey": user_pubkey,
                "credit_tier": CreditTier.NO_CREDIT,
                "credit_tier_name": CreditTier.NO_CREDIT.name,
                "uncollateralized_limit_cents": 0,
                "status": "revoked",
            }

        return attestation

    async def revoke(self, user_pubkey: str) -> dict[str, Any]:
        """Revoke a user's KYC attestation."""
        attestation = self._attestations.get(user_pubkey)

        if attestation is None:
            raise ValueError(f"No attestation found for {user_pubkey}")

        attestation["status"] = "revoked"

        if self._config.USE_ZK_KYC:
            user_pk = Pubkey.from_string(user_pubkey)
            attestation_pda, _ = self._solana.derive_pda(
                [b"kyc_attestation", bytes(user_pk)],
                self._kyc_program,
            )
            tx_sig = await self._revoke_onchain(attestation_pda)
            attestation["revoke_tx_sig"] = tx_sig

        log.info("kyc_attestation_revoked", user=_mask(user_pubkey))

        return {
            "user_pubkey": user_pubkey,
            "status": "revoked",
            "tx_sig": attestation.get("revoke_tx_sig"),
        }

    # ── Private: on-chain interactions ──────────────────────────────────

    async def _create_onchain_attestation(
        self,
        user_pk: Pubkey,
        attestation_pda: Pubkey,
        credit_tier: CreditTier,
        provider: str,
        expires_at: int,
    ) -> str:
        """Create attestation on-chain via kyc_gate program."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
        from solders.pubkey import Pubkey as _Pk  # type: ignore[import-untyped]

        SYSTEM_PROGRAM = _Pk.from_string("11111111111111111111111111111111")

        disc = hashlib.sha256(b"global:create_attestation").digest()[:8]

        # Provider as 32-byte padded string
        provider_bytes = provider.encode().ljust(32, b"\x00")[:32]
        ix_data = disc + struct.pack("<B", credit_tier) + provider_bytes + struct.pack("<q", expires_at)

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=True),
            AccountMeta(user_pk, is_signer=False, is_writable=False),
            AccountMeta(attestation_pda, is_signer=False, is_writable=True),
            AccountMeta(SYSTEM_PROGRAM, is_signer=False, is_writable=False),
        ]

        ix = Instruction(self._kyc_program, ix_data, accounts)
        tx = Transaction().add(ix)
        return await self._solana.send_transaction(tx)

    async def _get_onchain_attestation(self, user_pubkey: str) -> Optional[dict[str, Any]]:
        """Read attestation from on-chain account."""
        user_pk = Pubkey.from_string(user_pubkey)
        attestation_pda, bump = self._solana.derive_pda(
            [b"kyc_attestation", bytes(user_pk)],
            self._kyc_program,
        )

        data = await self._solana.get_account_data(attestation_pda)
        if data is None:
            return None

        # Parse: discriminator(8) + user(32) + tier(1) + provider(32) + expires_at(8) + status(1) + bump(1)
        offset = 8
        _user = data[offset : offset + 32]
        offset += 32
        tier = data[offset]
        offset += 1
        provider = data[offset : offset + 32].rstrip(b"\x00").decode("utf-8", errors="replace")
        offset += 32
        expires_at = struct.unpack_from("<q", data, offset)[0]
        offset += 8
        status = data[offset]

        credit_tier = CreditTier(min(tier, CreditTier.INSTITUTIONAL))

        return {
            "user_pubkey": user_pubkey,
            "attestation_pda": str(attestation_pda),
            "credit_tier": credit_tier,
            "credit_tier_name": credit_tier.name,
            "uncollateralized_limit_cents": TIER_LIMITS_CENTS[credit_tier],
            "provider": provider,
            "kyc_level": tier,
            "expires_at": expires_at,
            "bump": bump,
            "status": "active" if status == 0 else "revoked",
        }

    async def _revoke_onchain(self, attestation_pda: Pubkey) -> str:
        """Revoke attestation on-chain."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]

        disc = hashlib.sha256(b"global:revoke_attestation").digest()[:8]

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=True),
            AccountMeta(attestation_pda, is_signer=False, is_writable=True),
        ]

        ix = Instruction(self._kyc_program, disc, accounts)
        tx = Transaction().add(ix)
        return await self._solana.send_transaction(tx)
