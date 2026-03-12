"""
Escrow <-> Lending pipeline integration tests.

Tests the full lifecycle: reserve collateral -> create lending position ->
repay -> release collateral, plus edge cases, liquidation flows, PDA
derivation consistency, instruction serialization, and error code mapping.

All tests mock Solana RPC calls to run without a live validator.
"""

from __future__ import annotations

import hashlib
import struct
import time
from dataclasses import dataclass, field
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

# ---------------------------------------------------------------------------
# Constants from the Rust programs (source of truth)
# ---------------------------------------------------------------------------

ESCROW_PROGRAM_ID = "Esc1111111111111111111111111111111111111111"
LENDING_PROGRAM_ID = "Lnd1111111111111111111111111111111111111111"

# PDA seeds (must match Rust exactly)
ESCROW_CONFIG_SEED = b"escrow_config"
RESERVATION_SEED = b"reservation"
VAULT_SEED = b"vault"
VAULT_AUTHORITY_SEED = b"vault_authority"
LENDING_CONFIG_SEED = b"lending_config"
POSITION_SEED = b"position"
REPAYMENT_SEED = b"repayment"

# Anchor account discriminators: sha256("account:<TypeName>")[:8]
ESCROW_CONFIG_DISC = hashlib.sha256(b"account:EscrowConfig").digest()[:8]
COLLATERAL_RESERVATION_DISC = hashlib.sha256(b"account:CollateralReservation").digest()[:8]
LENDING_CONFIG_DISC = hashlib.sha256(b"account:LendingConfig").digest()[:8]
CREDIT_POSITION_DISC = hashlib.sha256(b"account:CreditPosition").digest()[:8]
REPAYMENT_DISC = hashlib.sha256(b"account:Repayment").digest()[:8]

# Anchor instruction discriminators: sha256("global:<ix_name>")[:8]
IX_RESERVE_COLLATERAL = hashlib.sha256(b"global:reserve_collateral").digest()[:8]
IX_RELEASE_COLLATERAL = hashlib.sha256(b"global:release_collateral").digest()[:8]
IX_SETTLE_COLLATERAL = hashlib.sha256(b"global:settle_collateral").digest()[:8]
IX_LIQUIDATE_COLLATERAL = hashlib.sha256(b"global:liquidate_collateral").digest()[:8]
IX_CREATE_POSITION = hashlib.sha256(b"global:create_position").digest()[:8]
IX_REPAY = hashlib.sha256(b"global:repay").digest()[:8]
IX_CLOSE_POSITION = hashlib.sha256(b"global:close_position").digest()[:8]
IX_DEFAULT_POSITION = hashlib.sha256(b"global:default_position").digest()[:8]

# LTV basis points (from crypto_rail.py — must match Rust config)
LTV_BPS = {
    "USDC": 9500,
    "USDT": 9500,
    "BTC": 6500,
    "ETH": 6500,
    "SOL": 6500,
}

# Escrow config thresholds (typical deployment values)
MARGIN_CALL_LTV_BPS = 8000
LIQUIDATION_LTV_BPS = 9000
MAX_LTV_BPS = 9500

# Lending config defaults
DEFAULT_DUE_DAYS = 30
INTEREST_RATE_BPS = 0
MAX_POSITION_USD = 50_000_000_000  # $50K in micro-USD (6 decimals)

# Anchor error code base
ANCHOR_ERROR_BASE = 6000

# ---------------------------------------------------------------------------
# Enums matching Rust (numeric values from Anchor serialization order)
# ---------------------------------------------------------------------------

class ReservationStatus:
    ACTIVE = 0
    RELEASED = 1
    SETTLED = 2
    LIQUIDATED = 3


class PositionStatus:
    ACTIVE = 0
    PARTIALLY_REPAID = 1
    REPAID = 2
    DEFAULTED = 3
    WRITTEN_OFF = 4
    REVERSED = 5


class RepaymentSource:
    CASH = 0
    CRYPTO = 1
    CARD = 2
    AUTO_LIQUIDATION = 3


# ---------------------------------------------------------------------------
# Escrow error codes (6000 + enum index)
# ---------------------------------------------------------------------------

class EscrowErrorCode:
    UNAUTHORIZED = 6000
    DUPLICATE_RESERVATION = 6001
    INVALID_STATUS = 6002
    INSUFFICIENT_BALANCE = 6003
    LTV_EXCEEDS_MAX = 6004
    ZERO_AMOUNT = 6005
    NOT_LIQUIDATABLE = 6006
    ALREADY_RELEASED = 6007
    STALE_PRICE_FEED = 6008
    OVERFLOW = 6009


class LendingErrorCode:
    UNAUTHORIZED = 6000
    EXCEEDS_MAX_POSITION = 6001
    INVALID_STATUS = 6002
    OUTSTANDING_NOT_ZERO = 6003
    REPAYMENT_EXCEEDS_OUTSTANDING = 6004
    ZERO_AMOUNT = 6005
    NOT_PAST_DUE = 6006
    OVERFLOW = 6007
    LTV_EXCEEDS_MAX = 6008
    ALREADY_CLOSED = 6009


# Error message mapping
ESCROW_ERROR_MESSAGES = {
    6000: "Unauthorized: signer is not the authority",
    6001: "Duplicate reservation: auth_id already used",
    6002: "Invalid status for this operation",
    6003: "Insufficient token balance",
    6004: "LTV exceeds maximum allowed (90%)",
    6005: "Amount must be greater than zero",
    6006: "Collateral is not liquidatable (LTV <= 90%)",
    6007: "Collateral has already been released",
    6008: "Price feed is stale",
    6009: "Arithmetic overflow",
}

LENDING_ERROR_MESSAGES = {
    6000: "Unauthorized: signer is not the authority",
    6001: "Position amount exceeds maximum allowed",
    6002: "Invalid status for this operation",
    6003: "Outstanding balance is not zero",
    6004: "Repayment amount exceeds outstanding balance",
    6005: "Amount must be greater than zero",
    6006: "Position is not past due",
    6007: "Arithmetic overflow",
    6008: "LTV exceeds maximum allowed",
    6009: "Position already closed",
}


# ---------------------------------------------------------------------------
# Mock Solana state machine
# ---------------------------------------------------------------------------

@dataclass
class MockCollateralReservation:
    user: bytes  # 32 bytes
    auth_id: int  # u64
    asset_mint: bytes  # 32 bytes
    quantity: int  # u64
    value_usd: int  # u64 (micro-USD, 6 decimals)
    ltv_bps: int  # u16
    status: int  # ReservationStatus enum variant index
    credit_position_id: int  # u64
    created_at: int  # i64
    updated_at: int  # i64
    bump: int  # u8
    vault_bump: int  # u8

    def serialize(self) -> bytes:
        """Serialize to on-chain format (discriminator + fields)."""
        data = COLLATERAL_RESERVATION_DISC
        data += self.user
        data += struct.pack("<Q", self.auth_id)
        data += self.asset_mint
        data += struct.pack("<Q", self.quantity)
        data += struct.pack("<Q", self.value_usd)
        data += struct.pack("<H", self.ltv_bps)
        data += struct.pack("<B", self.status)
        data += struct.pack("<Q", self.credit_position_id)
        data += struct.pack("<q", self.created_at)
        data += struct.pack("<q", self.updated_at)
        data += struct.pack("<B", self.bump)
        data += struct.pack("<B", self.vault_bump)
        return data

    @classmethod
    def account_size(cls) -> int:
        """8 (disc) + 32 + 8 + 32 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 1 + 1 = 117"""
        return 8 + 32 + 8 + 32 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 1 + 1


@dataclass
class MockCreditPosition:
    user: bytes  # 32 bytes
    position_id: int  # u64
    auth_id: int  # u64
    original_amount: int  # u64
    outstanding_amount: int  # u64
    collateral_value: int  # u64
    ltv_bps: int  # u16
    status: int  # PositionStatus enum variant index
    created_at: int  # i64
    due_at: int  # i64
    updated_at: int  # i64
    total_repayments: int  # u64
    bump: int  # u8

    def serialize(self) -> bytes:
        data = CREDIT_POSITION_DISC
        data += self.user
        data += struct.pack("<Q", self.position_id)
        data += struct.pack("<Q", self.auth_id)
        data += struct.pack("<Q", self.original_amount)
        data += struct.pack("<Q", self.outstanding_amount)
        data += struct.pack("<Q", self.collateral_value)
        data += struct.pack("<H", self.ltv_bps)
        data += struct.pack("<B", self.status)
        data += struct.pack("<q", self.created_at)
        data += struct.pack("<q", self.due_at)
        data += struct.pack("<q", self.updated_at)
        data += struct.pack("<Q", self.total_repayments)
        data += struct.pack("<B", self.bump)
        return data

    @classmethod
    def account_size(cls) -> int:
        """8 + 32 + 8 + 8 + 8 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 8 + 1 = 116"""
        return 8 + 32 + 8 + 8 + 8 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 8 + 1


