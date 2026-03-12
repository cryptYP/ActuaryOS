use anchor_lang::prelude::*;
use crate::errors::LendingError;
use crate::state::{CreditPosition, LendingConfig, PositionStatus};

#[derive(Accounts)]
#[instruction(position_id: u64)]
pub struct CreatePosition<'info> {
    #[account(mut)]
    pub user: Signer<'info>,

    #[account(
        mut,
        seeds = [b"lending_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, LendingConfig>,

    #[account(
        init,
        payer = user,
        space = 8 + CreditPosition::INIT_SPACE,
        seeds = [b"position", user.key().as_ref(), position_id.to_le_bytes().as_ref()],
        bump,
    )]
    pub position: Account<'info, CreditPosition>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<CreatePosition>,
    position_id: u64,
    auth_id: u64,
    amount: u64,
    collateral_value: u64,
    ltv_bps: u16,
) -> Result<()> {
    require!(amount > 0, LendingError::ZeroAmount);
    require!(
        amount <= ctx.accounts.config.max_position_usd,
        LendingError::ExceedsMaxPosition
    );

    let clock = Clock::get()?;
    let due_days = ctx.accounts.config.default_due_days as i64;
    let due_at = clock
        .unix_timestamp
        .checked_add(due_days.checked_mul(86400).ok_or(LendingError::Overflow)?)
        .ok_or(LendingError::Overflow)?;

    let position = &mut ctx.accounts.position;
    position.user = ctx.accounts.user.key();
    position.position_id = position_id;
    position.auth_id = auth_id;
    position.original_amount = amount;
    position.outstanding_amount = amount;
    position.collateral_value = collateral_value;
    position.ltv_bps = ltv_bps;
    position.status = PositionStatus::Active;
    position.created_at = clock.unix_timestamp;
    position.due_at = due_at;
    position.updated_at = clock.unix_timestamp;
    position.total_repayments = 0;
    position.bump = ctx.bumps.position;

    let config = &mut ctx.accounts.config;
    config.total_positions = config.total_positions.checked_add(1).ok_or(error!(LendingError::Overflow))?;

    Ok(())
}
