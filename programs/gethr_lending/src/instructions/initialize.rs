use anchor_lang::prelude::*;
use crate::state::LendingConfig;

#[derive(Accounts)]
pub struct Initialize<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,

    #[account(
        init,
        payer = authority,
        space = 8 + LendingConfig::INIT_SPACE,
        seeds = [b"lending_config"],
        bump,
    )]
    pub config: Account<'info, LendingConfig>,

    /// CHECK: Escrow program ID for CPI
    pub escrow_program: UncheckedAccount<'info>,

    pub usdc_mint: Account<'info, anchor_spl::token::Mint>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<Initialize>,
    default_due_days: u16,
    interest_rate_bps: u16,
    max_position_usd: u64,
) -> Result<()> {
    let config = &mut ctx.accounts.config;
    config.authority = ctx.accounts.authority.key();
    config.escrow_program = ctx.accounts.escrow_program.key();
    config.usdc_mint = ctx.accounts.usdc_mint.key();
    config.default_due_days = default_due_days;
    config.interest_rate_bps = interest_rate_bps;
    config.max_position_usd = max_position_usd;
    config.total_positions = 0;
    config.bump = ctx.bumps.config;
    Ok(())
}
