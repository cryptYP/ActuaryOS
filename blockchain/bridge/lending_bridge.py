"""
Lending Bridge — Python interface to the gethr_lending Anchor program.

Provides async methods for all lending program instructions:
create_position, repay, close_position, get_position, and liquidate (default_position).

Feature-flagged via USE_ONCHAIN_LENDING in BlockchainConfig.
When disabled, operations use an in-memory store for off-chain simulation.
"""

from __future__ import annotations

import hashlib
import struct
import time
from enum import IntEnum
from typing import Any, Optional

import structlog
from pydantic import BaseModel, Field
from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
from solders.pubkey import Pubkey  # type: ignore[import-untyped]

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.solana_client import SolanaClient

log = structlog.get_logger(__name__)

SYSTEM_PROGRAM = Pubkey.from_string("11111111111111111111111111111111")


# ── Enums mirroring on-chain state ──────────────────────────────────────

class PositionStatus(IntEnum):
    Active = 0
    PartiallyRepaid = 1
    Repaid = 2
    Defaulted = 3
    WrittenOff = 4
    Reversed = 5


class RepaymentSource(IntEnum):
    Cash = 0
    Crypto = 1
    Card = 2
    AutoLiquidation = 3


# ── Pydantic models ─────────────────────────────────────────────────────

class CreditPositionData(BaseModel):
    """Deserialized on-chain CreditPosition account."""

    user: str
    position_id: int
    auth_id: int
    original_amount: int
    outstanding_amount: int
    collateral_value: int
    ltv_bps: int
    status: PositionStatus
    created_at: int
    due_at: int
    updated_at: int
    total_repayments: int
    bump: int

    @property
    def is_active(self) -> bool:
        return self.status in (PositionStatus.Active, PositionStatus.PartiallyRepaid)

    @property
    def is_past_due(self) -> bool:
        return time.time() > self.due_at and self.is_active


class RepaymentData(BaseModel):
    """Deserialized on-chain Repayment account."""

    position: str
    repayment_id: int
    amount: int
    source: RepaymentSource
    outstanding_before: int
    outstanding_after: int
    timestamp: int
    bump: int


class CreatePositionParams(BaseModel):
    """Parameters for creating a credit position."""

    user_pubkey: str
    position_id: int
    auth_id: int
    amount: int = Field(gt=0, description="Loan amount in micro-USD (6 decimals)")
    collateral_value: int = Field(ge=0, description="Collateral value in micro-USD")
    ltv_bps: int = Field(ge=0, le=10000, description="LTV in basis points")


class RepayParams(BaseModel):
    """Parameters for making a repayment."""

    user_pubkey: str
    position_id: int
    repayment_id: int
    amount: int = Field(gt=0, description="Repayment amount in micro-USD")
    source: RepaymentSource = RepaymentSource.Cash


# ── Anchor discriminators ───────────────────────────────────────────────

def _anchor_discriminator(name: str) -> bytes:
    """Compute the 8-byte Anchor instruction discriminator."""
    return hashlib.sha256(f"global:{name}".encode()).digest()[:8]


DISC_CREATE_POSITION = _anchor_discriminator("create_position")
DISC_REPAY = _anchor_discriminator("repay")
DISC_CLOSE_POSITION = _anchor_discriminator("close_position")
DISC_DEFAULT_POSITION = _anchor_discriminator("default_position")


# ── Bridge ───────────────────────────────────────────────────────────────

