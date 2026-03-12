package workflows

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"time"

	"github.com/smartcontractkit/chainlink-common/pkg/capabilities"
	"github.com/smartcontractkit/chainlink-common/pkg/workflows"
)

// ---------------------------------------------------------------------------
// KycPrivacyConfig
// ---------------------------------------------------------------------------
type KycPrivacyConfig struct {
	KycGateProgramID  string `toml:"kyc_gate_program_id"`
	SolanaRPCURL      string `toml:"solana_rpc_url"`
	DECOOracleAddress string `toml:"deco_oracle_address"`
	BackendWebhookURL string `toml:"backend_webhook_url"`
	AuthorityKeypair  string `toml:"authority_keypair"`
}

// ---------------------------------------------------------------------------
// Domain types
// ---------------------------------------------------------------------------

// KycApprovedEvent is the webhook payload from the backend when a user
// passes identity verification (Synaps / Sumsub / WorldID).
type KycApprovedEvent struct {
	UserID        string `json:"user_id"`
	WalletAddress string `json:"wallet_address"`
	VerifierType  string `json:"verifier_type"`  // "synaps" | "sumsub" | "worldid"
	VerificationID string `json:"verification_id"`
	CountryCode   string `json:"country_code"`
	RiskScore     int    `json:"risk_score"` // 0-100, lower = better
	Timestamp     int64  `json:"timestamp"`
}

// CreditTier classifies users for uncollateralized lending limits.
type CreditTier string

const (
	TierNone     CreditTier = "none"
	TierBasic    CreditTier = "basic"    // up to $500 uncollateralized
	TierStandard CreditTier = "standard" // up to $2,000
	TierEnhanced CreditTier = "enhanced" // up to $10,000
	TierPremium  CreditTier = "premium"  // up to $100,000 (institutional)
)

// ZKProof represents a zero-knowledge proof of KYC compliance.
type ZKProof struct {
	ProofType   string `json:"proof_type"` // "deco_zk_kyc"
	ProofData   string `json:"proof_data"` // hex-encoded proof bytes
	PublicInput string `json:"public_input"`
	Verifier    string `json:"verifier"` // on-chain verifier address
}

// KycAttestation is the on-chain record stored via gethr_kyc_gate.
type KycAttestation struct {
	WalletAddress    string     `json:"wallet_address"`
	AttestationHash  string     `json:"attestation_hash"` // SHA-256 of proof
	CreditTier       CreditTier `json:"credit_tier"`
	ExpiresAt        int64      `json:"expires_at"` // unix timestamp
	IsValid          bool       `json:"is_valid"`
	OnChainAccount   string     `json:"on_chain_account,omitempty"`
	TxSignature      string     `json:"tx_signature,omitempty"`
}

// KycResult is the response sent to the backend.
type KycResult struct {
	UserID          string         `json:"user_id"`
	WalletAddress   string         `json:"wallet_address"`
	CreditTier      CreditTier     `json:"credit_tier"`
	Attestation     KycAttestation `json:"attestation"`
	Status          string         `json:"status"` // "success" | "failed"
	Error           string         `json:"error,omitempty"`
	Timestamp       int64          `json:"timestamp"`
}

// ---------------------------------------------------------------------------
// WorkflowSpec
// ---------------------------------------------------------------------------

// KycPrivacyWorkflowSpec returns the CRE spec for KycPrivacy.
func KycPrivacyWorkflowSpec(cfg KycPrivacyConfig) workflows.WorkflowSpec {
	return workflows.WorkflowSpec{
		Name:  "gethr_kyc_privacy",
		Owner: "gethr",
		Triggers: []capabilities.TriggerConfig{
			{
				ID:   "kyc_approved_webhook",
				Type: "webhook",
				Config: map[string]interface{}{
					"path":   "/kyc/approved",
					"method": "POST",
				},
			},
		},
		Actions: []capabilities.ActionConfig{
			{
				ID:   "deco_attestation",
				Type: "deco_prove",
				Config: map[string]interface{}{
					"oracle_address": cfg.DECOOracleAddress,
				},
			},
			{
				ID:   "store_attestation",
				Type: "solana_write",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.KycGateProgramID,
					"instruction": "store_kyc_attestation",
				},
			},
		},
		Compute: []capabilities.ComputeConfig{
			{
				ID:   "process_kyc",
				Type: "wasm",
				Config: map[string]interface{}{
					"handler": "ProcessKyc",
				},
			},
		},
	}
}

// ---------------------------------------------------------------------------
// Core logic — ProcessKyc
// ---------------------------------------------------------------------------

