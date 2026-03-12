use anchor_lang::prelude::*;

#[error_code]
pub enum SettlementError {
    #[msg("Unauthorized: signer is not the authority")]
    Unauthorized,
    #[msg("Invalid status for this operation")]
    InvalidStatus,
    #[msg("Amount must be greater than zero")]
    ZeroAmount,
    #[msg("Cash + crypto portions must equal total")]
    PortionMismatch,
    #[msg("Insufficient USDC balance for settlement")]
    InsufficientBalance,
    #[msg("Arithmetic overflow")]
    Overflow,
    #[msg("Settlement already reversed")]
    AlreadyReversed,
    #[msg("Fee calculation error")]
    FeeError,
}
