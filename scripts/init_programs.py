"""
Initialize the 4 on-chain Solana programs for the gethr system.

Usage:
    python -m blockchain.scripts.init_programs [--dry-run] [--program PROGRAM]

Programs: escrow, lending, settlement, kyc_gate (default: all)
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import struct
import sys

import structlog
from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
from solders.pubkey import Pubkey  # type: ignore[import-untyped]
from solders.system_program import ID as SYSTEM_PROGRAM  # type: ignore[import-untyped]
from solders.transaction import Transaction  # type: ignore[import-untyped]

from blockchain.bridge.config import BlockchainConfig
from blockchain.bridge.solana_client import SolanaClient

log = structlog.get_logger(__name__)

# ---------------------------------------------------------------------------
# Anchor discriminator helper
# ---------------------------------------------------------------------------

def _anchor_discriminator(namespace: str, name: str) -> bytes:
    """First 8 bytes of sha256("namespace:name") — Anchor instruction sighash."""
    return hashlib.sha256(f"{namespace}:{name}".encode()).digest()[:8]


IX_DISC = _anchor_discriminator("global", "initialize")

# ---------------------------------------------------------------------------
# Per-program initialization specs
# ---------------------------------------------------------------------------

PROGRAMS: dict[str, dict] = {
    "escrow": {
        "config_attr": "ESCROW_PROGRAM_ID",
        "pda_seed": b"escrow_config",
        "build_data": lambda cfg: (
            IX_DISC
            + struct.pack("<H", cfg.MERCHANT_FEE_BPS)  # fee_bps: u16
        ),
    },
    "lending": {
        "config_attr": "LENDING_PROGRAM_ID",
        "pda_seed": b"lending_config",
        "build_data": lambda _cfg: (
            IX_DISC
            + struct.pack("<H", 500)   # base_rate_bps: u16  (5%)
            + struct.pack("<H", 1500)  # max_rate_bps:  u16  (15%)
            + struct.pack("<H", 200)   # spread_bps:    u16  (2%)
        ),
    },
    "settlement": {
        "config_attr": "SETTLEMENT_PROGRAM_ID",
        "pda_seed": b"settlement_config",
        "build_data": lambda cfg: (
            IX_DISC
            + bytes(Pubkey.from_string(cfg.USDC_MINT))  # usdc_mint: Pubkey (32 bytes)
        ),
        "extra_accounts": lambda cfg, _pda: [
            AccountMeta(
                pubkey=Pubkey.from_string(cfg.USDC_MINT),
                is_signer=False,
                is_writable=False,
            ),
        ],
    },
    "kyc_gate": {
        "config_attr": "KYC_GATE_PROGRAM_ID",
        "pda_seed": b"kyc_config",
        "build_data": lambda _cfg: (
            IX_DISC
            + struct.pack("<B", 1)  # provider_type: u8 (1 = WorldID)
            + struct.pack("<B", 1)  # require_liveness: bool
        ),
    },
}


async def _init_program(
    client: SolanaClient,
    cfg: BlockchainConfig,
    name: str,
    spec: dict,
    dry_run: bool,
) -> bool:
    """Initialize a single program. Returns True if a tx was sent."""
    program_id = Pubkey.from_string(getattr(cfg, spec["config_attr"]))
    pda, bump = client.derive_pda([spec["pda_seed"]], program_id)

    # Idempotency: skip if config account already exists
    existing = await client.get_account_data(pda)
    if existing is not None:
        log.info("already_initialized", program=name, config_pda=str(pda))
        return False

    ix_data = spec["build_data"](cfg) + struct.pack("<B", bump)

    accounts = [
        AccountMeta(pubkey=client.authority_pubkey, is_signer=True, is_writable=True),
        AccountMeta(pubkey=pda, is_signer=False, is_writable=True),
        AccountMeta(pubkey=SYSTEM_PROGRAM, is_signer=False, is_writable=False),
    ]

    extra_fn = spec.get("extra_accounts")
    if extra_fn is not None:
        accounts.extend(extra_fn(cfg, pda))

    ix = Instruction(program_id, ix_data, accounts)

    if dry_run:
        log.info(
            "dry_run",
            program=name,
            program_id=str(program_id),
            config_pda=str(pda),
            bump=bump,
            ix_data_hex=ix_data.hex(),
        )
        return False

    tx = Transaction.new_with_payer([ix], client.authority_pubkey)
    sig = await client.send_transaction(tx)
    confirmed = await client.confirm_transaction(sig)

    log.info(
        "initialized",
        program=name,
        signature=sig,
        confirmed=confirmed,
        config_pda=str(pda),
    )
    return True


async def main(args: argparse.Namespace) -> None:
    cfg = BlockchainConfig()
    client = SolanaClient(cfg.SOLANA_RPC_URL, cfg.SOLANA_AUTHORITY_KEYPAIR)

    targets = PROGRAMS if args.program == "all" else {args.program: PROGRAMS[args.program]}

    try:
        for name, spec in targets.items():
            await _init_program(client, cfg, name, spec, args.dry_run)
    finally:
        await client.close()


def cli() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize gethr on-chain Solana programs",
    )
    parser.add_argument(
        "--program",
        choices=[*PROGRAMS, "all"],
        default="all",
        help="Which program to initialize (default: all)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be sent without submitting transactions",
    )
    args = parser.parse_args()
    asyncio.run(main(args))


if __name__ == "__main__":
    cli()
