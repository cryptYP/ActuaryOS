use anchor_lang::prelude::*;
use crate::state::EscrowConfig;

#[derive(Accounts)]
pub struct Initialize<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,

    #[account(
        init,
        payer = authority,
        space = 8 + EscrowConfig::INIT_SPACE,
        seeds = [b"escrow_config"],
        bump,
    )]
    pub config: Account<'info, EscrowConfig>,

    /// CHECK: Treasury wallet to receive liquidated collateral
    pub treasury: UncheckedAccount<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<Initialize>,
    margin_call_ltv_bps: u16,
    liquidation_ltv_bps: u16,
    max_ltv_bps: u16,
) -> Result<()> {
    let config = &mut ctx.accounts.config;
    config.authority = ctx.accounts.authority.key();
    config.treasury = ctx.accounts.treasury.key();
    config.margin_call_ltv_bps = margin_call_ltv_bps;
    config.liquidation_ltv_bps = liquidation_ltv_bps;
    config.max_ltv_bps = max_ltv_bps;
    config.total_reservations = 0;
    config.bump = ctx.bumps.config;
    Ok(())
}
