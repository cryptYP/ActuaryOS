use anchor_lang::prelude::*;

#[account]
#[derive(InitSpace)]
pub struct EscrowConfig {
    pub authority: Pubkey,
    pub treasury: Pubkey,
    pub margin_call_ltv_bps: u16,   // e.g. 8000 = 80%
    pub liquidation_ltv_bps: u16,   // e.g. 9000 = 90%
    pub max_ltv_bps: u16,           // e.g. 9000 = 90%
    pub total_reservations: u64,
    pub bump: u8,
}

#[derive(AnchorSerialize, AnchorDeserialize, Clone, Copy, PartialEq, Eq, InitSpace)]
pub enum ReservationStatus {
    Active,
    Released,
    Settled,
    Liquidated,
}

#[account]
#[derive(InitSpace)]
pub struct CollateralReservation {
    pub user: Pubkey,
    pub auth_id: u64,
    pub asset_mint: Pubkey,
    pub quantity: u64,
    pub value_usd: u64,            // 6 decimals (micro-USD)
    pub ltv_bps: u16,
    pub status: ReservationStatus,
    pub credit_position_id: u64,   // 0 if not settled
    pub created_at: i64,
    pub updated_at: i64,
    pub bump: u8,
    pub vault_bump: u8,
}