class LendingBridge:
    """
    Async bridge between the Python backend and the gethr_lending Anchor program.

    When USE_ONCHAIN_LENDING is True, instructions are submitted as Solana
    transactions.  When False, an in-memory store simulates the lending
    ledger for development and testing.
    """

    def __init__(self, solana: SolanaClient, config: BlockchainConfig) -> None:
        self._solana = solana
        self._config = config
        self._lending_program = Pubkey.from_string(config.LENDING_PROGRAM_ID)

        # Off-chain simulation store (used when USE_ONCHAIN_LENDING is False)
        self._positions: dict[str, dict[str, Any]] = {}

    # ── PDA derivation helpers ───────────────────────────────────────────

    def _config_pda(self) -> tuple[Pubkey, int]:
        """Derive the LendingConfig PDA."""
        return self._solana.derive_pda(
            [b"lending_config"],
            self._lending_program,
        )

    def _position_pda(self, user_pubkey: Pubkey, position_id: int) -> tuple[Pubkey, int]:
        """Derive a CreditPosition PDA."""
        return self._solana.derive_pda(
            [
                b"position",
                bytes(user_pubkey),
                position_id.to_bytes(8, "little"),
            ],
            self._lending_program,
        )

    def _repayment_pda(
        self, position_pubkey: Pubkey, repayment_id: int
    ) -> tuple[Pubkey, int]:
        """Derive a Repayment PDA."""
        return self._solana.derive_pda(
            [
                b"repayment",
                bytes(position_pubkey),
                repayment_id.to_bytes(8, "little"),
            ],
            self._lending_program,
        )

    # ── create_position ──────────────────────────────────────────────────

    async def create_position(self, params: CreatePositionParams) -> dict[str, Any]:
        """
        Create a new credit position on-chain (or in-memory if off-chain mode).

        Returns:
            dict with position_pda, tx_sig (if on-chain), and position details.
        """
        user_pk = Pubkey.from_string(params.user_pubkey)
        position_pda, _bump = self._position_pda(user_pk, params.position_id)
        config_pda, _config_bump = self._config_pda()

        log.info(
            "lending_create_position",
            user=params.user_pubkey,
            position_id=params.position_id,
            amount=params.amount,
            ltv_bps=params.ltv_bps,
        )

        if self._config.USE_ONCHAIN_LENDING:
            tx_sig = await self._send_create_position(
                user_pk=user_pk,
                config_pda=config_pda,
                position_pda=position_pda,
                position_id=params.position_id,
                auth_id=params.auth_id,
                amount=params.amount,
                collateral_value=params.collateral_value,
                ltv_bps=params.ltv_bps,
            )
        else:
            tx_sig = None
            now = int(time.time())
            self._positions[str(position_pda)] = {
                "user": params.user_pubkey,
                "position_id": params.position_id,
                "auth_id": params.auth_id,
                "original_amount": params.amount,
                "outstanding_amount": params.amount,
                "collateral_value": params.collateral_value,
                "ltv_bps": params.ltv_bps,
                "status": PositionStatus.Active,
                "created_at": now,
                "due_at": now + 30 * 86400,
                "updated_at": now,
                "total_repayments": 0,
            }

        return {
            "position_pda": str(position_pda),
            "user": params.user_pubkey,
            "position_id": params.position_id,
            "auth_id": params.auth_id,
            "amount": params.amount,
            "collateral_value": params.collateral_value,
            "ltv_bps": params.ltv_bps,
            "status": PositionStatus.Active.name,
            "tx_sig": tx_sig,
        }

    async def _send_create_position(
        self,
        user_pk: Pubkey,
        config_pda: Pubkey,
        position_pda: Pubkey,
        position_id: int,
        auth_id: int,
        amount: int,
        collateral_value: int,
        ltv_bps: int,
    ) -> str:
        """Build and submit the create_position transaction."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]

        ix_data = (
            DISC_CREATE_POSITION
            + struct.pack("<Q", position_id)
            + struct.pack("<Q", auth_id)
            + struct.pack("<Q", amount)
            + struct.pack("<Q", collateral_value)
            + struct.pack("<H", ltv_bps)
        )

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=True),  # user (payer)
            AccountMeta(config_pda, is_signer=False, is_writable=True),       # config
            AccountMeta(position_pda, is_signer=False, is_writable=True),     # position (init)
            AccountMeta(SYSTEM_PROGRAM, is_signer=False, is_writable=False),  # system_program
        ]

        ix = Instruction(self._lending_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        confirmed = await self._solana.confirm_transaction(sig)
        if not confirmed:
            raise RuntimeError(f"create_position tx failed to confirm: {sig}")

        log.info("lending_position_created_onchain", signature=sig)
        return sig

    # ── repay ────────────────────────────────────────────────────────────

    async def repay(self, params: RepayParams) -> dict[str, Any]:
        """
        Submit a repayment against an existing credit position.

        Returns:
            dict with repayment details, updated outstanding amount, and tx_sig.
        """
        user_pk = Pubkey.from_string(params.user_pubkey)
        position_pda, _bump = self._position_pda(user_pk, params.position_id)
        repayment_pda, _rep_bump = self._repayment_pda(position_pda, params.repayment_id)
        config_pda, _config_bump = self._config_pda()

        log.info(
            "lending_repay",
            user=params.user_pubkey,
            position_id=params.position_id,
            repayment_id=params.repayment_id,
            amount=params.amount,
            source=params.source.name,
        )

        if self._config.USE_ONCHAIN_LENDING:
            tx_sig = await self._send_repay(
                config_pda=config_pda,
                position_pda=position_pda,
                repayment_pda=repayment_pda,
                repayment_id=params.repayment_id,
                amount=params.amount,
                source=params.source,
            )
            # Read updated position from chain
            position = await self.get_position(params.user_pubkey, params.position_id)
            outstanding_after = position.outstanding_amount if position else 0
            new_status = position.status.name if position else "unknown"
        else:
            tx_sig = None
            pos = self._positions.get(str(position_pda))
            if pos is None:
                raise ValueError(f"Position {position_pda} not found")
            outstanding_before = pos["outstanding_amount"]
            if params.amount > outstanding_before:
                raise ValueError("Repayment exceeds outstanding balance")
            outstanding_after = outstanding_before - params.amount
            pos["outstanding_amount"] = outstanding_after
            pos["total_repayments"] += 1
            pos["updated_at"] = int(time.time())
            if outstanding_after == 0:
                pos["status"] = PositionStatus.Repaid
            else:
                pos["status"] = PositionStatus.PartiallyRepaid
            new_status = pos["status"].name

        return {
            "position_pda": str(position_pda),
            "repayment_pda": str(repayment_pda),
            "repayment_id": params.repayment_id,
            "amount": params.amount,
            "source": params.source.name,
            "outstanding_after": outstanding_after,
            "status": new_status,
            "tx_sig": tx_sig,
        }

    async def _send_repay(
        self,
        config_pda: Pubkey,
        position_pda: Pubkey,
        repayment_pda: Pubkey,
        repayment_id: int,
        amount: int,
        source: RepaymentSource,
    ) -> str:
        """Build and submit the repay transaction."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]

        # Anchor enum variant is serialized as a single byte index
        ix_data = (
            DISC_REPAY
            + struct.pack("<Q", repayment_id)
            + struct.pack("<Q", amount)
            + struct.pack("<B", int(source))
        )

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=True),  # payer
            AccountMeta(config_pda, is_signer=False, is_writable=False),       # config
            AccountMeta(position_pda, is_signer=False, is_writable=True),      # position
            AccountMeta(repayment_pda, is_signer=False, is_writable=True),     # repayment (init)
            AccountMeta(SYSTEM_PROGRAM, is_signer=False, is_writable=False),   # system_program
        ]

        ix = Instruction(self._lending_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        confirmed = await self._solana.confirm_transaction(sig)
        if not confirmed:
            raise RuntimeError(f"repay tx failed to confirm: {sig}")

        log.info("lending_repayment_onchain", signature=sig)
        return sig

    # ── close_position ───────────────────────────────────────────────────

    async def close_position(self, user_pubkey: str, position_id: int) -> dict[str, Any]:
        """
        Close a fully-repaid position. Only the program authority can call this.

        Returns:
            dict with position_pda, new status, and tx_sig.
        """
        user_pk = Pubkey.from_string(user_pubkey)
        position_pda, _bump = self._position_pda(user_pk, position_id)
        config_pda, _config_bump = self._config_pda()

        log.info(
            "lending_close_position",
            user=user_pubkey,
            position_id=position_id,
        )

        if self._config.USE_ONCHAIN_LENDING:
            tx_sig = await self._send_close_position(
                config_pda=config_pda,
                position_pda=position_pda,
            )
        else:
            tx_sig = None
            pos = self._positions.get(str(position_pda))
            if pos is None:
                raise ValueError(f"Position {position_pda} not found")
            if pos["status"] != PositionStatus.Repaid:
                raise ValueError("Position must be fully repaid before closing")
            if pos["outstanding_amount"] != 0:
                raise ValueError("Outstanding balance is not zero")
            pos["status"] = PositionStatus.Reversed
            pos["updated_at"] = int(time.time())

        return {
            "position_pda": str(position_pda),
            "status": PositionStatus.Reversed.name,
            "tx_sig": tx_sig,
        }

    async def _send_close_position(
        self,
        config_pda: Pubkey,
        position_pda: Pubkey,
    ) -> str:
        """Build and submit the close_position transaction."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]

        ix_data = DISC_CLOSE_POSITION

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=False),  # authority
            AccountMeta(config_pda, is_signer=False, is_writable=False),       # config
            AccountMeta(position_pda, is_signer=False, is_writable=True),      # position
        ]

        ix = Instruction(self._lending_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        confirmed = await self._solana.confirm_transaction(sig)
        if not confirmed:
            raise RuntimeError(f"close_position tx failed to confirm: {sig}")

        log.info("lending_position_closed_onchain", signature=sig)
        return sig

    # ── liquidate (default_position) ─────────────────────────────────────

    async def liquidate(self, user_pubkey: str, position_id: int) -> dict[str, Any]:
        """
        Mark a past-due position as defaulted. Only the program authority
        can call the on-chain default_position instruction.

        Returns:
            dict with position_pda, new status, and tx_sig.
        """
        user_pk = Pubkey.from_string(user_pubkey)
        position_pda, _bump = self._position_pda(user_pk, position_id)
        config_pda, _config_bump = self._config_pda()

        log.info(
            "lending_liquidate",
            user=user_pubkey,
            position_id=position_id,
        )

        if self._config.USE_ONCHAIN_LENDING:
            tx_sig = await self._send_default_position(
                config_pda=config_pda,
                position_pda=position_pda,
            )
        else:
            tx_sig = None
            pos = self._positions.get(str(position_pda))
            if pos is None:
                raise ValueError(f"Position {position_pda} not found")
            if pos["status"] not in (PositionStatus.Active, PositionStatus.PartiallyRepaid):
                raise ValueError("Position is not in an active state")
            now = int(time.time())
            if now <= pos["due_at"]:
                raise ValueError("Position is not past due")
            pos["status"] = PositionStatus.Defaulted
            pos["updated_at"] = now

        return {
            "position_pda": str(position_pda),
            "status": PositionStatus.Defaulted.name,
            "tx_sig": tx_sig,
        }

    async def _send_default_position(
        self,
        config_pda: Pubkey,
        position_pda: Pubkey,
    ) -> str:
        """Build and submit the default_position transaction."""
        from solders.transaction import Transaction  # type: ignore[import-untyped]

        ix_data = DISC_DEFAULT_POSITION

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=False),  # authority
            AccountMeta(config_pda, is_signer=False, is_writable=False),       # config
            AccountMeta(position_pda, is_signer=False, is_writable=True),      # position
        ]

        ix = Instruction(self._lending_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        confirmed = await self._solana.confirm_transaction(sig)
        if not confirmed:
            raise RuntimeError(f"default_position tx failed to confirm: {sig}")

        log.info("lending_position_defaulted_onchain", signature=sig)
        return sig

    # ── get_position ─────────────────────────────────────────────────────

    async def get_position(
        self, user_pubkey: str, position_id: int
    ) -> Optional[CreditPositionData]:
        """
        Read a CreditPosition from on-chain account data (or in-memory store).

        Returns:
            CreditPositionData if found, None otherwise.
        """
        user_pk = Pubkey.from_string(user_pubkey)
        position_pda, bump = self._position_pda(user_pk, position_id)

        if self._config.USE_ONCHAIN_LENDING:
            data = await self._solana.get_account_data(position_pda)
            if data is None:
                return None
            return self._deserialize_position(data, bump)
        else:
            pos = self._positions.get(str(position_pda))
            if pos is None:
                return None
            return CreditPositionData(
                user=pos["user"],
                position_id=pos["position_id"],
                auth_id=pos["auth_id"],
                original_amount=pos["original_amount"],
                outstanding_amount=pos["outstanding_amount"],
                collateral_value=pos["collateral_value"],
                ltv_bps=pos["ltv_bps"],
                status=pos["status"],
                created_at=pos["created_at"],
                due_at=pos["due_at"],
                updated_at=pos["updated_at"],
                total_repayments=pos["total_repayments"],
                bump=0,
            )

    @staticmethod
    def _deserialize_position(data: bytes, bump_hint: int) -> CreditPositionData:
        """
        Deserialize a CreditPosition account from raw bytes.

        Layout (after 8-byte Anchor discriminator):
            user:               Pubkey  (32 bytes)
            position_id:        u64     (8 bytes)
            auth_id:            u64     (8 bytes)
            original_amount:    u64     (8 bytes)
            outstanding_amount: u64     (8 bytes)
            collateral_value:   u64     (8 bytes)
            ltv_bps:            u16     (2 bytes)
            status:             u8      (1 byte)
            created_at:         i64     (8 bytes)
            due_at:             i64     (8 bytes)
            updated_at:         i64     (8 bytes)
            total_repayments:   u64     (8 bytes)
            bump:               u8      (1 byte)
        """
        offset = 8  # skip Anchor discriminator

        user_bytes = data[offset : offset + 32]
        user = str(Pubkey.from_bytes(user_bytes))
        offset += 32

        position_id = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        auth_id = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        original_amount = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        outstanding_amount = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        collateral_value = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        ltv_bps = struct.unpack_from("<H", data, offset)[0]
        offset += 2

        status_byte = data[offset]
        offset += 1

        created_at = struct.unpack_from("<q", data, offset)[0]
        offset += 8

        due_at = struct.unpack_from("<q", data, offset)[0]
        offset += 8

        updated_at = struct.unpack_from("<q", data, offset)[0]
        offset += 8

        total_repayments = struct.unpack_from("<Q", data, offset)[0]
        offset += 8

        bump = data[offset] if offset < len(data) else bump_hint

        return CreditPositionData(
            user=user,
            position_id=position_id,
            auth_id=auth_id,
            original_amount=original_amount,
            outstanding_amount=outstanding_amount,
            collateral_value=collateral_value,
            ltv_bps=ltv_bps,
            status=PositionStatus(status_byte),
            created_at=created_at,
            due_at=due_at,
            updated_at=updated_at,
            total_repayments=total_repayments,
            bump=bump,
        )