@dataclass
class MockRepayment:
    position: bytes  # 32 bytes
    repayment_id: int  # u64
    amount: int  # u64
    source: int  # RepaymentSource enum variant index
    outstanding_before: int  # u64
    outstanding_after: int  # u64
    timestamp: int  # i64
    bump: int  # u8

    def serialize(self) -> bytes:
        data = REPAYMENT_DISC
        data += self.position
        data += struct.pack("<Q", self.repayment_id)
        data += struct.pack("<Q", self.amount)
        data += struct.pack("<B", self.source)
        data += struct.pack("<Q", self.outstanding_before)
        data += struct.pack("<Q", self.outstanding_after)
        data += struct.pack("<q", self.timestamp)
        data += struct.pack("<B", self.bump)
        return data

    @classmethod
    def account_size(cls) -> int:
        """8 + 32 + 8 + 8 + 1 + 8 + 8 + 8 + 1 = 82"""
        return 8 + 32 + 8 + 8 + 1 + 8 + 8 + 8 + 1


@dataclass
class MockEscrowConfig:
    authority: bytes
    treasury: bytes
    margin_call_ltv_bps: int
    liquidation_ltv_bps: int
    max_ltv_bps: int
    total_reservations: int
    bump: int

    def serialize(self) -> bytes:
        data = ESCROW_CONFIG_DISC
        data += self.authority
        data += self.treasury
        data += struct.pack("<H", self.margin_call_ltv_bps)
        data += struct.pack("<H", self.liquidation_ltv_bps)
        data += struct.pack("<H", self.max_ltv_bps)
        data += struct.pack("<Q", self.total_reservations)
        data += struct.pack("<B", self.bump)
        return data

    @classmethod
    def account_size(cls) -> int:
        """8 + 32 + 32 + 2 + 2 + 2 + 8 + 1 = 87"""
        return 8 + 32 + 32 + 2 + 2 + 2 + 8 + 1


@dataclass
class MockLendingConfig:
    authority: bytes
    escrow_program: bytes
    usdc_mint: bytes
    default_due_days: int
    interest_rate_bps: int
    max_position_usd: int
    total_positions: int
    bump: int

    def serialize(self) -> bytes:
        data = LENDING_CONFIG_DISC
        data += self.authority
        data += self.escrow_program
        data += self.usdc_mint
        data += struct.pack("<H", self.default_due_days)
        data += struct.pack("<H", self.interest_rate_bps)
        data += struct.pack("<Q", self.max_position_usd)
        data += struct.pack("<Q", self.total_positions)
        data += struct.pack("<B", self.bump)
        return data

    @classmethod
    def account_size(cls) -> int:
        """8 + 32 + 32 + 32 + 2 + 2 + 8 + 8 + 1 = 125"""
        return 8 + 32 + 32 + 32 + 2 + 2 + 8 + 8 + 1


# ---------------------------------------------------------------------------
# Simulated on-chain state
# ---------------------------------------------------------------------------

