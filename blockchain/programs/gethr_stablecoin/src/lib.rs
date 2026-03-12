use anchor_lang::prelude::*;

pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;

// Program ID — replace with your actual deployed program ID.
declare_id!("GUSDxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx");

/// gethr Stablecoin Program — mints and manages gUSD.
///
/// gUSD is an interest-backed stablecoin:
///   1. Users escrow collateral via gethr_escrow
///   2. gethr issues an uncollateralized LTV loan via gethr_lending
///   3. gUSD is minted 1:1 with the loan amount
///   4. Interest accrues over time (configurable rate)
///   5. User repays → gUSD is burned → collateral released
///   6. gUSD maintains $1 peg because every unit is backed by overcollateralised positions
#[program]
pub mod gethr_stablecoin {
    use super::*;

    /// One-time setup: create the StablecoinConfig PDA and the gUSD SPL mint.
    pub fn initialize(ctx: Context<Initialize>, args: InitializeArgs) -> Result<()> {
        instructions::initialize::handler(ctx, args)
    }

    /// Mint gUSD 1:1 against a verified lending position.
    /// Authority-only — called by the gethr backend after position validation.
    pub fn mint_gusd(ctx: Context<MintGusd>, amount: u64) -> Result<()> {
        instructions::mint_gusd::handler(ctx, amount)
    }

    /// Burn gUSD on repayment.  Reduces the MintRecord and marks it Repaid
    /// when the full principal is returned.
    pub fn burn_gusd(ctx: Context<BurnGusd>, amount: u64) -> Result<()> {
        instructions::burn_gusd::handler(ctx, amount)
    }

    /// Permissionless crank — anyone can call this to accrue interest on a
    /// position.  Interest is time-weighted using the config's accrual_rate_bps.
    pub fn accrue_interest(ctx: Context<AccrueInterest>) -> Result<()> {
        instructions::accrue_interest::handler(ctx)
    }

    /// Authority-only — update runtime config parameters (rate, ratio, cap,
    /// pause state, authority, treasury).
    pub fn update_config(ctx: Context<UpdateConfig>, args: UpdateConfigArgs) -> Result<()> {
        instructions::update_config::handler(ctx, args)
    }
}
