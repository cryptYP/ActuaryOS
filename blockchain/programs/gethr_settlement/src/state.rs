use anchor_lang::prelude::*;

#[account]
#[derive(InitSpace)]
pub struct SettlementConfig {
    pub authority: Pubkey,
    pub treasury: Pubkey,
    pub usdc_mint: Pubkey,
    pub fee_bps: u16,               // 150 = 1.5%
    pub jupiter_program: Pubkey,
    pub total_settlements: u64,
    pub bump: u8,
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum SettlementStatus {
    Completed,
    Reversed,
}

#[account]
#[derive(InitSpace)]
pub struct SettlementRecord {
    pub auth_id: u64,
    pub user: Pubkey,
    pub merchant: Pubkey,
    pub total_usd: u64,             // 6 decimals
    pub cash_portion: u64,
    pub crypto_portion: u64,
    pub fee_amount: u64,
    pub merchant_amount: u64,       // total - fee
    pub source_asset_mint: Pubkey,
    pub status: SettlementStatus,
    pub created_at: i64,
    pub updated_at: i64,
    pub bump: u8,
}