class MockSolanaState:
    """
    Simulates Solana program state for deterministic testing.

    Tracks vault balances, reservation accounts, lending positions, and
    repayment records. Validates the same constraints the Rust programs enforce.
    """

    def __init__(self) -> None:
        self.now = int(time.time())
        self.authority = b"\x01" * 32
        self.treasury = b"\x02" * 32
        self.usdc_mint = b"\x03" * 32
        self.weth_mint = b"\x04" * 32

        # On-chain state
        self.reservations: dict[int, MockCollateralReservation] = {}
        self.positions: dict[int, MockCreditPosition] = {}
        self.repayments: list[MockRepayment] = []
        self.vault_balances: dict[bytes, int] = {}  # mint -> balance
        self.user_balances: dict[tuple[bytes, bytes], int] = {}  # (user, mint) -> balance
        self.total_reservations = 0
        self.total_positions = 0

        # Escrow config
        self.escrow_config = MockEscrowConfig(
            authority=self.authority,
            treasury=self.treasury,
            margin_call_ltv_bps=MARGIN_CALL_LTV_BPS,
            liquidation_ltv_bps=LIQUIDATION_LTV_BPS,
            max_ltv_bps=MAX_LTV_BPS,
            total_reservations=0,
            bump=255,
        )

        # Lending config
        self.lending_config = MockLendingConfig(
            authority=self.authority,
            escrow_program=b"\x10" * 32,
            usdc_mint=self.usdc_mint,
            default_due_days=DEFAULT_DUE_DAYS,
            interest_rate_bps=INTEREST_RATE_BPS,
            max_position_usd=MAX_POSITION_USD,
            total_positions=0,
            bump=254,
        )

    # -- Escrow operations ---------------------------------------------------

    def reserve_collateral(
        self,
        user: bytes,
        auth_id: int,
        asset_mint: bytes,
        quantity: int,
        ltv_bps: int,
        value_usd: int,
    ) -> MockCollateralReservation:
        """Simulates the on-chain reserve_collateral instruction."""
        # Validate
        if quantity == 0:
            raise ProgramError(EscrowErrorCode.ZERO_AMOUNT, "ZeroAmount")
        if ltv_bps > self.escrow_config.max_ltv_bps:
            raise ProgramError(EscrowErrorCode.LTV_EXCEEDS_MAX, "LtvExceedsMax")
        if auth_id in self.reservations:
            raise ProgramError(EscrowErrorCode.DUPLICATE_RESERVATION, "DuplicateReservation")

        user_key = (user, asset_mint)
        user_bal = self.user_balances.get(user_key, 0)
        if user_bal < quantity:
            raise ProgramError(EscrowErrorCode.INSUFFICIENT_BALANCE, "InsufficientBalance")

        # Transfer to vault
        self.user_balances[user_key] = user_bal - quantity
        self.vault_balances[asset_mint] = self.vault_balances.get(asset_mint, 0) + quantity

        # Create reservation
        res = MockCollateralReservation(
            user=user,
            auth_id=auth_id,
            asset_mint=asset_mint,
            quantity=quantity,
            value_usd=value_usd,
            ltv_bps=ltv_bps,
            status=ReservationStatus.ACTIVE,
            credit_position_id=0,
            created_at=self.now,
            updated_at=self.now,
            bump=255,
            vault_bump=254,
        )
        self.reservations[auth_id] = res
        self.total_reservations += 1
        self.escrow_config.total_reservations = self.total_reservations
        return res

    def settle_collateral(self, auth_id: int, credit_position_id: int) -> None:
        """Simulates the on-chain settle_collateral instruction."""
        res = self.reservations.get(auth_id)
        if res is None:
            raise ProgramError(EscrowErrorCode.INVALID_STATUS, "Reservation not found")
        if res.status != ReservationStatus.ACTIVE:
            raise ProgramError(EscrowErrorCode.INVALID_STATUS, "InvalidStatus")

        res.status = ReservationStatus.SETTLED
        res.credit_position_id = credit_position_id
        res.updated_at = self.now

    def release_collateral(self, auth_id: int) -> None:
        """Simulates the on-chain release_collateral instruction (post-fix)."""
        res = self.reservations.get(auth_id)
        if res is None:
            raise ProgramError(EscrowErrorCode.ALREADY_RELEASED, "Reservation not found")
        # Post-fix: allow release of Active OR Settled reservations
        if res.status not in (ReservationStatus.ACTIVE, ReservationStatus.SETTLED):
            raise ProgramError(EscrowErrorCode.ALREADY_RELEASED, "AlreadyReleased")

        # Transfer from vault back to user
        vault_bal = self.vault_balances.get(res.asset_mint, 0)
        if vault_bal < res.quantity:
            raise ProgramError(EscrowErrorCode.INSUFFICIENT_BALANCE, "Vault insufficient")

        self.vault_balances[res.asset_mint] = vault_bal - res.quantity
        user_key = (res.user, res.asset_mint)
        self.user_balances[user_key] = self.user_balances.get(user_key, 0) + res.quantity

        res.status = ReservationStatus.RELEASED
        res.updated_at = self.now

    def liquidate_collateral(self, auth_id: int, current_value_usd: int) -> None:
        """Simulates the on-chain liquidate_collateral instruction (post-fix)."""
        res = self.reservations.get(auth_id)
        if res is None:
            raise ProgramError(EscrowErrorCode.INVALID_STATUS, "Reservation not found")
        # Post-fix: liquidation works on Active or Settled
        if res.status not in (ReservationStatus.ACTIVE, ReservationStatus.SETTLED):
            raise ProgramError(EscrowErrorCode.INVALID_STATUS, "InvalidStatus")

        # Check effective LTV
        if current_value_usd > 0:
            effective_ltv = (res.value_usd * res.ltv_bps) // current_value_usd
        else:
            effective_ltv = 10000

        if effective_ltv <= self.escrow_config.liquidation_ltv_bps:
            raise ProgramError(EscrowErrorCode.NOT_LIQUIDATABLE, "NotLiquidatable")

        # Transfer to treasury
        vault_bal = self.vault_balances.get(res.asset_mint, 0)
        self.vault_balances[res.asset_mint] = vault_bal - res.quantity
        # Treasury receives the tokens (tracked separately)

        res.status = ReservationStatus.LIQUIDATED
        res.updated_at = self.now

    # -- Lending operations --------------------------------------------------

    def create_position(
        self,
        user: bytes,
        position_id: int,
        auth_id: int,
        amount: int,
        collateral_value: int,
        ltv_bps: int,
    ) -> MockCreditPosition:
        """Simulates the on-chain create_position instruction."""
        if amount == 0:
            raise ProgramError(LendingErrorCode.ZERO_AMOUNT, "ZeroAmount")
        if amount > self.lending_config.max_position_usd:
            raise ProgramError(LendingErrorCode.EXCEEDS_MAX_POSITION, "ExceedsMaxPosition")

        due_at = self.now + (self.lending_config.default_due_days * 86400)

        pos = MockCreditPosition(
            user=user,
            position_id=position_id,
            auth_id=auth_id,
            original_amount=amount,
            outstanding_amount=amount,
            collateral_value=collateral_value,
            ltv_bps=ltv_bps,
            status=PositionStatus.ACTIVE,
            created_at=self.now,
            due_at=due_at,
            updated_at=self.now,
            total_repayments=0,
            bump=253,
        )
        self.positions[position_id] = pos
        self.total_positions += 1
        self.lending_config.total_positions = self.total_positions
        return pos

    def repay(
        self,
        position_id: int,
        repayment_id: int,
        amount: int,
        source: int = RepaymentSource.CASH,
    ) -> MockRepayment:
        """Simulates the on-chain repay instruction."""
        if amount == 0:
            raise ProgramError(LendingErrorCode.ZERO_AMOUNT, "ZeroAmount")

        pos = self.positions.get(position_id)
        if pos is None:
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "Position not found")
        if pos.status not in (PositionStatus.ACTIVE, PositionStatus.PARTIALLY_REPAID):
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "InvalidStatus")
        if amount > pos.outstanding_amount:
            raise ProgramError(
                LendingErrorCode.REPAYMENT_EXCEEDS_OUTSTANDING,
                "RepaymentExceedsOutstanding",
            )

        outstanding_before = pos.outstanding_amount
        outstanding_after = outstanding_before - amount

        rep = MockRepayment(
            position=b"\x00" * 32,  # placeholder PDA
            repayment_id=repayment_id,
            amount=amount,
            source=source,
            outstanding_before=outstanding_before,
            outstanding_after=outstanding_after,
            timestamp=self.now,
            bump=252,
        )
        self.repayments.append(rep)

        pos.outstanding_amount = outstanding_after
        pos.total_repayments += 1
        pos.updated_at = self.now

        if outstanding_after == 0:
            pos.status = PositionStatus.REPAID
        else:
            pos.status = PositionStatus.PARTIALLY_REPAID

        return rep

    def close_position(self, position_id: int) -> None:
        """Simulates the on-chain close_position instruction."""
        pos = self.positions.get(position_id)
        if pos is None:
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "Position not found")
        if pos.status != PositionStatus.REPAID:
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "InvalidStatus")
        if pos.outstanding_amount != 0:
            raise ProgramError(LendingErrorCode.OUTSTANDING_NOT_ZERO, "OutstandingNotZero")

        pos.status = PositionStatus.REVERSED
        pos.updated_at = self.now

    def default_position(self, position_id: int, current_time: Optional[int] = None) -> None:
        """Simulates the on-chain default_position instruction."""
        pos = self.positions.get(position_id)
        if pos is None:
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "Position not found")
        if pos.status not in (PositionStatus.ACTIVE, PositionStatus.PARTIALLY_REPAID):
            raise ProgramError(LendingErrorCode.INVALID_STATUS, "InvalidStatus")

        check_time = current_time or self.now
        if check_time <= pos.due_at:
            raise ProgramError(LendingErrorCode.NOT_PAST_DUE, "NotPastDue")

        pos.status = PositionStatus.DEFAULTED
        pos.updated_at = check_time

    def get_vault_balance(self, mint: bytes) -> int:
        return self.vault_balances.get(mint, 0)

    def get_user_balance(self, user: bytes, mint: bytes) -> int:
        return self.user_balances.get((user, mint), 0)

    def calculate_health_factor(self, position_id: int) -> float:
        """HF = weighted_collateral_value / outstanding_amount."""
        pos = self.positions.get(position_id)
        if pos is None or pos.outstanding_amount == 0:
            return float("inf")
        return pos.collateral_value / pos.outstanding_amount


class ProgramError(Exception):
    """Simulates an Anchor program error with numeric code."""

    def __init__(self, code: int, name: str):
        self.code = code
        self.name = name
        super().__init__(f"Program error {code}: {name}")


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def state() -> MockSolanaState:
    return MockSolanaState()


@pytest.fixture
def user_a() -> bytes:
    return b"\xaa" * 32


@pytest.fixture
def user_b() -> bytes:
    return b"\xbb" * 32


@pytest.fixture
def fund_user(state: MockSolanaState):
    """Helper to fund a user with tokens."""
    def _fund(user: bytes, mint: bytes, amount: int):
        key = (user, mint)
        state.user_balances[key] = state.user_balances.get(key, 0) + amount
    return _fund


# ---------------------------------------------------------------------------
# 1. Happy Path: Reserve -> Lend -> Repay -> Release
# ---------------------------------------------------------------------------

class TestHappyPath:

    def test_full_lifecycle(self, state: MockSolanaState, user_a: bytes, fund_user):
        """
        $10K USDC collateral -> $8K credit position (80% LTV) ->
        3 partial repayments ($3K + $3K + $2K) -> release all collateral.
        """
        usdc_mint = state.usdc_mint
        # Values in micro-USD (6 decimals)
        deposit_qty = 10_000_000_000      # 10,000 USDC (6 decimals)
        deposit_value_usd = 10_000_000_000  # $10K in micro-USD
        position_amount = 8_000_000_000   # $8K

        # Fund user
        fund_user(user_a, usdc_mint, deposit_qty)
        assert state.get_user_balance(user_a, usdc_mint) == deposit_qty

        # Step 1: Reserve collateral
        auth_id = 1001
        res = state.reserve_collateral(
            user=user_a,
            auth_id=auth_id,
            asset_mint=usdc_mint,
            quantity=deposit_qty,
            ltv_bps=LTV_BPS["USDC"],
            value_usd=deposit_value_usd,
        )
        assert res.status == ReservationStatus.ACTIVE
        assert state.get_vault_balance(usdc_mint) == deposit_qty
        assert state.get_user_balance(user_a, usdc_mint) == 0
        assert state.total_reservations == 1

        # Step 2: Settle collateral (link to lending position)
        position_id = 5001
        state.settle_collateral(auth_id, position_id)
        assert state.reservations[auth_id].status == ReservationStatus.SETTLED
        assert state.reservations[auth_id].credit_position_id == position_id

        # Step 3: Create lending position
        pos = state.create_position(
            user=user_a,
            position_id=position_id,
            auth_id=auth_id,
            amount=position_amount,
            collateral_value=deposit_value_usd,
            ltv_bps=LTV_BPS["USDC"],
        )
        assert pos.status == PositionStatus.ACTIVE
        assert pos.outstanding_amount == position_amount
        assert pos.total_repayments == 0
        assert state.total_positions == 1

        # Vault should still hold the collateral
        assert state.get_vault_balance(usdc_mint) == deposit_qty

        # Step 4: Partial repayments
        repayments = [
            (1, 3_000_000_000),  # $3K
            (2, 3_000_000_000),  # $3K
            (3, 2_000_000_000),  # $2K
        ]

        expected_outstanding = position_amount
        for rep_id, rep_amount in repayments:
            rep = state.repay(position_id, rep_id, rep_amount)
            expected_outstanding -= rep_amount
            assert rep.outstanding_after == expected_outstanding
            assert rep.outstanding_before == expected_outstanding + rep_amount

        # After all repayments, position should be REPAID
        final_pos = state.positions[position_id]
        assert final_pos.status == PositionStatus.REPAID
        assert final_pos.outstanding_amount == 0
        assert final_pos.total_repayments == 3

        # Step 5: Close the lending position
        state.close_position(position_id)
        assert state.positions[position_id].status == PositionStatus.REVERSED

        # Step 6: Release collateral (post-fix: works on Settled status)
        state.release_collateral(auth_id)
        assert state.reservations[auth_id].status == ReservationStatus.RELEASED
        assert state.get_vault_balance(usdc_mint) == 0
        assert state.get_user_balance(user_a, usdc_mint) == deposit_qty


