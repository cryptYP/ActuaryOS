use anchor_lang::prelude::*;
use crate::state::KycConfig;

#[derive(Accounts)]
pub struct Initialize<'info> {
    #[account(mut)]
    pub authority: Signer<'info>,

    #[account(
        init,
        payer = authority,
        space = 8 + KycConfig::INIT_SPACE,
        seeds = [b"kyc_config"],
        bump,
    )]
    pub config: Account<'info, KycConfig>,

    /// CHECK: Chainlink privacy oracle address
    pub chainlink_privacy_oracle: UncheckedAccount<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(ctx: Context<Initialize>) -> Result<()> {
    let config = &mut ctx.accounts.config;
    config.authority = ctx.accounts.authority.key();
    config.chainlink_privacy_oracle = ctx.accounts.chainlink_privacy_oracle.key();
    config.total_attestations = 0;
    config.bump = ctx.bumps.config;
    Ok(())
}
