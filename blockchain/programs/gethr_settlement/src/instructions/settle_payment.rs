use anchor_lang::prelude::*;
use anchor_spl::token::{self, Mint, Token, TokenAccount, Transfer};
use crate::errors::SettlementError;
use crate::state::{SettlementConfig, SettlementRecord, SettlementStatus};

#[derive(Accounts)]
#[instruction(auth_id: u64)]
pub struct SettlePayment<'info> {
    #[account(mut)]
    pub user: Signer<'info>,

    #[account(
        mut,
        seeds = [b"settlement_config"],
        bump = config.bump,
    )]
    pub config: Account<'info, SettlementConfig>,

    #[account(
        init,
        payer = user,
        space = 8 + SettlementRecord::INIT_SPACE,
        seeds = [b"settlement", auth_id.to_le_bytes().as_ref()],
        bump,
    )]
    pub record: Account<'info, SettlementRecord>,

    /// Source asset mint (could be any SPL token pre-swap, or USDC post-swap)
    pub source_asset_mint: Account<'info, Mint>,

    /// User's USDC token account (post-swap USDC ready for settlement)
    #[account(
        mut,
        constraint = user_usdc.owner == user.key(),
        constraint = user_usdc.mint == config.usdc_mint,
    )]
    pub user_usdc: Account<'info, TokenAccount>,

    /// CHECK: Merchant wallet
    pub merchant: UncheckedAccount<'info>,

    /// Merchant's USDC token account
    #[account(
        mut,
        constraint = merchant_usdc.owner == merchant.key(),
        constraint = merchant_usdc.mint == config.usdc_mint,
    )]
    pub merchant_usdc: Account<'info, TokenAccount>,

    /// Treasury's USDC token account for fees
    #[account(
        mut,
        constraint = treasury_usdc.owner == config.treasury,
        constraint = treasury_usdc.mint == config.usdc_mint,
    )]
    pub treasury_usdc: Account<'info, TokenAccount>,

    pub token_program: Program<'info, Token>,
    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<SettlePayment>,
    auth_id: u64,
    total_usd: u64,
    cash_portion: u64,
    crypto_portion: u64,
) -> Result<()> {
    require!(total_usd > 0, SettlementError::ZeroAmount);
    require!(
        cash_portion
            .checked_add(crypto_portion)
            .ok_or(SettlementError::Overflow)?
            == total_usd,
        SettlementError::PortionMismatch
    );

    let fee_bps = ctx.accounts.config.fee_bps as u64;
    let fee_amount = total_usd
        .checked_mul(fee_bps)
        .ok_or(SettlementError::Overflow)?
        .checked_div(10_000)
        .ok_or(SettlementError::FeeError)?;
    let merchant_amount = total_usd
        .checked_sub(fee_amount)
        .ok_or(SettlementError::Overflow)?;

    require!(
        ctx.accounts.user_usdc.amount >= total_usd,
        SettlementError::InsufficientBalance
    );

    // Transfer merchant portion
    let merchant_cpi = Transfer {
        from: ctx.accounts.user_usdc.to_account_info(),
        to: ctx.accounts.merchant_usdc.to_account_info(),
        authority: ctx.accounts.user.to_account_info(),
    };
    token::transfer(
        CpiContext::new(ctx.accounts.token_program.to_account_info(), merchant_cpi),
        merchant_amount,
    )?;

    // Transfer fee to treasury
    if fee_amount > 0 {
        let fee_cpi = Transfer {
            from: ctx.accounts.user_usdc.to_account_info(),
            to: ctx.accounts.treasury_usdc.to_account_info(),
            authority: ctx.accounts.user.to_account_info(),
        };
        token::transfer(
            CpiContext::new(ctx.accounts.token_program.to_account_info(), fee_cpi),
            fee_amount,
        )?;
    }

    // Create settlement record
    let record = &mut ctx.accounts.record;
    record.auth_id = auth_id;
    record.user = ctx.accounts.user.key();
    record.merchant = ctx.accounts.merchant.key();
    record.total_usd = total_usd;
    record.cash_portion = cash_portion;
    record.crypto_portion = crypto_portion;
    record.fee_amount = fee_amount;
    record.merchant_amount = merchant_amount;
    record.source_asset_mint = ctx.accounts.source_asset_mint.key();
    record.status = SettlementStatus::Completed;
    record.created_at = Clock::get()?.unix_timestamp;
    record.updated_at = Clock::get()?.unix_timestamp;
    record.bump = ctx.bumps.record;

    let config = &mut ctx.accounts.config;
    config.total_settlements = config.total_settlements.checked_add(1).ok_or(error!(SettlementError::Overflow))?;

    Ok(())
}