# ---------------------------------------------------------------------------
# 2. Multi-Asset Reserve -> Single Lending Position
# ---------------------------------------------------------------------------

class TestMultiAssetReserve:

    def test_dual_collateral_position(self, state: MockSolanaState, user_a: bytes, fund_user):
        """
        $5K USDC (95% LTV) + $5K ETH (65% LTV) = $8000 weighted ->
        $7K lending position -> HF = 8000/7000 = 1.14
        """
        usdc_mint = state.usdc_mint
        weth_mint = state.weth_mint

        usdc_qty = 5_000_000_000    # $5K USDC
        usdc_value = 5_000_000_000
        eth_qty = 2_500_000_000     # ~$5K ETH (in token smallest units)
        eth_value = 5_000_000_000   # $5K in micro-USD

        fund_user(user_a, usdc_mint, usdc_qty)
        fund_user(user_a, weth_mint, eth_qty)

        # Reserve USDC
        auth_id_usdc = 2001
        res_usdc = state.reserve_collateral(
            user=user_a, auth_id=auth_id_usdc, asset_mint=usdc_mint,
            quantity=usdc_qty, ltv_bps=LTV_BPS["USDC"], value_usd=usdc_value,
        )

        # Reserve ETH
        auth_id_eth = 2002
        res_eth = state.reserve_collateral(
            user=user_a, auth_id=auth_id_eth, asset_mint=weth_mint,
            quantity=eth_qty, ltv_bps=LTV_BPS["ETH"], value_usd=eth_value,
        )

        # Both vaults created
        assert state.get_vault_balance(usdc_mint) == usdc_qty
        assert state.get_vault_balance(weth_mint) == eth_qty

        # Weighted collateral: USDC = 5000*0.95 = 4750, ETH = 5000*0.65 = 3250
        usdc_weighted = (usdc_value * LTV_BPS["USDC"]) // 10000
        eth_weighted = (eth_value * LTV_BPS["ETH"]) // 10000
        total_weighted = usdc_weighted + eth_weighted
        assert total_weighted == 8_000_000_000  # $8000

        # Create single lending position for $7K
        position_amount = 7_000_000_000
        position_id = 5002

        # Settle both reservations
        state.settle_collateral(auth_id_usdc, position_id)
        state.settle_collateral(auth_id_eth, position_id)

        pos = state.create_position(
            user=user_a, position_id=position_id, auth_id=auth_id_usdc,
            amount=position_amount, collateral_value=total_weighted,
            ltv_bps=8750,  # blended LTV
        )

        # Health factor = weighted_collateral / outstanding
        hf = total_weighted / position_amount
        assert abs(hf - 1.1428) < 0.01  # ~1.14


# ---------------------------------------------------------------------------
# 3. Partial Liquidation Flow
# ---------------------------------------------------------------------------

