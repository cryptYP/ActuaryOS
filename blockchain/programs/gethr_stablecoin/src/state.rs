use anchor_lang::prelude::*;

// ============================================================================
// StablecoinConfig — singleton PDA seeded [b"stablecoin_config"]
//
// Holds all tuneable parameters for gUSD.  Every numeric value is designed
// to be updated at runtime via `update_config` so vibe-coders can experiment
// without redeploying the program.
// ============================================================================
#[account]
#[derive(InitSpace)]
pub struct StablecoinConfig {
    /// The wallet that can mint/burn gUSD and update config.
    pub authority: Pubkey,

    /// SPL Token mint address for gUSD.
    pub gusd_mint: Pubkey,

    /// Treasury token account — collects protocol fees.
    pub treasury: Pubkey,

    /// Annual interest rate in basis points.
    /// Example: 500 = 5.00% APR.
    /// MODULAR: change this value to adjust the protocol yield.
    pub accrual_rate_bps: u16,

    /// Minimum collateral ratio in basis points.
    /// Example: 12000 = 120% — the position must be at least 120% collateralised.
    /// MODULAR: raise for safety, lower for capital efficiency.
    pub min_collateral_ratio_bps: u16,

    /// Maximum gUSD that can be minted against a single lending position (in
    /// the smallest gUSD unit, i.e. 6-decimal lamports).
    /// MODULAR: set per risk appetite.
    pub max_mint_per_position: u64,

    /// Running total of gUSD ever minted (in lamports).
    pub total_minted: u64,

    /// Running total of gUSD ever burned (in lamports).
    pub total_burned: u64,

    /// Emergency kill-switch.  When `true` no mints or burns are processed.
    pub paused: bool,

    /// PDA bump — stored so we never have to recompute it.
    pub bump: u8,
}

// ============================================================================
// MintRecord — per-position PDA seeded [b"mint_record", position_pda]
//
// Tracks how much gUSD was minted against a specific gethr_lending position,
// how much interest has accrued, and whether the record is still active.
// ============================================================================
#[account]
#[derive(InitSpace)]
pub struct MintRecord {
    /// The lending-program position PDA this record is linked to.
    pub position: Pubkey,

    /// The user (borrower) who owns the position.
    pub user: Pubkey,

    /// Total gUSD minted against this position (lamports, 6 decimals).
    pub amount_minted: u64,

    /// Accumulated interest in gUSD-lamports.
    /// Updated every time `accrue_interest` is called.
    pub interest_accrued: u64,

    /// Unix timestamp of the last interest accrual.
    pub last_accrual_ts: i64,

    /// Current lifecycle status of this mint record.
    pub status: MintStatus,

    /// PDA bump.
    pub bump: u8,
}

// ============================================================================
// MintStatus enum — tracks the lifecycle of a mint record.
// ============================================================================
#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum MintStatus {
    /// gUSD is outstanding; interest is accruing.
    Active,
    /// The user fully repaid principal + interest; gUSD has been burned.
    Repaid,
    /// The position was liquidated; gUSD may have been partially burned.
    Liquidated,
}

impl Default for MintStatus {
    fn default() -> Self {
        MintStatus::Active
    }
}
