use anchor_lang::prelude::*;
use crate::errors::LendingError;
use crate::state::{CreditPosition, LendingConfig, PositionStatus, Repayment, RepaymentSource};

#[derive(Accounts)]
#[instruction(repayment_id: u64)]
pub struct Repay<'info> {
    #[account(mut)]
    pub payer: Signer<'info>,

    #[account(
        seeds = [b"lending_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, LendingConfig>,

    #[account(
        mut,
        seeds = [b"position", position.user.as_ref(), position.position_id.to_le_bytes().as_ref()],
        bump = position.bump,
    )]
    pub position: Account<'info, CreditPosition>,

    #[account(
        init,
        payer = payer,
        space = 8 + Repayment::INIT_SPACE,
        seeds = [b"repayment", position.key().as_ref(), repayment_id.to_le_bytes().as_ref()],
        bump,
    )]
    pub repayment: Account<'info, Repayment>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<Repay>,
    repayment_id: u64,
    amount: u64,
    source: RepaymentSource,
) -> Result<()> {
    require!(amount > 0, LendingError::ZeroAmount);

    let position = &ctx.accounts.position;
    require!(
        position.status == PositionStatus::Active
            || position.status == PositionStatus::PartiallyRepaid,
        LendingError::InvalidStatus
    );
    require!(
        amount <= position.outstanding_amount,
        LendingError::RepaymentExceedsOutstanding
    );

    let outstanding_before = position.outstanding_amount;
    let outstanding_after = outstanding_before
        .checked_sub(amount)
        .ok_or(LendingError::Overflow)?;

    // Create repayment record
    let repayment = &mut ctx.accounts.repayment;
    repayment.position = ctx.accounts.position.key();
    repayment.repayment_id = repayment_id;
    repayment.amount = amount;
    repayment.source = source;
    repayment.outstanding_before = outstanding_before;
    repayment.outstanding_after = outstanding_after;
    repayment.timestamp = Clock::get()?.unix_timestamp;
    repayment.bump = ctx.bumps.repayment;

    // Update position
    let position = &mut ctx.accounts.position;
    position.outstanding_amount = outstanding_after;
    position.total_repayments = position.total_repayments.checked_add(1).ok_or(error!(LendingError::Overflow))?;
    position.updated_at = Clock::get()?.unix_timestamp;

    if outstanding_after == 0 {
        position.status = PositionStatus::Repaid;
    } else {
        position.status = PositionStatus::PartiallyRepaid;
    }

    Ok(())
}
