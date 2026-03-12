use anchor_lang::prelude::*;
use anchor_spl::token::{self, Token, TokenAccount, Transfer};
use crate::errors::EscrowError;
use crate::state::{CollateralReservation, EscrowConfig, ReservationStatus};

#[derive(Accounts)]
pub struct LiquidateCollateral<'info> {
    pub authority: Signer<'info>,

    #[account(
        seeds = [b"escrow_config"],
        bump = config.bump,
        constraint = config.authority == authority.key() @ EscrowError::Unauthorized,
    )]
    pub config: Account<'info, EscrowConfig>,

    #[account(
        mut,
        seeds = [b"reservation", reservation.user.as_ref(), reservation.auth_id.to_le_bytes().as_ref()],
        bump = reservation.bump,
    )]
    pub reservation: Account<'info, CollateralReservation>,

    #[account(
        mut,
        constraint = vault.mint == reservation.asset_mint,
    )]
    pub vault: Account<'info, TokenAccount>,

    /// CHECK: PDA authority for the vault
    #[account(
        seeds = [b"vault_authority"],
        bump,
    )]
    pub vault_authority: UncheckedAccount<'info>,

    #[account(
        mut,
        constraint = treasury_token_account.owner == config.treasury,
        constraint = treasury_token_account.mint == reservation.asset_mint,
    )]
    pub treasury_token_account: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
}

pub fn handler(ctx: Context<LiquidateCollateral>, current_value_usd: u64) -> Result<()> {
    let reservation = &ctx.accounts.reservation;

    // Liquidation applies to Active or Settled reservations (settled = backing a loan)
    require!(
        reservation.status == ReservationStatus::Active
            || reservation.status == ReservationStatus::Settled,
        EscrowError::InvalidStatus
    );

    // Check if LTV exceeds liquidation threshold (90%)
    // LTV = (loan_value / collateral_value) * 10000
    // If current collateral value has dropped, effective LTV rises
    // We check: current_value < original_value * (ltv_bps / liquidation_ltv_bps)
    // Simplified: is the position underwater enough to liquidate?
    let liquidation_threshold = ctx.accounts.config.liquidation_ltv_bps as u128;
    let effective_ltv = if current_value_usd > 0 {
        (reservation.value_usd as u128)
            .checked_mul(reservation.ltv_bps as u128)
            .ok_or(error!(EscrowError::Overflow))?
            .checked_div(current_value_usd as u128)
            .ok_or(error!(EscrowError::Overflow))?
    } else {
        10000_u128 // 100% LTV if value is zero
    };

    require!(
        effective_ltv > liquidation_threshold,
        EscrowError::NotLiquidatable
    );

    // Transfer tokens to treasury
    let seeds = &[b"vault_authority".as_ref(), &[ctx.bumps.vault_authority]];
    let signer_seeds = &[&seeds[..]];

    let cpi_accounts = Transfer {
        from: ctx.accounts.vault.to_account_info(),
        to: ctx.accounts.treasury_token_account.to_account_info(),
        authority: ctx.accounts.vault_authority.to_account_info(),
    };
    let cpi_ctx = CpiContext::new_with_signer(
        ctx.accounts.token_program.to_account_info(),
        cpi_accounts,
        signer_seeds,
    );
    token::transfer(cpi_ctx, reservation.quantity)?;

    // Update reservation
    let reservation = &mut ctx.accounts.reservation;
    reservation.status = ReservationStatus::Liquidated;
    reservation.updated_at = Clock::get()?.unix_timestamp;

    Ok(())
}
