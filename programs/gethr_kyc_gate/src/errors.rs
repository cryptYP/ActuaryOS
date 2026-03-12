use anchor_lang::prelude::*;

#[error_code]
pub enum KycError {
    #[msg("Unauthorized: signer is not the authority")]
    Unauthorized,
    #[msg("Invalid KYC level")]
    InvalidKycLevel,
    #[msg("Attestation has expired")]
    AttestationExpired,
    #[msg("Attestation already revoked")]
    AlreadyRevoked,
    #[msg("Invalid validity period")]
    InvalidValidityDays,
    #[msg("Arithmetic overflow")]
    Overflow,
}
