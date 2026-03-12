use anchor_lang::prelude::*;

#[error_code]
pub enum EscrowError {
    #[msg("Unauthorized: signer is not the authority")]
    Unauthorized,
    #[msg("Duplicate reservation: auth_id already used")]
    DuplicateReservation,
    #[msg("Invalid status for this operation")]
    InvalidStatus,
    #[msg("Insufficient token balance")]
    InsufficientBalance,
    #[msg("LTV exceeds maximum allowed (90%)")]
    LtvExceedsMax,
    #[msg("Amount must be greater than zero")]
    ZeroAmount,
    #[msg("Collateral is not liquidatable (LTV <= 90%)")]
    NotLiquidatable,
    #[msg("Collateral has already been released")]
    AlreadyReleased,
    #[msg("Price feed is stale")]
    StalePriceFeed,
    #[msg("Arithmetic overflow")]
    Overflow,
}
