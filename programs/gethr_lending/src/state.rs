use anchor_lang::prelude::*;

#[account]
#[derive(InitSpace)]
pub struct LendingConfig {
    pub authority: Pubkey,
    pub escrow_program: Pubkey,
    pub usdc_mint: Pubkey,
    pub default_due_days: u16,       // 30
    pub interest_rate_bps: u16,      // 0 for MVP
    pub max_position_usd: u64,      // 5_000_000 = $50k (6 decimals)
    pub total_positions: u64,
    pub bump: u8,
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum PositionStatus {
    Active,
    PartiallyRepaid,
    Repaid,
    Defaulted,
    WrittenOff,
    Reversed,
}

#[account]
#[derive(InitSpace)]
pub struct CreditPosition {
    pub user: Pubkey,
    pub position_id: u64,
    pub auth_id: u64,
    pub original_amount: u64,       // 6 decimals (micro-USD)
    pub outstanding_amount: u64,
    pub collateral_value: u64,
    pub ltv_bps: u16,
    pub status: PositionStatus,
    pub created_at: i64,
    pub due_at: i64,
    pub updated_at: i64,
    pub total_repayments: u64,
    pub bump: u8,
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum RepaymentSource {
    Cash,
    Crypto,
    Card,
    AutoLiquidation,
}

#[account]
#[derive(InitSpace)]
pub struct Repayment {
    pub position: Pubkey,
    pub repayment_id: u64,
    pub amount: u64,
    pub source: RepaymentSource,
    pub outstanding_before: u64,
    pub outstanding_after: u64,
    pub timestamp: i64,
    pub bump: u8,
}
