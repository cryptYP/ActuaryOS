use anchor_lang::prelude::*;

/// Error codes for the gUSD stablecoin program.
///
/// Each error has a human-readable message so on-chain failures are easy to debug.
#[error_code]
pub enum StablecoinError {
    // ── Authority / Access ──────────────────────────────────────────────
    #[msg("Only the config authority can perform this action")]
    Unauthorized,

    // ── Mint / Burn Guards ──────────────────────────────────────────────
    #[msg("Mint amount exceeds the per-position cap (max_mint_per_position)")]
    ExceedsMaxMint,

    #[msg("Cannot mint zero gUSD")]
    ZeroMintAmount,

    #[msg("Burn amount exceeds the outstanding minted balance")]
    BurnExceedsMinted,

    #[msg("Cannot burn zero gUSD")]
    ZeroBurnAmount,

    // ── Position Status ─────────────────────────────────────────────────
    #[msg("This mint record is not in Active status")]
    PositionNotActive,

    #[msg("This mint record has already been fully repaid")]
    AlreadyRepaid,

    // ── Collateral ──────────────────────────────────────────────────────
    #[msg("Collateral ratio is below the minimum required (min_collateral_ratio_bps)")]
    InsufficientCollateral,

    // ── Config ──────────────────────────────────────────────────────────
    #[msg("Accrual rate must be between 0 and 10000 bps (0%–100%)")]
    InvalidAccrualRate,

    #[msg("Collateral ratio must be at least 10000 bps (100%)")]
    InvalidCollateralRatio,

    // ── Pause ───────────────────────────────────────────────────────────
    #[msg("The stablecoin program is paused — no mints or burns allowed")]
    Paused,

    // ── Math ────────────────────────────────────────────────────────────
    #[msg("Arithmetic overflow during interest calculation")]
    MathOverflow,
}
