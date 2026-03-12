use anchor_lang::prelude::*;
use anchor_spl::token::{self, Token, TokenAccount, Transfer};
use crate::errors::EscrowError;
use crate::state::{CollateralReservation, EscrowConfig, ReservationStatus};

#[derive(Accounts)]
pub struct ReleaseCollateral<'info> {
    #[account(mut)]
    pub user: Signer<'info>,

    #[account(
        seeds = [b"escrow_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, EscrowConfig>,

    #[account(
        mut,
        seeds = [b"reservation", user.key().as_ref(), reservation.auth_id.to_le_bytes().as_ref()],
        bump = reservation.bump,
        constraint = reservation.user == user.key() @ EscrowError::Unauthorized,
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
        constraint = user_token_account.owner == user.key(),
        constraint = user_token_account.mint == reservation.asset_mint,
    )]
    pub user_token_account: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
}

pub fn handler(ctx: Context<ReleaseCollateral>) -> Result<()> {
    let reservation = &ctx.accounts.reservation;

    // Allow release of Active reservations (user cancels before lending)
    // or Settled reservations (lending position fully repaid, authority triggers release)
    require!(
        reservation.status == ReservationStatus::Active
            || reservation.status == ReservationStatus::Settled,
        EscrowError::AlreadyReleased
    );

    // Transfer tokens back to user via PDA signer
    let seeds = &[b"vault_authority".as_ref(), &[ctx.bumps.vault_authority]];
    let signer_seeds = &[&seeds[..]];

    let cpi_accounts = Transfer {
        from: ctx.accounts.vault.to_account_info(),
        to: ctx.accounts.user_token_account.to_account_info(),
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
    reservation.status = ReservationStatus::Released;
    reservation.updated_at = Clock::get()?.unix_timestamp;

    Ok(())
}
