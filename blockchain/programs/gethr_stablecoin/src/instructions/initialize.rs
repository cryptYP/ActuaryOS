use anchor_lang::prelude::*;
use anchor_spl::token::{Mint, Token};

use crate::errors::StablecoinError;
use crate::state::StablecoinConfig;

// ============================================================================
// Initialize — sets up the StablecoinConfig singleton and creates the gUSD mint.
//
// Called once by the protocol deployer.  All numeric params are intentionally
// exposed so vibe-coders can tune them at deploy time.
// ============================================================================

#[derive(Accounts)]
pub struct Initialize<'info> {
    /// The wallet paying for account creation — becomes the config authority.
    #[account(mut)]
    pub authority: Signer<'info>,

    /// Singleton config PDA.
    #[account(
        init,
        payer = authority,
        space = 8 + StablecoinConfig::INIT_SPACE,
        seeds = [b"stablecoin_config"],
        bump,
    )]
    pub config: Account<'info, StablecoinConfig>,

    /// The gUSD SPL Token mint — created here with 6 decimals (USDC-style).
    /// Mint authority is the config PDA so only this program can mint/burn.
    #[account(
        init,
        payer = authority,
        mint::decimals = 6,
        mint::authority = config,
        seeds = [b"gusd_mint"],
        bump,
    )]
    pub gusd_mint: Account<'info, Mint>,

    /// Treasury token account that will receive protocol fees.
    /// CHECK: validated by the authority at deploy time; stored in config.
    pub treasury: UncheckedAccount<'info>,

    pub token_program: Program<'info, Token>,
    pub system_program: Program<'info, System>,
    pub rent: Sysvar<'info, Rent>,
}

/// Arguments for `initialize`.
#[derive(AnchorSerialize, AnchorDeserialize)]
pub struct InitializeArgs {
    /// Annual interest rate in bps (e.g. 500 = 5%).
    pub accrual_rate_bps: u16,
    /// Minimum collateral ratio in bps (e.g. 12000 = 120%).
    pub min_collateral_ratio_bps: u16,
    /// Max gUSD (lamports) mintable per position.
    pub max_mint_per_position: u64,
}

pub fn handler(ctx: Context<Initialize>, args: InitializeArgs) -> Result<()> {
    // ── Validate inputs ─────────────────────────────────────────────────
    require!(
        args.accrual_rate_bps <= 10_000,
        StablecoinError::InvalidAccrualRate
    );
    require!(
        args.min_collateral_ratio_bps >= 10_000,
        StablecoinError::InvalidCollateralRatio
    );

    // ── Populate config ─────────────────────────────────────────────────
    let config = &mut ctx.accounts.config;
    config.authority = ctx.accounts.authority.key();
    config.gusd_mint = ctx.accounts.gusd_mint.key();
    config.treasury = ctx.accounts.treasury.key();
    config.accrual_rate_bps = args.accrual_rate_bps;
    config.min_collateral_ratio_bps = args.min_collateral_ratio_bps;
    config.max_mint_per_position = args.max_mint_per_position;
    config.total_minted = 0;
    config.total_burned = 0;
    config.paused = false;
    config.bump = ctx.bumps.config;

    msg!(
        "gUSD initialized — rate {}bps, min collateral {}bps, max/pos {}",
        args.accrual_rate_bps,
        args.min_collateral_ratio_bps,
        args.max_mint_per_position,
    );

    Ok(())
}
