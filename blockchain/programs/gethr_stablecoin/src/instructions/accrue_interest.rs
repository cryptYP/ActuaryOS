use anchor_lang::prelude::*;

use crate::errors::StablecoinError;
use crate::state::{MintRecord, MintStatus, StablecoinConfig};

// ============================================================================
// AccrueInterest — calculates time-weighted interest on a position's gUSD.
//
// Formula (simple interest per call):
//   interest = principal * annual_rate_bps / 10_000 * seconds_elapsed / SECONDS_PER_YEAR
//
// Anyone can call this (it's a permissionless crank) — it only updates the
// MintRecord.interest_accrued field.  The actual collection happens at burn.
// ============================================================================

/// Seconds in a 365-day year.
const SECONDS_PER_YEAR: u64 = 365 * 24 * 60 * 60;

#[derive(Accounts)]
pub struct AccrueInterest<'info> {
    /// Config — read-only, we just need the accrual rate.
    #[account(
        seeds = [b"stablecoin_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, StablecoinConfig>,

    /// The MintRecord to accrue interest on.
    #[account(
        mut,
        seeds = [b"mint_record", mint_record.position.as_ref()],
        bump = mint_record.bump,
    )]
    pub mint_record: Account<'info, MintRecord>,
}

pub fn handler(ctx: Context<AccrueInterest>) -> Result<()> {
    let config = &ctx.accounts.config;
    let record = &mut ctx.accounts.mint_record;

    // Only accrue on active positions.
    require!(
        record.status == MintStatus::Active,
        StablecoinError::PositionNotActive
    );

    let now = Clock::get()?.unix_timestamp;
    let elapsed = now.saturating_sub(record.last_accrual_ts);

    // Nothing to do if no time has passed.
    if elapsed <= 0 {
        return Ok(());
    }

    let elapsed_u64 = elapsed as u64;

    // interest = principal * rate_bps * elapsed_seconds / (10_000 * SECONDS_PER_YEAR)
    //
    // We do the multiplication in u128 to avoid overflow on large principals.
    let numerator = (record.amount_minted as u128)
        .checked_mul(config.accrual_rate_bps as u128)
        .ok_or(StablecoinError::MathOverflow)?
        .checked_mul(elapsed_u64 as u128)
        .ok_or(StablecoinError::MathOverflow)?;

    let denominator = 10_000u128
        .checked_mul(SECONDS_PER_YEAR as u128)
        .ok_or(StablecoinError::MathOverflow)?;

    let interest = (numerator / denominator) as u64;

    record.interest_accrued = record
        .interest_accrued
        .checked_add(interest)
        .ok_or(StablecoinError::MathOverflow)?;

    record.last_accrual_ts = now;

    msg!(
        "Accrued {} gUSD interest on position {} (total accrued: {})",
        interest,
        record.position,
        record.interest_accrued,
    );

    Ok(())
}