// ProcessKyc is the compute handler triggered when a KYC approval webhook
// arrives from the backend.
//
// Flow:
// 1. Generate a DECO ZK proof that the user passed KYC without revealing PII.
// 2. Compute attestation hash and credit tier from the risk score.
// 3. Store the attestation on-chain via gethr_kyc_gate.
// 4. Report credit tier back to the backend.
func ProcessKyc(
	ctx context.Context,
	cfg KycPrivacyConfig,
	event KycApprovedEvent,
) (*KycResult, error) {

	now := time.Now().Unix()

	// ---- Step 1: Generate ZK proof of KYC via DECO ----
	proof, err := generateDECOProof(ctx, cfg, event)
	if err != nil {
		return failedKycResult(event, err, now), fmt.Errorf("DECO proof generation failed: %w", err)
	}

	// ---- Step 2: Compute credit tier ----
	tier := computeCreditTier(event.RiskScore, event.CountryCode)

	// ---- Step 3: Build attestation and store on-chain ----
	attestationHash := hashAttestation(proof, event.WalletAddress, tier)
	attestation := KycAttestation{
		WalletAddress:   event.WalletAddress,
		AttestationHash: attestationHash,
		CreditTier:      tier,
		ExpiresAt:       now + 365*24*3600, // 1 year validity
		IsValid:         true,
	}

	txSig, account, err := storeAttestationOnChain(ctx, cfg, attestation)
	if err != nil {
		return failedKycResult(event, err, now), fmt.Errorf("on-chain storage failed: %w", err)
	}
	attestation.TxSignature = txSig
	attestation.OnChainAccount = account

	// ---- Step 4: Report to backend ----
	result := &KycResult{
		UserID:        event.UserID,
		WalletAddress: event.WalletAddress,
		CreditTier:    tier,
		Attestation:   attestation,
		Status:        "success",
		Timestamp:     now,
	}

	// PRIVACY: Log credit tier and wallet separately — never together.
	// Logging them together would allow correlating on-chain identity with credit risk.
	fmt.Printf("[kyc_privacy] attestation stored for user=%s status=success\n", event.UserID)
	fmt.Printf("[kyc_privacy] credit tier assigned: %s\n", tier)

	if postErr := postKycResult(ctx, cfg.BackendWebhookURL, *result); postErr != nil {
		fmt.Printf("[kyc_privacy] webhook post failed: %v\n", postErr)
	}

	return result, nil
}

// kycMaskAddress redacts a wallet address to first4...last4.
func kycMaskAddress(addr string) string {
	if len(addr) <= 8 {
		return "***"
	}
	return addr[:4] + "..." + addr[len(addr)-4:]
}

// ---------------------------------------------------------------------------
// DECO ZK proof generation
// ---------------------------------------------------------------------------

// generateDECOProof creates a zero-knowledge proof that the user has valid
// KYC without revealing identity details. DECO (Decentralized Oracle with
// Confidentiality) enables TLS-based attestation of off-chain data.
func generateDECOProof(
	ctx context.Context,
	cfg KycPrivacyConfig,
	event KycApprovedEvent,
) (*ZKProof, error) {

	// The DECO oracle attests that:
	// 1. The user passed KYC with an approved verifier.
	// 2. The user's country is not on the OFAC sanctions list.
	// 3. The user's risk score is below the threshold.
	//
	// No PII (name, DOB, SSN) leaves the DECO enclave.
	//
	// PRIVACY: The raw verification_id is never sent to DECO. Instead we
	// send SHA256(verification_id + per_request_nonce) so the DECO oracle
	// cannot link back to the real KYC provider record.

	// Generate a per-request nonce (32 bytes).
	requestNonce := make([]byte, 32)
	if _, err := io.ReadFull(rand.Reader, requestNonce); err != nil {
		return nil, fmt.Errorf("nonce generation failed: %w", err)
	}
	requestNonceHex := hex.EncodeToString(requestNonce)

	// Hash verification_id with the nonce to break linkability.
	vidHash := sha256.Sum256([]byte(event.VerificationID + requestNonceHex))
	hashedVerificationID := hex.EncodeToString(vidHash[:])

	request := map[string]interface{}{
		"verifier_type":           event.VerifierType,
		"verification_id_hash":   hashedVerificationID, // hashed — DECO cannot link to real KYC provider
		"verification_id_nonce":  requestNonceHex,       // nonce for the backend to verify if needed
		"claims": []string{
			"kyc_passed",
			"not_sanctioned",
			"risk_acceptable",
		},
		"public_inputs": map[string]interface{}{
			"wallet_address": event.WalletAddress,
			"timestamp":      event.Timestamp,
		},
	}

	payload, err := json.Marshal(request)
	if err != nil {
		return nil, err
	}

	url := fmt.Sprintf("https://deco-oracle.chainlink.io/prove?oracle=%s", cfg.DECOOracleAddress)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url, bytes.NewReader(payload))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpClient.Do(req)
	if err != nil {
		return nil, fmt.Errorf("DECO oracle request failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return nil, fmt.Errorf("DECO oracle returned %d", resp.StatusCode)
	}

	var proof ZKProof
	if err := json.NewDecoder(resp.Body).Decode(&proof); err != nil {
		return nil, fmt.Errorf("DECO response decode error: %w", err)
	}

	return &proof, nil
}