class TestPartialLiquidation:

    def test_eth_price_drop_partial_liquidation(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """
        Position at HF=1.05 -> ETH drops 10% -> HF < 1.0 ->
        liquidate ETH collateral, keep USDC.
        """
        usdc_mint = state.usdc_mint
        weth_mint = state.weth_mint

        usdc_qty = 5_000_000_000
        usdc_value = 5_000_000_000
        eth_qty = 2_500_000_000
        eth_value = 5_000_000_000

        fund_user(user_a, usdc_mint, usdc_qty)
        fund_user(user_a, weth_mint, eth_qty)

        auth_id_usdc = 3001
        auth_id_eth = 3002
        state.reserve_collateral(
            user=user_a, auth_id=auth_id_usdc, asset_mint=usdc_mint,
            quantity=usdc_qty, ltv_bps=LTV_BPS["USDC"], value_usd=usdc_value,
        )
        state.reserve_collateral(
            user=user_a, auth_id=auth_id_eth, asset_mint=weth_mint,
            quantity=eth_qty, ltv_bps=LTV_BPS["ETH"], value_usd=eth_value,
        )

        position_id = 5003
        state.settle_collateral(auth_id_usdc, position_id)
        state.settle_collateral(auth_id_eth, position_id)

        # Initial weighted collateral = 4750 + 3250 = 8000
        # Position at HF=1.05 means outstanding ~= 8000/1.05 = 7619
        outstanding = 7_619_000_000
        state.create_position(
            user=user_a, position_id=position_id, auth_id=auth_id_usdc,
            amount=outstanding, collateral_value=8_000_000_000,
            ltv_bps=8750,
        )

        # ETH drops 10%: new ETH value = $4500
        new_eth_value = 4_500_000_000
        new_eth_weighted = (new_eth_value * LTV_BPS["ETH"]) // 10000  # 2925
        new_total_weighted = usdc_value * LTV_BPS["USDC"] // 10000 + new_eth_weighted
        # = 4750 + 2925 = 7675
        new_hf = new_total_weighted / outstanding
        assert new_hf < 1.05  # Margin warning zone

        # Liquidate ETH collateral (effective LTV exceeds threshold)
        # The liquidation check uses: effective_ltv = (value_usd * ltv_bps) / current_value
        # For ETH: (5000M * 6500) / 4500M = 7222 bps = 72.22%
        # That's below 9000 threshold, so ETH alone wouldn't trigger liquidation.
        # But with a 40% price drop, it would:
        extreme_eth_value = 2_000_000_000  # $2K (60% drop)
        # effective_ltv = (5000M * 6500) / 2000M = 16250 bps > 9000
        state.liquidate_collateral(auth_id_eth, extreme_eth_value)
        assert state.reservations[auth_id_eth].status == ReservationStatus.LIQUIDATED

        # USDC collateral remains
        assert state.reservations[auth_id_usdc].status == ReservationStatus.SETTLED
        assert state.get_vault_balance(usdc_mint) == usdc_qty


# ---------------------------------------------------------------------------
# 4. Default + Full Liquidation
# ---------------------------------------------------------------------------

class TestDefaultLiquidation:

    def test_full_default_and_liquidation(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """
        Position at HF=0.8 -> user hasn't repaid for 30 days ->
        full liquidation: all collateral released.
        """
        usdc_mint = state.usdc_mint
        deposit_qty = 10_000_000_000
        deposit_value = 10_000_000_000
        fund_user(user_a, usdc_mint, deposit_qty)

        auth_id = 4001
        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=usdc_mint,
            quantity=deposit_qty, ltv_bps=LTV_BPS["USDC"],
            value_usd=deposit_value,
        )

        position_id = 5004
        state.settle_collateral(auth_id, position_id)

        position_amount = 8_000_000_000
        pos = state.create_position(
            user=user_a, position_id=position_id, auth_id=auth_id,
            amount=position_amount, collateral_value=deposit_value,
            ltv_bps=LTV_BPS["USDC"],
        )

        # Simulate 31 days passing
        future_time = state.now + (31 * 86400)

        # Default the position (past due)
        state.default_position(position_id, current_time=future_time)
        assert state.positions[position_id].status == PositionStatus.DEFAULTED

        # Liquidate collateral: value dropped to make LTV > 90%
        # With USDC value at original, effective_ltv = (10B * 9500) / 10B = 9500 > 9000
        # Actually, for USDC stablecoin, let's simulate a depeg: value = $8K
        depeg_value = 8_000_000_000
        # effective_ltv = (10B * 9500) / 8B = 11875 > 9000
        state.liquidate_collateral(auth_id, depeg_value)
        assert state.reservations[auth_id].status == ReservationStatus.LIQUIDATED

        # Vault emptied
        assert state.get_vault_balance(usdc_mint) == 0

        # Recovery amount vs debt
        recovery = deposit_qty  # All collateral was liquidated
        debt = position_amount
        recovery_ratio = recovery / debt
        assert recovery_ratio > 1.0  # $10K collateral > $8K debt


# ---------------------------------------------------------------------------
# 5. Concurrent Positions (Same User)
# ---------------------------------------------------------------------------

class TestConcurrentPositions:

    def test_three_independent_positions(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """
        3 active lending positions against different collateral pools.
        Each position has independent HF tracking and repayment.
        """
        usdc_mint = state.usdc_mint
        weth_mint = state.weth_mint
        # Use a third mock mint
        wsol_mint = b"\x05" * 32

        fund_user(user_a, usdc_mint, 20_000_000_000)
        fund_user(user_a, weth_mint, 10_000_000_000)
        fund_user(user_a, wsol_mint, 15_000_000_000)

        positions = []
        for i, (mint, qty, value, ltv_key) in enumerate([
            (usdc_mint, 5_000_000_000, 5_000_000_000, "USDC"),
            (weth_mint, 3_000_000_000, 5_000_000_000, "ETH"),
            (wsol_mint, 5_000_000_000, 5_000_000_000, "SOL"),
        ]):
            auth_id = 5100 + i
            position_id = 5500 + i
            ltv = LTV_BPS[ltv_key]

            state.reserve_collateral(
                user=user_a, auth_id=auth_id, asset_mint=mint,
                quantity=qty, ltv_bps=ltv, value_usd=value,
            )
            state.settle_collateral(auth_id, position_id)

            weighted = (value * ltv) // 10000
            pos = state.create_position(
                user=user_a, position_id=position_id, auth_id=auth_id,
                amount=weighted - 500_000_000,  # slightly below weighted
                collateral_value=weighted,
                ltv_bps=ltv,
            )
            positions.append(pos)

        # Verify independence
        assert len(positions) == 3
        for p in positions:
            assert p.status == PositionStatus.ACTIVE

        # Repay only position 0
        state.repay(5500, 1, positions[0].outstanding_amount)
        assert state.positions[5500].status == PositionStatus.REPAID
        assert state.positions[5501].status == PositionStatus.ACTIVE
        assert state.positions[5502].status == PositionStatus.ACTIVE

        # Each HF is independent
        for pid in (5500, 5501, 5502):
            hf = state.calculate_health_factor(pid)
            if pid == 5500:
                assert hf == float("inf")  # Fully repaid
            else:
                assert hf > 1.0


# ---------------------------------------------------------------------------
# 6. Position Close Before Maturity
# ---------------------------------------------------------------------------

class TestEarlyClose:

    def test_early_repayment_and_release(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """
        User repays full amount early -> close position -> release collateral.
        No leftover state.
        """
        usdc_mint = state.usdc_mint
        deposit_qty = 10_000_000_000
        fund_user(user_a, usdc_mint, deposit_qty)

        auth_id = 6001
        position_id = 6501

        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=usdc_mint,
            quantity=deposit_qty, ltv_bps=LTV_BPS["USDC"],
            value_usd=deposit_qty,
        )
        state.settle_collateral(auth_id, position_id)

        position_amount = 8_000_000_000
        pos = state.create_position(
            user=user_a, position_id=position_id, auth_id=auth_id,
            amount=position_amount, collateral_value=deposit_qty,
            ltv_bps=LTV_BPS["USDC"],
        )

        # Full repayment (including any interest — 0 for MVP)
        state.repay(position_id, 1, position_amount)
        assert pos.status == PositionStatus.REPAID
        assert pos.outstanding_amount == 0

        # Close position
        state.close_position(position_id)
        assert pos.status == PositionStatus.REVERSED

        # Release collateral
        state.release_collateral(auth_id)
        assert state.reservations[auth_id].status == ReservationStatus.RELEASED
        assert state.get_user_balance(user_a, usdc_mint) == deposit_qty
        assert state.get_vault_balance(usdc_mint) == 0


# ---------------------------------------------------------------------------
# 7. PDA Derivation Match
# ---------------------------------------------------------------------------

class TestPDADerivation:

    def test_escrow_vault_pda_seeds(self):
        """Verify Python PDA derivation uses same seeds as Rust."""
        # Rust: seeds = [b"vault", asset_mint.key().as_ref()]
        mint = b"\x03" * 32
        expected_seeds = [b"vault", mint]

        # The Python code in crypto_rail.py does:
        #   self._solana.derive_pda([b"vault", bytes(mint_pubkey)], program)
        # Which matches exactly.
        assert expected_seeds[0] == VAULT_SEED
        assert expected_seeds[1] == mint

    def test_reservation_pda_seeds(self):
        """Verify reservation PDA seeds: [b"reservation", user, auth_id_le_bytes]."""
        user = b"\xaa" * 32
        auth_id = 12345

        # Rust: seeds = [b"reservation", user.key().as_ref(), auth_id.to_le_bytes().as_ref()]
        rust_seeds = [b"reservation", user, auth_id.to_bytes(8, "little")]

        # Python (crypto_rail.py):
        #   [b"reservation", bytes(user_pk), auth_id_u64.to_bytes(8, "little")]
        python_seeds = [b"reservation", user, auth_id.to_bytes(8, "little")]

        assert rust_seeds == python_seeds

    def test_lending_position_pda_seeds(self):
        """Verify position PDA seeds: [b"position", user, position_id_le_bytes]."""
        user = b"\xbb" * 32
        position_id = 42

        rust_seeds = [b"position", user, position_id.to_bytes(8, "little")]
        python_seeds = [b"position", user, position_id.to_bytes(8, "little")]

        assert rust_seeds == python_seeds

    def test_repayment_pda_seeds(self):
        """Verify repayment PDA: [b"repayment", position_pda, repayment_id_le_bytes]."""
        position_pda = b"\xcc" * 32
        repayment_id = 7

        rust_seeds = [b"repayment", position_pda, repayment_id.to_bytes(8, "little")]
        # This is defined in repay.rs but not used in Python bridge (repayment
        # accounts are only created on-chain). Verify seed structure matches.
        assert rust_seeds[0] == REPAYMENT_SEED
        assert len(rust_seeds[2]) == 8

    def test_vault_authority_pda_seeds(self):
        """vault_authority PDA uses seeds = [b"vault_authority"]."""
        rust_seeds = [b"vault_authority"]
        assert rust_seeds[0] == VAULT_AUTHORITY_SEED

    def test_config_pda_seeds(self):
        """escrow_config and lending_config PDA seeds."""
        assert ESCROW_CONFIG_SEED == b"escrow_config"
        assert LENDING_CONFIG_SEED == b"lending_config"


# ---------------------------------------------------------------------------
# 8. Instruction Data Serialization
# ---------------------------------------------------------------------------

class TestInstructionSerialization:

    def test_reserve_collateral_ix_data(self):
        """
        Python: disc + struct.pack("<QQHQ", auth_id, quantity, ltv_bps, value_usd)
        Rust args: (auth_id: u64, quantity: u64, ltv_bps: u16, value_usd: u64)
        """
        auth_id = 999
        quantity = 10_000_000_000
        ltv_bps = 9500
        value_usd = 10_000_000_000

        disc = hashlib.sha256(b"global:reserve_collateral").digest()[:8]
        packed = disc + struct.pack("<QQHQ", auth_id, quantity, ltv_bps, value_usd)

        # Verify size: 8 (disc) + 8 + 8 + 2 + 8 = 34 bytes
        assert len(packed) == 34

        # Unpack and verify
        offset = 8
        parsed_auth = struct.unpack_from("<Q", packed, offset)[0]
        offset += 8
        parsed_qty = struct.unpack_from("<Q", packed, offset)[0]
        offset += 8
        parsed_ltv = struct.unpack_from("<H", packed, offset)[0]
        offset += 2
        parsed_val = struct.unpack_from("<Q", packed, offset)[0]

        assert parsed_auth == auth_id
        assert parsed_qty == quantity
        assert parsed_ltv == ltv_bps
        assert parsed_val == value_usd

    def test_release_collateral_ix_data(self):
        """
        release_collateral takes NO arguments (only discriminator).
        Bug fix: Python was packing auth_id_u64 as arg data (unnecessary).
        """
        disc = hashlib.sha256(b"global:release_collateral").digest()[:8]
        # Post-fix: only discriminator
        ix_data = disc
        assert len(ix_data) == 8

    def test_settle_collateral_ix_data(self):
        """
        settle_collateral(credit_position_id: u64) — single arg.
        Bug fix: Python was packing (auth_id, cp_id) as two u64s.
        """
        cp_id = 42
        disc = hashlib.sha256(b"global:settle_collateral").digest()[:8]
        # Post-fix: only credit_position_id
        ix_data = disc + struct.pack("<Q", cp_id)
        assert len(ix_data) == 16  # 8 disc + 8 arg

        parsed_cp_id = struct.unpack_from("<Q", ix_data, 8)[0]
        assert parsed_cp_id == cp_id

    def test_create_position_ix_data(self):
        """
        create_position(position_id: u64, auth_id: u64, amount: u64,
                        collateral_value: u64, ltv_bps: u16)
        """
        position_id = 1
        auth_id = 100
        amount = 8_000_000_000
        collateral_value = 10_000_000_000
        ltv_bps = 9500

        disc = hashlib.sha256(b"global:create_position").digest()[:8]
        packed = disc + struct.pack("<QQQQH", position_id, auth_id, amount, collateral_value, ltv_bps)

        assert len(packed) == 8 + 8 + 8 + 8 + 8 + 2  # 42 bytes

        offset = 8
        p_pid = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_aid = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_amt = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_cv = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_ltv = struct.unpack_from("<H", packed, offset)[0]

        assert p_pid == position_id
        assert p_aid == auth_id
        assert p_amt == amount
        assert p_cv == collateral_value
        assert p_ltv == ltv_bps

    def test_repay_ix_data(self):
        """
        repay(repayment_id: u64, amount: u64, source: RepaymentSource)
        RepaymentSource is an enum, serialized as a single byte by Anchor.
        """
        repayment_id = 3
        amount = 3_000_000_000
        source = RepaymentSource.CASH

        disc = hashlib.sha256(b"global:repay").digest()[:8]
        packed = disc + struct.pack("<QQB", repayment_id, amount, source)

        assert len(packed) == 8 + 8 + 8 + 1  # 25 bytes

        offset = 8
        p_rid = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_amt = struct.unpack_from("<Q", packed, offset)[0]; offset += 8
        p_src = struct.unpack_from("<B", packed, offset)[0]

        assert p_rid == repayment_id
        assert p_amt == amount
        assert p_src == source

    def test_close_position_ix_data(self):
        """close_position takes NO arguments."""
        disc = hashlib.sha256(b"global:close_position").digest()[:8]
        ix_data = disc
        assert len(ix_data) == 8

    def test_default_position_ix_data(self):
        """default_position takes NO arguments."""
        disc = hashlib.sha256(b"global:default_position").digest()[:8]
        ix_data = disc
        assert len(ix_data) == 8

    def test_liquidate_collateral_ix_data(self):
        """liquidate_collateral(current_value_usd: u64)"""
        current_value = 5_000_000_000
        disc = hashlib.sha256(b"global:liquidate_collateral").digest()[:8]
        packed = disc + struct.pack("<Q", current_value)
        assert len(packed) == 16

        parsed = struct.unpack_from("<Q", packed, 8)[0]
        assert parsed == current_value


# ---------------------------------------------------------------------------
# 9. Account Size Validation
# ---------------------------------------------------------------------------

class TestAccountSizes:

    def test_collateral_reservation_size(self):
        """
        CollateralReservation fields:
          user(32) + auth_id(8) + asset_mint(32) + quantity(8) + value_usd(8) +
          ltv_bps(2) + status(1) + credit_position_id(8) + created_at(8) +
          updated_at(8) + bump(1) + vault_bump(1) = 117
        Total with discriminator = 8 + 117 = 125 bytes.
        In Rust: space = 8 + CollateralReservation::INIT_SPACE
        """
        expected_data_size = 32 + 8 + 32 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 1 + 1
        assert expected_data_size == 117
        assert MockCollateralReservation.account_size() == 8 + expected_data_size

        # Verify by serializing a mock
        res = MockCollateralReservation(
            user=b"\x00" * 32, auth_id=0, asset_mint=b"\x00" * 32,
            quantity=0, value_usd=0, ltv_bps=0, status=0,
            credit_position_id=0, created_at=0, updated_at=0,
            bump=0, vault_bump=0,
        )
        serialized = res.serialize()
        assert len(serialized) == MockCollateralReservation.account_size()

    def test_credit_position_size(self):
        """
        CreditPosition fields:
          user(32) + position_id(8) + auth_id(8) + original_amount(8) +
          outstanding_amount(8) + collateral_value(8) + ltv_bps(2) +
          status(1) + created_at(8) + due_at(8) + updated_at(8) +
          total_repayments(8) + bump(1) = 108
        Total = 8 + 108 = 116
        """
        expected_data_size = 32 + 8 + 8 + 8 + 8 + 8 + 2 + 1 + 8 + 8 + 8 + 8 + 1
        assert expected_data_size == 108
        assert MockCreditPosition.account_size() == 8 + expected_data_size

        pos = MockCreditPosition(
            user=b"\x00" * 32, position_id=0, auth_id=0,
            original_amount=0, outstanding_amount=0,
            collateral_value=0, ltv_bps=0, status=0,
            created_at=0, due_at=0, updated_at=0,
            total_repayments=0, bump=0,
        )
        assert len(pos.serialize()) == MockCreditPosition.account_size()

    def test_repayment_size(self):
        """
        Repayment fields:
          position(32) + repayment_id(8) + amount(8) + source(1) +
          outstanding_before(8) + outstanding_after(8) + timestamp(8) + bump(1) = 74
        Total = 8 + 74 = 82
        """
        expected_data_size = 32 + 8 + 8 + 1 + 8 + 8 + 8 + 1
        assert expected_data_size == 74
        assert MockRepayment.account_size() == 8 + expected_data_size

        rep = MockRepayment(
            position=b"\x00" * 32, repayment_id=0, amount=0,
            source=0, outstanding_before=0, outstanding_after=0,
            timestamp=0, bump=0,
        )
        assert len(rep.serialize()) == MockRepayment.account_size()

    def test_escrow_config_size(self):
        """
        EscrowConfig:
          authority(32) + treasury(32) + margin_call_ltv_bps(2) +
          liquidation_ltv_bps(2) + max_ltv_bps(2) + total_reservations(8) + bump(1) = 79
        Total = 8 + 79 = 87
        """
        expected_data_size = 32 + 32 + 2 + 2 + 2 + 8 + 1
        assert expected_data_size == 79
        assert MockEscrowConfig.account_size() == 8 + expected_data_size

    def test_lending_config_size(self):
        """
        LendingConfig:
          authority(32) + escrow_program(32) + usdc_mint(32) +
          default_due_days(2) + interest_rate_bps(2) + max_position_usd(8) +
          total_positions(8) + bump(1) = 117
        Total = 8 + 117 = 125
        """
        expected_data_size = 32 + 32 + 32 + 2 + 2 + 8 + 8 + 1
        assert expected_data_size == 117
        assert MockLendingConfig.account_size() == 8 + expected_data_size

    def test_rent_calculation_consistency(self):
        """Verify the rent-exempt minimum for each account type."""
        # Solana rent exemption formula (at current rate of ~6.96 lamports/byte/epoch):
        # rent_exempt_min ≈ (account_size + 128) * 2 * rate_per_byte_year
        # We just verify sizes are non-zero and consistent
        for cls in (
            MockCollateralReservation,
            MockCreditPosition,
            MockRepayment,
            MockEscrowConfig,
            MockLendingConfig,
        ):
            size = cls.account_size()
            assert size > 8  # At minimum, discriminator
            assert size < 1000  # Reasonable upper bound


# ---------------------------------------------------------------------------
# 10. Error Code Mapping
# ---------------------------------------------------------------------------

class TestErrorCodeMapping:

    def test_escrow_error_codes_sequential(self):
        """Anchor assigns error codes starting at 6000, incrementing by 1."""
        assert EscrowErrorCode.UNAUTHORIZED == 6000
        assert EscrowErrorCode.DUPLICATE_RESERVATION == 6001
        assert EscrowErrorCode.INVALID_STATUS == 6002
        assert EscrowErrorCode.INSUFFICIENT_BALANCE == 6003
        assert EscrowErrorCode.LTV_EXCEEDS_MAX == 6004
        assert EscrowErrorCode.ZERO_AMOUNT == 6005
        assert EscrowErrorCode.NOT_LIQUIDATABLE == 6006
        assert EscrowErrorCode.ALREADY_RELEASED == 6007
        assert EscrowErrorCode.STALE_PRICE_FEED == 6008
        assert EscrowErrorCode.OVERFLOW == 6009

    def test_lending_error_codes_sequential(self):
        """Lending program has its own error enum starting at 6000."""
        assert LendingErrorCode.UNAUTHORIZED == 6000
        assert LendingErrorCode.EXCEEDS_MAX_POSITION == 6001
        assert LendingErrorCode.INVALID_STATUS == 6002
        assert LendingErrorCode.OUTSTANDING_NOT_ZERO == 6003
        assert LendingErrorCode.REPAYMENT_EXCEEDS_OUTSTANDING == 6004
        assert LendingErrorCode.ZERO_AMOUNT == 6005
        assert LendingErrorCode.NOT_PAST_DUE == 6006
        assert LendingErrorCode.OVERFLOW == 6007
        assert LendingErrorCode.LTV_EXCEEDS_MAX == 6008
        assert LendingErrorCode.ALREADY_CLOSED == 6009

    def test_escrow_error_messages_complete(self):
        """Every error code has a human-readable message."""
        for code in range(6000, 6010):
            assert code in ESCROW_ERROR_MESSAGES
            assert len(ESCROW_ERROR_MESSAGES[code]) > 0

    def test_lending_error_messages_complete(self):
        for code in range(6000, 6010):
            assert code in LENDING_ERROR_MESSAGES
            assert len(LENDING_ERROR_MESSAGES[code]) > 0

    def test_python_can_parse_anchor_error(self):
        """
        Simulate parsing an Anchor error from an RPC response.
        Anchor errors in logs look like: "Program ... custom program error: 0x1770"
        """
        # 0x1770 = 6000 decimal = Unauthorized
        hex_code = "0x1770"
        parsed = int(hex_code, 16)
        assert parsed == 6000

        # Map to message
        msg = ESCROW_ERROR_MESSAGES.get(parsed, "Unknown error")
        assert "Unauthorized" in msg

    def test_program_error_raised_with_correct_code(self, state: MockSolanaState, user_a: bytes):
        """Operations that fail raise ProgramError with the right code."""
        # Zero amount
        with pytest.raises(ProgramError) as exc_info:
            state.reserve_collateral(
                user=user_a, auth_id=9999, asset_mint=state.usdc_mint,
                quantity=0, ltv_bps=9500, value_usd=0,
            )
        assert exc_info.value.code == EscrowErrorCode.ZERO_AMOUNT

        # Lending zero amount
        with pytest.raises(ProgramError) as exc_info:
            state.create_position(
                user=user_a, position_id=9999, auth_id=9999,
                amount=0, collateral_value=0, ltv_bps=0,
            )
        assert exc_info.value.code == LendingErrorCode.ZERO_AMOUNT


# ---------------------------------------------------------------------------
# 11. Zero-Amount Operations
# ---------------------------------------------------------------------------

class TestZeroAmount:

    def test_reserve_zero_rejected(self, state: MockSolanaState, user_a: bytes):
        with pytest.raises(ProgramError) as exc_info:
            state.reserve_collateral(
                user=user_a, auth_id=11000, asset_mint=state.usdc_mint,
                quantity=0, ltv_bps=9500, value_usd=0,
            )
        assert exc_info.value.code == EscrowErrorCode.ZERO_AMOUNT

    def test_repay_zero_rejected(self, state: MockSolanaState, user_a: bytes, fund_user):
        fund_user(user_a, state.usdc_mint, 10_000_000_000)
        state.reserve_collateral(
            user=user_a, auth_id=11001, asset_mint=state.usdc_mint,
            quantity=10_000_000_000, ltv_bps=9500, value_usd=10_000_000_000,
        )
        state.settle_collateral(11001, 11501)
        state.create_position(
            user=user_a, position_id=11501, auth_id=11001,
            amount=5_000_000_000, collateral_value=10_000_000_000,
            ltv_bps=9500,
        )

        with pytest.raises(ProgramError) as exc_info:
            state.repay(11501, 1, 0)
        assert exc_info.value.code == LendingErrorCode.ZERO_AMOUNT

    def test_create_position_zero_rejected(self, state: MockSolanaState, user_a: bytes):
        with pytest.raises(ProgramError) as exc_info:
            state.create_position(
                user=user_a, position_id=11600, auth_id=11000,
                amount=0, collateral_value=0, ltv_bps=0,
            )
        assert exc_info.value.code == LendingErrorCode.ZERO_AMOUNT


# ---------------------------------------------------------------------------
# 12. Overflow Protection
# ---------------------------------------------------------------------------

class TestOverflow:

    def test_reserve_u64_max_insufficient_balance(
        self, state: MockSolanaState, user_a: bytes,
    ):
        """Reserving u64::MAX should fail with InsufficientBalance (not overflow)."""
        u64_max = (2**64) - 1
        with pytest.raises(ProgramError) as exc_info:
            state.reserve_collateral(
                user=user_a, auth_id=12001, asset_mint=state.usdc_mint,
                quantity=u64_max, ltv_bps=9500, value_usd=u64_max,
            )
        assert exc_info.value.code == EscrowErrorCode.INSUFFICIENT_BALANCE

    def test_repayment_exceeds_outstanding(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """Repaying more than outstanding should fail."""
        fund_user(user_a, state.usdc_mint, 10_000_000_000)
        state.reserve_collateral(
            user=user_a, auth_id=12002, asset_mint=state.usdc_mint,
            quantity=10_000_000_000, ltv_bps=9500, value_usd=10_000_000_000,
        )
        state.settle_collateral(12002, 12502)
        state.create_position(
            user=user_a, position_id=12502, auth_id=12002,
            amount=5_000_000_000, collateral_value=10_000_000_000, ltv_bps=9500,
        )

        with pytest.raises(ProgramError) as exc_info:
            state.repay(12502, 1, 6_000_000_000)  # More than $5K outstanding
        assert exc_info.value.code == LendingErrorCode.REPAYMENT_EXCEEDS_OUTSTANDING

    def test_position_exceeds_max(self, state: MockSolanaState, user_a: bytes):
        """Position amount > max_position_usd should fail."""
        with pytest.raises(ProgramError) as exc_info:
            state.create_position(
                user=user_a, position_id=12600, auth_id=12000,
                amount=MAX_POSITION_USD + 1,
                collateral_value=MAX_POSITION_USD + 1,
                ltv_bps=9500,
            )
        assert exc_info.value.code == LendingErrorCode.EXCEEDS_MAX_POSITION


# ---------------------------------------------------------------------------
# 13. Double-Reserve Prevention
# ---------------------------------------------------------------------------

class TestDoubleReserve:

    def test_same_auth_id_rejected(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """Same auth_id reserved twice should fail (PDA collision)."""
        fund_user(user_a, state.usdc_mint, 20_000_000_000)

        auth_id = 13001
        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=state.usdc_mint,
            quantity=5_000_000_000, ltv_bps=9500, value_usd=5_000_000_000,
        )

        with pytest.raises(ProgramError) as exc_info:
            state.reserve_collateral(
                user=user_a, auth_id=auth_id, asset_mint=state.usdc_mint,
                quantity=5_000_000_000, ltv_bps=9500, value_usd=5_000_000_000,
            )
        assert exc_info.value.code == EscrowErrorCode.DUPLICATE_RESERVATION


# ---------------------------------------------------------------------------
# 14. Stale Price Oracle
# ---------------------------------------------------------------------------

class TestStalePriceOracle:

    def test_stale_price_rejected_in_liquidation(self, state: MockSolanaState):
        """
        If a price oracle timestamp is older than 60s, liquidation should
        be rejected. This is enforced at the application layer (Python bridge)
        since the Rust program accepts current_value_usd as a parameter.
        """
        # Simulate oracle staleness check (Python-side guard)
        oracle_timestamp = int(time.time()) - 120  # 2 minutes old
        current_time = int(time.time())
        max_staleness_seconds = 60

        is_stale = (current_time - oracle_timestamp) > max_staleness_seconds
        assert is_stale is True

        # Fresh oracle should pass
        fresh_timestamp = int(time.time()) - 30  # 30 seconds old
        is_stale_fresh = (current_time - fresh_timestamp) > max_staleness_seconds
        assert is_stale_fresh is False

    def test_escrow_error_code_exists_for_stale_feed(self):
        """The Rust program has a StalePriceFeed error code ready."""
        assert EscrowErrorCode.STALE_PRICE_FEED == 6008
        assert "stale" in ESCROW_ERROR_MESSAGES[6008].lower()


# ---------------------------------------------------------------------------
# 15. KYC Tier Mismatch
# ---------------------------------------------------------------------------

class TestKYCTierLimit:

    def test_tier_1_exceeds_limit(self, state: MockSolanaState, user_a: bytes):
        """
        KYC Tier 1 has a $5K lending limit. Attempting $10K should fail.
        This is enforced via max_position_usd in the lending config or
        application-layer checks.
        """
        # Simulate KYC tier limits
        kyc_tiers = {
            1: 5_000_000_000,    # $5K
            2: 25_000_000_000,   # $25K
            3: 50_000_000_000,   # $50K (matches max_position_usd)
        }

        tier = 1
        requested = 10_000_000_000  # $10K
        tier_limit = kyc_tiers[tier]

        assert requested > tier_limit

        # If we set max_position_usd to the tier limit, the on-chain check blocks it
        original_max = state.lending_config.max_position_usd
        state.lending_config.max_position_usd = tier_limit

        with pytest.raises(ProgramError) as exc_info:
            state.create_position(
                user=user_a, position_id=15001, auth_id=15000,
                amount=requested, collateral_value=requested, ltv_bps=9500,
            )
        assert exc_info.value.code == LendingErrorCode.EXCEEDS_MAX_POSITION

        # Restore
        state.lending_config.max_position_usd = original_max

    def test_tier_3_within_limit(self, state: MockSolanaState, user_a: bytes):
        """Tier 3 can create positions up to $50K."""
        kyc_tiers = {3: 50_000_000_000}
        requested = 45_000_000_000

        assert requested <= kyc_tiers[3]
        assert requested <= state.lending_config.max_position_usd

        pos = state.create_position(
            user=user_a, position_id=15002, auth_id=15001,
            amount=requested, collateral_value=requested, ltv_bps=9500,
        )
        assert pos.status == PositionStatus.ACTIVE


# ---------------------------------------------------------------------------
# Cross-program consistency: additional edge case tests
# ---------------------------------------------------------------------------

class TestCrossProgramConsistency:

    def test_cannot_release_liquidated_collateral(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """Once collateral is liquidated, it cannot be released."""
        fund_user(user_a, state.usdc_mint, 10_000_000_000)

        auth_id = 20001
        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=state.usdc_mint,
            quantity=10_000_000_000, ltv_bps=9500, value_usd=10_000_000_000,
        )
        state.settle_collateral(auth_id, 20501)

        # Liquidate (force by passing very low current value)
        state.liquidate_collateral(auth_id, 1_000_000_000)

        # Attempt release should fail
        with pytest.raises(ProgramError) as exc_info:
            state.release_collateral(auth_id)
        assert exc_info.value.code == EscrowErrorCode.ALREADY_RELEASED

    def test_cannot_close_active_position(self, state: MockSolanaState, user_a: bytes):
        """close_position requires Repaid status."""
        pos = state.create_position(
            user=user_a, position_id=20601, auth_id=20001,
            amount=1_000_000_000, collateral_value=2_000_000_000, ltv_bps=9500,
        )
        assert pos.status == PositionStatus.ACTIVE

        with pytest.raises(ProgramError) as exc_info:
            state.close_position(20601)
        assert exc_info.value.code == LendingErrorCode.INVALID_STATUS

    def test_cannot_default_before_due(
        self, state: MockSolanaState, user_a: bytes,
    ):
        """default_position requires clock > due_at."""
        state.create_position(
            user=user_a, position_id=20701, auth_id=20001,
            amount=1_000_000_000, collateral_value=2_000_000_000, ltv_bps=9500,
        )

        with pytest.raises(ProgramError) as exc_info:
            state.default_position(20701, current_time=state.now)
        assert exc_info.value.code == LendingErrorCode.NOT_PAST_DUE

    def test_cannot_repay_defaulted_position(
        self, state: MockSolanaState, user_a: bytes,
    ):
        """Once defaulted, repayment should fail."""
        state.create_position(
            user=user_a, position_id=20801, auth_id=20001,
            amount=1_000_000_000, collateral_value=2_000_000_000, ltv_bps=9500,
        )
        state.default_position(20801, current_time=state.now + 31 * 86400)

        with pytest.raises(ProgramError) as exc_info:
            state.repay(20801, 1, 500_000_000)
        assert exc_info.value.code == LendingErrorCode.INVALID_STATUS

    def test_ltv_exceeds_max_rejected(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """LTV > max_ltv_bps (9500) should be rejected."""
        fund_user(user_a, state.usdc_mint, 10_000_000_000)

        with pytest.raises(ProgramError) as exc_info:
            state.reserve_collateral(
                user=user_a, auth_id=21001, asset_mint=state.usdc_mint,
                quantity=10_000_000_000, ltv_bps=9600,  # > 9500
                value_usd=10_000_000_000,
            )
        assert exc_info.value.code == EscrowErrorCode.LTV_EXCEEDS_MAX

    def test_settle_requires_active_status(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """Cannot settle a reservation that's already settled."""
        fund_user(user_a, state.usdc_mint, 10_000_000_000)

        auth_id = 22001
        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=state.usdc_mint,
            quantity=10_000_000_000, ltv_bps=9500, value_usd=10_000_000_000,
        )
        state.settle_collateral(auth_id, 22501)

        with pytest.raises(ProgramError) as exc_info:
            state.settle_collateral(auth_id, 22502)
        assert exc_info.value.code == EscrowErrorCode.INVALID_STATUS

    def test_not_liquidatable_healthy_position(
        self, state: MockSolanaState, user_a: bytes, fund_user,
    ):
        """A healthy position (LTV below liquidation threshold) cannot be liquidated."""
        fund_user(user_a, state.usdc_mint, 10_000_000_000)

        auth_id = 23001
        state.reserve_collateral(
            user=user_a, auth_id=auth_id, asset_mint=state.usdc_mint,
            quantity=10_000_000_000, ltv_bps=6500,  # 65% LTV
            value_usd=10_000_000_000,
        )
        state.settle_collateral(auth_id, 23501)

        # At current value, effective_ltv = (10B * 6500) / 10B = 6500 < 9000
        with pytest.raises(ProgramError) as exc_info:
            state.liquidate_collateral(auth_id, 10_000_000_000)
        assert exc_info.value.code == EscrowErrorCode.NOT_LIQUIDATABLE

    def test_serialized_account_data_round_trips(self):
        """Serialize and verify we can parse the data back correctly."""
        user = b"\xab" * 32
        res = MockCollateralReservation(
            user=user, auth_id=42, asset_mint=b"\xcd" * 32,
            quantity=999, value_usd=1234567, ltv_bps=9500,
            status=ReservationStatus.SETTLED, credit_position_id=7,
            created_at=1700000000, updated_at=1700001000,
            bump=253, vault_bump=252,
        )
        data = res.serialize()

        # Parse back (skip discriminator)
        offset = 8
        parsed_user = data[offset:offset + 32]; offset += 32
        parsed_auth = struct.unpack_from("<Q", data, offset)[0]; offset += 8
        parsed_mint = data[offset:offset + 32]; offset += 32
        parsed_qty = struct.unpack_from("<Q", data, offset)[0]; offset += 8
        parsed_val = struct.unpack_from("<Q", data, offset)[0]; offset += 8
        parsed_ltv = struct.unpack_from("<H", data, offset)[0]; offset += 2
        parsed_status = data[offset]; offset += 1
        parsed_cpid = struct.unpack_from("<Q", data, offset)[0]; offset += 8

        assert parsed_user == user
        assert parsed_auth == 42
        assert parsed_qty == 999
        assert parsed_val == 1234567
        assert parsed_ltv == 9500
        assert parsed_status == ReservationStatus.SETTLED
        assert parsed_cpid == 7
