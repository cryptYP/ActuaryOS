use anchor_lang::prelude::*;
use anchor_spl::token::Mint;
use crate::state::SettlementConfig;

#[derive(Accounts)]
pub struct Initialize<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,

    #[account(
        init,
        payer = authority,
        space = 8 + SettlementConfig::INIT_SPACE,
        seeds = [b"settlement_config"],
        bump,
    )]
    pub config: Account<'info, SettlementConfig>,

    /// CHECK: Treasury wallet for fee collection
    pub treasury: UncheckedAccount<'info>,

    pub usdc_mint: Account<'info, Mint>,

    /// CHECK: Jupiter aggregator program ID
    pub jupiter_program: UncheckedAccount<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(ctx: Context<Initialize>, fee_bps: u16) -> Result<()> {
    let config = &mut ctx.accounts.config;
    config.authority = ctx.accounts.authority.key();
    config.treasury = ctx.accounts.treasury.key();
    config.usdc_mint = ctx.accounts.usdc_mint.key();
    config.fee_bps = fee_bps;
    config.jupiter_program = ctx.accounts.jupiter_program.key();
    config.total_settlements = 0;
    config.bump = ctx.bumps.config;
    Ok(())
}