// ---------------------------------------------------------------------------
// Credit tier computation
// ---------------------------------------------------------------------------

// computeCreditTier maps a risk score and country to a credit tier.
// Lower risk score = better tier. Certain jurisdictions are restricted.
func computeCreditTier(riskScore int, countryCode string) CreditTier {
	// Sanctioned or high-risk jurisdictions get no uncollateralized credit.
	restricted := map[string]bool{
		"KP": true, "IR": true, "SY": true, "CU": true,
		"MM": true, "BY": true, "RU": true, "VE": true,
	}
	if restricted[countryCode] {
		return TierNone
	}

	switch {
	case riskScore <= 10:
		return TierPremium  // up to $100,000 uncollateralized (institutional)
	case riskScore <= 20:
		return TierEnhanced // up to $10,000
	case riskScore <= 50:
		return TierStandard // up to $2,000
	case riskScore <= 75:
		return TierBasic    // up to $500
	default:
		return TierNone
	}
}

// ---------------------------------------------------------------------------
// Attestation hashing
// ---------------------------------------------------------------------------

// hashAttestation creates a salted SHA-256 hash of the proof, wallet,
// and tier — stored on-chain as the attestation identifier.
// A 32-byte random salt is prepended to prevent deterministic hash
// reversal (e.g., rainbow table attacks against known wallet+tier combos).
func hashAttestation(proof *ZKProof, wallet string, tier CreditTier) string {
	salt := make([]byte, 32)
	if _, err := io.ReadFull(rand.Reader, salt); err != nil {
		// Fallback: use timestamp-based entropy (should never happen).
		salt = []byte(fmt.Sprintf("%d", time.Now().UnixNano()))
	}

	h := sha256.New()
	h.Write(salt)
	h.Write([]byte(proof.ProofData))
	h.Write([]byte(wallet))
	h.Write([]byte(string(tier)))
	return hex.EncodeToString(h.Sum(nil))
}

// ---------------------------------------------------------------------------
// On-chain storage
// ---------------------------------------------------------------------------

// storeAttestationOnChain calls gethr_kyc_gate::store_kyc_attestation.
func storeAttestationOnChain(
	ctx context.Context,
	cfg KycPrivacyConfig,
	attestation KycAttestation,
) (txSig string, account string, err error) {

	ix := SolanaInstruction{
		ProgramID: cfg.KycGateProgramID,
		Method:    "store_kyc_attestation",
		Accounts: []SolanaAccountMeta{
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: true},
			{Pubkey: attestation.WalletAddress, IsSigner: false, IsWritable: false},
		},
		Data: map[string]interface{}{
			"wallet":           attestation.WalletAddress,
			"attestation_hash": attestation.AttestationHash,
			"credit_tier":      string(attestation.CreditTier),
			"expires_at":       attestation.ExpiresAt,
		},
	}

	txSig, err = submitSolanaTransaction(ctx, cfg.SolanaRPCURL, ix)
	if err != nil {
		return "", "", err
	}

	// Derive the PDA address for the attestation account.
	account = fmt.Sprintf("kyc_%s", attestation.WalletAddress[:16])
	return txSig, account, nil
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

func failedKycResult(event KycApprovedEvent, err error, ts int64) *KycResult {
	return &KycResult{
		UserID:        event.UserID,
		WalletAddress: event.WalletAddress,
		CreditTier:    TierNone,
		Status:        "failed",
		Error:         err.Error(),
		Timestamp:     ts,
	}
}

func postKycResult(ctx context.Context, webhookURL string, result KycResult) error {
	payload, err := json.Marshal(result)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(
		ctx, http.MethodPost,
		webhookURL+"/kyc/result",
		bytes.NewReader(payload),
	)
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 300 {
		return fmt.Errorf("webhook returned %d", resp.StatusCode)
	}
	return nil
}
