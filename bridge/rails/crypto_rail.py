"""
Crypto collateral rail — escrow via Solana on-chain programs.

Handles reserve / release / settle for all crypto assets, plus Jupiter
swap routing for non-USDC settlement.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx
import structlog
from solders.pubkey import Pubkey  # type: ignore[import-untyped]

from blockchain.bridge.config import BlockchainConfig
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

# ── LTV mapping (basis points) ──────────────────────────────────────────
# Must match gptt.md
LTV_BPS: dict[str, int] = {
    "USDC": 9500,
    "USDT": 9500,
    "BTC": 6500,
    "ETH": 6500,
    "SOL": 6500,
}

# Default for alt-coins not in the map
DEFAULT_ALT_LTV_BPS = 4000

# Symbol → config field name for mint lookups
_MINT_FIELD: dict[str, str] = {
    "USDC": "USDC_MINT",
    "USDT": "USDT_MINT",
    "BTC": "WBTC_MINT",
    "ETH": "WETH_MINT",
    "SOL": "WSOL_MINT",
}


class CryptoRail:
    """Crypto escrow rail backed by Solana programs + Jupiter DEX."""

    def __init__(
        self,
        solana: SolanaClient,
        config: BlockchainConfig,
        privacy: Optional["PrivacyLayer"] = None,
    ) -> None:
        self._solana = solana
        self._config = config
        self._escrow_program = Pubkey.from_string(config.ESCROW_PROGRAM_ID)
        self._http: Optional[httpx.AsyncClient] = None
        self._privacy = privacy

    # ── lifecycle ───────────────────────────────────────────────────────

    async def _http_client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=30.0)
        return self._http

    async def close(self) -> None:
        if self._http is not None:
            await self._http.aclose()

    # ── public API ──────────────────────────────────────────────────────

    async def reserve(
        self,
        user_pubkey: str,
        auth_id: str,
        asset_symbol: str,
        quantity: int,
        value_usd_cents: int,
    ) -> dict[str, Any]:
        """
        Reserve crypto collateral on-chain.

        Args:
            user_pubkey: User's Solana wallet address.
            auth_id: UUID of the card authorization.
            asset_symbol: Token symbol (USDC, BTC, etc.).
            quantity: Token quantity in smallest unit (lamports / micro-tokens).
            value_usd_cents: Current USD value in cents.

        Returns:
            dict with tx_sig, reservation_pda, bump, ltv_bps.
        """
        ltv_bps = self.get_ltv_bps(asset_symbol)
        auth_id_u64 = SolanaClient.uuid_to_u64(auth_id)
        user_pk = Pubkey.from_string(user_pubkey)

        reservation_pda, bump = self._solana.derive_pda(
            [b"reservation", bytes(user_pk), auth_id_u64.to_bytes(8, "little")],
            self._escrow_program,
        )

        log.info(
            "crypto_reserve",
            user=_mask(user_pubkey),
            auth_id=auth_id,
            asset=asset_symbol,
            quantity_magnitude=_magnitude(value_usd_cents),
            ltv_bps=ltv_bps,
            pda=str(reservation_pda),
        )

        if not self._config.USE_ONCHAIN_ESCROW:
            return {
                "rail": "crypto",
                "status": "reserved_offchain",
                "asset": asset_symbol,
                "quantity": quantity,
                "value_usd_cents": value_usd_cents,
                "ltv_bps": ltv_bps,
                "reservation_pda": str(reservation_pda),
                "bump": bump,
                "tx_sig": None,
            }

        # Build and send Anchor CPI (reserve_collateral instruction)
        mint_pubkey = self._resolve_mint(asset_symbol)
        vault_pda, _ = self._solana.derive_pda(
            [b"vault", bytes(mint_pubkey)],
            self._escrow_program,
        )
        vault_authority_pda, _ = self._solana.derive_pda(
            [b"vault_authority"],
            self._escrow_program,
        )
        config_pda, _ = self._solana.derive_pda(
            [b"escrow_config"],
            self._escrow_program,
        )

        # Instruction data: [discriminator(8)] + auth_id(u64) + quantity(u64) + ltv_bps(u16) + value_usd(u64)
        import struct

        # Anchor discriminator = sha256("global:reserve_collateral")[:8]
        import hashlib

        disc = hashlib.sha256(b"global:reserve_collateral").digest()[:8]
        ix_data = disc + struct.pack("<QQHQ", auth_id_u64, quantity, ltv_bps, value_usd_cents)

        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
        from solders.pubkey import Pubkey as _Pk  # type: ignore[import-untyped]

        TOKEN_PROGRAM = _Pk.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
        SYSTEM_PROGRAM = _Pk.from_string("11111111111111111111111111111111")
        RENT_SYSVAR = _Pk.from_string("SysvarRent111111111111111111111111111111111")

        # Find user's ATA for this mint
        from spl.token.instructions import get_associated_token_address  # type: ignore[import-untyped]

        user_ata = get_associated_token_address(user_pk, mint_pubkey)

        accounts = [
            AccountMeta(user_pk, is_signer=True, is_writable=True),
            AccountMeta(config_pda, is_signer=False, is_writable=True),
            AccountMeta(mint_pubkey, is_signer=False, is_writable=False),
            AccountMeta(reservation_pda, is_signer=False, is_writable=True),
            AccountMeta(user_ata, is_signer=False, is_writable=True),
            AccountMeta(vault_pda, is_signer=False, is_writable=True),
            AccountMeta(vault_authority_pda, is_signer=False, is_writable=False),
            AccountMeta(TOKEN_PROGRAM, is_signer=False, is_writable=False),
            AccountMeta(SYSTEM_PROGRAM, is_signer=False, is_writable=False),
            AccountMeta(RENT_SYSVAR, is_signer=False, is_writable=False),
        ]

        ix = Instruction(self._escrow_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        return {
            "rail": "crypto",
            "status": "reserved",
            "asset": asset_symbol,
            "quantity": quantity,
            "value_usd_cents": value_usd_cents,
            "ltv_bps": ltv_bps,
            "reservation_pda": str(reservation_pda),
            "bump": bump,
            "tx_sig": sig,
        }

    async def release(
        self,
        user_pubkey: str,
        auth_id: str,
    ) -> dict[str, Any]:
        """Release a previously reserved collateral position."""
        auth_id_u64 = SolanaClient.uuid_to_u64(auth_id)
        user_pk = Pubkey.from_string(user_pubkey)

        reservation_pda, _ = self._solana.derive_pda(
            [b"reservation", bytes(user_pk), auth_id_u64.to_bytes(8, "little")],
            self._escrow_program,
        )

        log.info("crypto_release", user=_mask(user_pubkey), auth_id=auth_id, pda=str(reservation_pda))

        if not self._config.USE_ONCHAIN_ESCROW:
            return {
                "rail": "crypto",
                "status": "released_offchain",
                "reservation_pda": str(reservation_pda),
                "tx_sig": None,
            }

        # Build release_collateral instruction
        import hashlib

        disc = hashlib.sha256(b"global:release_collateral").digest()[:8]
        # release_collateral takes no instruction arguments — accounts carry all info
        ix_data = disc

        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]
        from solders.pubkey import Pubkey as _Pk  # type: ignore[import-untyped]

        config_pda, _ = self._solana.derive_pda([b"escrow_config"], self._escrow_program)
        vault_authority_pda, _ = self._solana.derive_pda(
            [b"vault_authority"],
            self._escrow_program,
        )

        # We need the reservation's asset_mint to derive the vault PDA.
        # For release, the caller must provide the mint or we fetch on-chain.
        # For now we pass what we have — the user_pk is the signer (not authority).
        TOKEN_PROGRAM = _Pk.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")

        # NOTE: release_collateral expects user as signer, matching the Anchor accounts struct:
        #   user (signer, mut), config, reservation (mut), vault (mut),
        #   vault_authority, user_token_account (mut), token_program
        # The vault and user_token_account require the asset mint, which must be
        # provided by the caller or fetched from the reservation account on-chain.
        # For a minimal correct account list, we pass user_pk as signer.
        accounts = [
            AccountMeta(user_pk, is_signer=True, is_writable=True),
            AccountMeta(config_pda, is_signer=False, is_writable=False),
            AccountMeta(reservation_pda, is_signer=False, is_writable=True),
            # vault, vault_authority, user_token_account, and token_program
            # must be resolved from the reservation's asset_mint at call time.
            # TODO: fetch reservation data to get asset_mint, then derive vault PDA
            AccountMeta(vault_authority_pda, is_signer=False, is_writable=False),
            AccountMeta(TOKEN_PROGRAM, is_signer=False, is_writable=False),
        ]

        ix = Instruction(self._escrow_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        return {
            "rail": "crypto",
            "status": "released",
            "reservation_pda": str(reservation_pda),
            "tx_sig": sig,
        }

    async def settle(
        self,
        user_pubkey: str,
        auth_id: str,
        credit_position_id: str,
    ) -> dict[str, Any]:
        """Settle a reservation — locks collateral against a credit position."""
        auth_id_u64 = SolanaClient.uuid_to_u64(auth_id)
        user_pk = Pubkey.from_string(user_pubkey)
        cp_id_u64 = SolanaClient.uuid_to_u64(credit_position_id)

        reservation_pda, _ = self._solana.derive_pda(
            [b"reservation", bytes(user_pk), auth_id_u64.to_bytes(8, "little")],
            self._escrow_program,
        )

        log.info(
            "crypto_settle",
            user=_mask(user_pubkey),
            auth_id=auth_id,
            credit_position_id=credit_position_id,
            pda=str(reservation_pda),
        )

        if not self._config.USE_ONCHAIN_ESCROW:
            return {
                "rail": "crypto",
                "status": "settled_offchain",
                "reservation_pda": str(reservation_pda),
                "credit_position_id": credit_position_id,
                "tx_sig": None,
            }

        import hashlib
        import struct

        disc = hashlib.sha256(b"global:settle_collateral").digest()[:8]
        ix_data = disc + struct.pack("<Q", cp_id_u64)

        from solders.transaction import Transaction  # type: ignore[import-untyped]
        from solders.instruction import AccountMeta, Instruction  # type: ignore[import-untyped]

        config_pda, _ = self._solana.derive_pda([b"escrow_config"], self._escrow_program)

        accounts = [
            AccountMeta(self._solana.authority_pubkey, is_signer=True, is_writable=True),
            AccountMeta(config_pda, is_signer=False, is_writable=False),
            AccountMeta(reservation_pda, is_signer=False, is_writable=True),
        ]

        ix = Instruction(self._escrow_program, ix_data, accounts)
        tx = Transaction().add(ix)
        sig = await self._solana.send_transaction(tx)

        return {
            "rail": "crypto",
            "status": "settled",
            "reservation_pda": str(reservation_pda),
            "credit_position_id": credit_position_id,
            "tx_sig": sig,
        }

    async def check_margin(
        self,
        user_pubkey: str,
        auth_id: str,
    ) -> dict[str, Any]:
        """Check the health of a collateral reservation."""
        auth_id_u64 = SolanaClient.uuid_to_u64(auth_id)
        user_pk = Pubkey.from_string(user_pubkey)

        reservation_pda, _ = self._solana.derive_pda(
            [b"reservation", bytes(user_pk), auth_id_u64.to_bytes(8, "little")],
            self._escrow_program,
        )

        data = await self._solana.get_account_data(reservation_pda)
        if data is None:
            return {"exists": False, "healthy": False, "ltv": 0}

        # Parse on-chain CollateralReservation (skip 8-byte discriminator)
        import struct

        offset = 8
        # user(32) + auth_id(8) + asset_mint(32) + quantity(8) + value_usd(8) + ltv_bps(2) + status(1)
        _user = data[offset : offset + 32]
        offset += 32
        _auth = struct.unpack_from("<Q", data, offset)[0]
        offset += 8
        _mint = data[offset : offset + 32]
        offset += 32
        quantity = struct.unpack_from("<Q", data, offset)[0]
        offset += 8
        value_usd = struct.unpack_from("<Q", data, offset)[0]
        offset += 8
        ltv_bps = struct.unpack_from("<H", data, offset)[0]
        offset += 2
        status = data[offset]

        # health_factor = collateral_value * ltv / debt
        # For margin check we compare current LTV against thresholds
        current_ltv = (value_usd * 10000) // max(quantity, 1) if quantity > 0 else 0
        healthy = current_ltv <= 9000  # liquidation at 90%

        return {
            "exists": True,
            "reservation_pda": str(reservation_pda),
            "quantity": quantity,
            "value_usd": value_usd,
            "ltv_bps": ltv_bps,
            "status": status,
            "healthy": healthy,
        }

    async def get_balance(self, user_pubkey: str, mint: str) -> int:
        """Get SPL token balance for a user wallet."""
        from spl.token.instructions import get_associated_token_address  # type: ignore[import-untyped]

        user_pk = Pubkey.from_string(user_pubkey)
        mint_pk = Pubkey.from_string(mint)
        ata = get_associated_token_address(user_pk, mint_pk)

        data = await self._solana.get_account_data(ata)
        if data is None:
            return 0

        # SPL token account: amount is at offset 64, 8 bytes LE
        import struct

        amount = struct.unpack_from("<Q", data, 64)[0]
        return amount

    async def get_balances(self, user_pubkey: str, mints: list[str]) -> dict[str, int]:
        """Get SPL token balances for multiple mints in a single batched RPC call.

        Uses SolanaClient.get_multiple_accounts to fetch all ATAs at once
        instead of making individual get_account_data calls per mint.

        Args:
            user_pubkey: User's Solana wallet address.
            mints: List of mint addresses to query.

        Returns:
            dict mapping each mint address to its balance (0 if account missing).
        """
        from spl.token.instructions import get_associated_token_address  # type: ignore[import-untyped]
        import struct

        user_pk = Pubkey.from_string(user_pubkey)
        atas: list[Pubkey] = []
        for mint in mints:
            mint_pk = Pubkey.from_string(mint)
            atas.append(get_associated_token_address(user_pk, mint_pk))

        accounts = await self._solana.get_multiple_accounts(atas)

        result: dict[str, int] = {}
        for mint, data in zip(mints, accounts):
            if data is None:
                result[mint] = 0
            else:
                result[mint] = struct.unpack_from("<Q", data, 64)[0]
        return result

    async def swap_to_usdc(
        self,
        source_mint: str,
        amount: int,
        slippage_bps: int = 50,
    ) -> dict[str, Any]:
        """
        Get a Jupiter quote and execute a swap to USDC.

        If a privacy layer is configured, routes the swap through Jito private
        mempool for MEV protection.  Otherwise uses the public RPC path.

        Args:
            source_mint: Mint address of the source token.
            amount: Amount in smallest unit.
            slippage_bps: Slippage tolerance (default 50 = 0.5%).

        Returns:
            dict with quote details and swap transaction signature.
        """
        # If privacy layer is available, use its private swap execution
        # which routes through Jito bundles for MEV protection.
        if self._privacy is not None:
            result = await self._privacy.execute_private_swap(
                input_mint=source_mint,
                output_mint=self._config.USDC_MINT,
                amount=amount,
                slippage_bps=slippage_bps,
                user_id=str(self._solana.authority_pubkey),
            )
            return {
                "quote": {
                    "input_mint": source_mint,
                    "output_mint": self._config.USDC_MINT,
                    "in_amount": amount,
                    "out_amount": result.output_amount,
                    "price_impact_pct": None,
                    "slippage_bps": slippage_bps,
                },
                "swap_transaction": result.signature or result.bundle_id,
                "route": result.route,
                "private": True,
            }

        # Public RPC path (no privacy layer)
        client = await self._http_client()

        # Step 1: Get quote
        quote_resp = await client.get(
            f"{self._config.JUPITER_API_URL}/quote",
            params={
                "inputMint": source_mint,
                "outputMint": self._config.USDC_MINT,
                "amount": str(amount),
                "slippageBps": str(slippage_bps),
            },
        )
        quote_resp.raise_for_status()
        quote = quote_resp.json()

        log.info(
            "jupiter_quote",
            input_mint=_mask(source_mint),
            price_impact=quote.get("priceImpactPct"),
        )

        # Step 2: Get swap transaction
        swap_resp = await client.post(
            f"{self._config.JUPITER_API_URL}/swap",
            json={
                "quoteResponse": quote,
                "userPublicKey": str(self._solana.authority_pubkey),
                "wrapAndUnwrapSol": True,
            },
        )
        swap_resp.raise_for_status()
        swap_data = swap_resp.json()

        return {
            "quote": {
                "input_mint": source_mint,
                "output_mint": self._config.USDC_MINT,
                "in_amount": amount,
                "out_amount": int(quote.get("outAmount", 0)),
                "price_impact_pct": quote.get("priceImpactPct"),
                "slippage_bps": slippage_bps,
            },
            "swap_transaction": swap_data.get("swapTransaction"),
        }

    # ── helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def get_ltv_bps(symbol: str) -> int:
        """Return the LTV in basis points for a given crypto asset."""
        return LTV_BPS.get(symbol.upper(), DEFAULT_ALT_LTV_BPS)

    def _resolve_mint(self, symbol: str) -> Pubkey:
        """Resolve a token symbol to its mint Pubkey."""
        field = _MINT_FIELD.get(symbol.upper())
        if field is None:
            raise ValueError(f"Unknown token symbol: {symbol}")
        mint_str = getattr(self._config, field)
        return Pubkey.from_string(mint_str)
