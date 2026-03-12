use anchor_lang::prelude::*;

use crate::errors::StablecoinError;
use crate::state::StablecoinConfig;

// ============================================================================
// UpdateConfig — authority-only instruction to change runtime parameters.
//
// Every field is Optional so you can update just the ones you care about.
// This is the "vibe-coder knob panel" — tweak rates, caps, or pause the
// system without redeploying.
// ============================================================================

#[derive(Accounts)]
pub struct UpdateConfig<'info> {
    /// Must be the current config authority.
    pub authority: Signer<'info>,

    #[account(
        mut,
        seeds = [b"stablecoin_config"],
        bump = config.bump,
        has_one = authority @ StablecoinError::Unauthorized,
    )]
    pub config: Account<'info, StablecoinConfig>,
}

/// All fields are optional — only provided fields are updated.
#[derive(AnchorSerialize, AnchorDeserialize)]
pub struct UpdateConfigArgs {
    /// New annual interest rate in bps (0–10000).
    pub accrual_rate_bps: Option<u16>,
    /// New minimum collateral ratio in bps (>= 10000).
    pub min_collateral_ratio_bps: Option<u16>,
    /// New max gUSD per position (lamports).
    pub max_mint_per_position: Option<u64>,
    /// Toggle emergency pause.
    pub paused: Option<bool>,
    /// Transfer authority to a new wallet.
    pub new_authority: Option<Pubkey>,
    /// Update treasury address.
    pub new_treasury: Option<Pubkey>,
}

pub fn handler(ctx: Context<UpdateConfig>, args: UpdateConfigArgs) -> Result<()> {
    let config = &mut ctx.accounts.config;

    if let Some(rate) = args.accrual_rate_bps {
        require!(rate <= 10_000, StablecoinError::InvalidAccrualRate);
        config.accrual_rate_bps = rate;
        msg!("Updated accrual_rate_bps → {}", rate);
    }

    if let Some(ratio) = args.min_collateral_ratio_bps {
        require!(ratio >= 10_000, StablecoinError::InvalidCollateralRatio);
        config.min_collateral_ratio_bps = ratio;
        msg!("Updated min_collateral_ratio_bps → {}", ratio);
    }

    if let Some(max) = args.max_mint_per_position {
        config.max_mint_per_position = max;
        msg!("Updated max_mint_per_position → {}", max);
    }

    if let Some(paused) = args.paused {
        config.paused = paused;
        msg!("Updated paused → {}", paused);
    }

    if let Some(new_auth) = args.new_authority {
        config.authority = new_auth;
        msg!("Authority transferred to {}", new_auth);
    }

    if let Some(new_treasury) = args.new_treasury {
        config.treasury = new_treasury;
        msg!("Treasury updated to {}", new_treasury);
    }

    Ok(())
}
