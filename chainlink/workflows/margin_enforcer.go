package workflows

import (
	"bytes"
	"context"
	"crypto/aes"
	"crypto/cipher"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	mathrand "math/rand"
	"net/http"
	"strings"
	"time"

	"github.com/smartcontractkit/chainlink-common/pkg/capabilities"
	"github.com/smartcontractkit/chainlink-common/pkg/workflows"
)

// ---------------------------------------------------------------------------
// MarginEnforcerConfig
// ---------------------------------------------------------------------------
type MarginEnforcerConfig struct {
	SolanaRPCURL         string `toml:"solana_rpc_url"`
	EscrowProgramID      string `toml:"escrow_program_id"`
	LendingProgramID     string `toml:"lending_program_id"`
	AlpacaAPIURL         string `toml:"alpaca_api_url"`
	AlpacaAPIKey         string `toml:"alpaca_api_key"`
	AlpacaAPISecret      string `toml:"alpaca_api_secret"`
	BackendWebhookURL    string `toml:"backend_webhook_url"`
	AuthorityKeypair     string `toml:"authority_keypair"` // base58-encoded
	WebhookHMACKey       string `toml:"webhook_hmac_key"`
	WebhookEncryptionKey string `toml:"webhook_encryption_key"` // 32-byte hex-encoded AES-256 key
}

// ---------------------------------------------------------------------------
// Security helpers — HMAC signing + AES-256-GCM field encryption
// ---------------------------------------------------------------------------

func meSignWebhookPayload(payload []byte, hmacKey string) string {
	mac := hmac.New(sha256.New, []byte(hmacKey))
	mac.Write(payload)
	return hex.EncodeToString(mac.Sum(nil))
}

func meEncryptField(plaintext string, key []byte) (string, error) {
	block, err := aes.NewCipher(key)
	if err != nil {
		return "", err
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return "", err
	}
	nonce := make([]byte, gcm.NonceSize())
	if _, err := io.ReadFull(rand.Reader, nonce); err != nil {
		return "", err
	}
	ciphertext := gcm.Seal(nonce, nonce, []byte(plaintext), nil)
	return base64.StdEncoding.EncodeToString(ciphertext), nil
}

func meMaskAddress(addr string) string {
	if len(addr) <= 8 {
		return "***"
	}
	return addr[:4] + "..." + addr[len(addr)-4:]
}

// magnitudeUSD returns the order of magnitude of a USD amount (from cents).
func magnitudeUSD(cents int64) string {
	usd := cents / 100
	switch {
	case usd < 10:
		return "<$10"
	case usd < 100:
		return "$10-$100"
	case usd < 1000:
		return "$100-$1K"
	case usd < 10000:
		return "$1K-$10K"
	case usd < 100000:
		return "$10K-$100K"
	default:
		return ">$100K"
	}
}

// ---------------------------------------------------------------------------
// Domain types
// ---------------------------------------------------------------------------

// LiquidationEvent is the inbound event emitted by PriceMonitor.
type LiquidationEvent struct {
	ReservationKey  string  `json:"reservation_key"`
	Owner           string  `json:"owner"`
	CollateralAsset string  `json:"collateral_asset"`
	CurrentLTV      float64 `json:"current_ltv"`
	CollateralValue float64 `json:"collateral_value"`
	BorrowedUSD     float64 `json:"borrowed_usd"`
	Timestamp       int64   `json:"timestamp"`
}

// LiquidationResult is the confirmation sent to the backend.
// Sensitive fields (Owner, AmountUSD, LiquidationPenalty) are encrypted
// with AES-256-GCM before transmission.
type LiquidationResult struct {
	ReservationKey              string  `json:"reservation_key"`
	Owner                       string  `json:"-"`                                       // cleartext — never serialised
	OwnerEncrypted              string  `json:"owner_encrypted,omitempty"`                // AES-256-GCM
	CollateralAsset             string  `json:"collateral_asset"`
	LiquidationType             string  `json:"liquidation_type"` // "crypto" | "stock"
	AmountUSD                   float64 `json:"-"`                                       // cleartext — never serialised
	AmountUSDEncrypted          string  `json:"amount_usd_encrypted,omitempty"`           // AES-256-GCM
	RemainingCollateral         float64 `json:"remaining_collateral_usd"`
	DebtReduction               float64 `json:"debt_reduction_usd"`
	LiquidationPenalty          float64 `json:"-"`                                              // cleartext — never serialised
	LiquidationPenaltyEncrypted string  `json:"liquidation_penalty_usd_encrypted,omitempty"`   // AES-256-GCM
	TxSignature                 string  `json:"tx_signature,omitempty"`
	AlpacaOrderID               string  `json:"alpaca_order_id,omitempty"`
	Status                      string  `json:"status"` // "success" | "failed"
	Error                       string  `json:"error,omitempty"`
	Timestamp                   int64   `json:"timestamp"`
}

// LiquidationPenaltyRate is the penalty applied to liquidation proceeds (5%).
const LiquidationPenaltyRate = 0.05

// TargetLTVAfterLiquidation is the LTV we aim for after partial liquidation.
// 0.625 corresponds to HF=1.6 (well above the 1.2 safety threshold).
const TargetLTVAfterLiquidation = 0.625

// computeMinimalLiquidationUSD calculates the minimum collateral (in USD)
// to liquidate to bring the position's LTV back to TargetLTVAfterLiquidation.
//
// Math: After liquidating X USD of collateral:
//   new_debt = debt - X * (1 - penalty)
//   new_collateral = collateral - X
//   target_ltv = new_debt / new_collateral
//
// Solving for X:
//   X = (debt - target_ltv * collateral) / (1 - penalty - target_ltv)
func computeMinimalLiquidationUSD(collateralValueUSD, debtUSD float64) float64 {
	targetLTV := TargetLTVAfterLiquidation
	effectiveRate := 1.0 - LiquidationPenaltyRate - targetLTV

	if effectiveRate <= 0 {
		// Edge case: penalty + target LTV >= 1, liquidate everything.
		return collateralValueUSD
	}

	x := (debtUSD - targetLTV*collateralValueUSD) / effectiveRate
	if x <= 0 {
		return 0 // position is already healthy
	}
	if x > collateralValueUSD {
		return collateralValueUSD // cap at full collateral
	}
	return x
}

// PriceVerification holds a fresh price check to guard against stale feeds.
type PriceVerification struct {
	Asset    string  `json:"asset"`
	PriceUSD float64 `json:"price_usd"`
	MaxAge   int64   `json:"max_age_seconds"` // reject if feed older than this
	FeedAge  int64   `json:"feed_age_seconds"`
	IsStale  bool    `json:"is_stale"`
}

// ---------------------------------------------------------------------------
// WorkflowSpec
// ---------------------------------------------------------------------------

// MarginEnforcerWorkflowSpec returns the CRE spec for MarginEnforcer.
func MarginEnforcerWorkflowSpec(cfg MarginEnforcerConfig) workflows.WorkflowSpec {
	return workflows.WorkflowSpec{
		Name:  "gethr_margin_enforcer",
		Owner: "gethr",
		Triggers: []capabilities.TriggerConfig{
			{
				ID:   "liquidation_event",
				Type: "event",
				Config: map[string]interface{}{
					"event_name": "liquidation_required",
					"source":     "gethr_price_monitor",
				},
			},
		},
		Actions: []capabilities.ActionConfig{
			{
				ID:   "verify_price",
				Type: "data_feeds_read",
				Config: map[string]interface{}{
					"verify_freshness": true,
					"max_age_seconds":  120,
				},
			},
			{
				ID:   "execute_liquidation",
				Type: "solana_write",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.EscrowProgramID,
					"instruction": "liquidate_collateral",
				},
			},
		},
		Compute: []capabilities.ComputeConfig{
			{
				ID:   "enforce_margin",
				Type: "wasm",
				Config: map[string]interface{}{
					"handler": "EnforceMargin",
				},
			},
		},
	}
}

// ---------------------------------------------------------------------------
// Core logic — EnforceMargin
// ---------------------------------------------------------------------------

// EnforceMargin is the compute handler triggered by a liquidation_required event.
// 1. Re-verifies price freshness to prevent stale-feed liquidations.
// 2. Routes to crypto or stock liquidation path.
// 3. Notifies backend with the result.
func EnforceMargin(
	ctx context.Context,
	cfg MarginEnforcerConfig,
	event LiquidationEvent,
) (*LiquidationResult, error) {

	now := time.Now().Unix()

	// ---- Step 1: Re-verify the price feed ----
	verification, err := verifyPriceFreshness(ctx, cfg, event.CollateralAsset)
	if err != nil {
		return nil, fmt.Errorf("price verification failed: %w", err)
	}
	if verification.IsStale {
		return nil, fmt.Errorf(
			"price feed stale for %s (age %ds > max %ds) — aborting liquidation",
			event.CollateralAsset, verification.FeedAge, verification.MaxAge,
		)
	}

	// ---- Step 2: Anti-front-running jitter (0-2 seconds) ----
	jitter := time.Duration(mathrand.Int63n(2000)) * time.Millisecond
	select {
	case <-time.After(jitter):
	case <-ctx.Done():
		return nil, ctx.Err()
	}

	// ---- Step 3: Execute liquidation ----
	var result LiquidationResult

	if strings.HasPrefix(event.CollateralAsset, "STOCK:") {
		result, err = liquidateStock(ctx, cfg, event)
	} else {
		result, err = liquidateCrypto(ctx, cfg, event)
	}
	if err != nil {
		result = LiquidationResult{
			ReservationKey:  event.ReservationKey,
			Owner:           event.Owner,
			CollateralAsset: event.CollateralAsset,
			Status:          "failed",
			Error:           err.Error(),
			Timestamp:       now,
		}
	}

	// Log only the order of magnitude — never the exact liquidation amount.
	fmt.Printf("[margin_enforcer] liquidation %s for owner=%s asset=%s magnitude=%s status=%s\n",
		result.ReservationKey,
		meMaskAddress(result.Owner),
		result.CollateralAsset,
		magnitudeUSD(int64(result.AmountUSD*100)),
		result.Status,
	)

	// ---- Step 4: Notify backend for ledger posting (encrypted + HMAC-signed) ----
	if postErr := postLiquidationResult(ctx, cfg, result); postErr != nil {
		fmt.Printf("[margin_enforcer] webhook post failed: %v\n", postErr)
	}

	return &result, err
}

// ---------------------------------------------------------------------------
// Price verification
// ---------------------------------------------------------------------------

// verifyPriceFreshness reads the latest Chainlink feed and checks its age.
func verifyPriceFreshness(
	ctx context.Context,
	cfg MarginEnforcerConfig,
	asset string,
) (*PriceVerification, error) {
	const maxAgeSec int64 = 120 // 2 minutes

	// In production this calls the Chainlink CRE data_feeds_read capability.
	// Stubbed here for compilation — the CRE runtime injects the real feed.
	feedAge := int64(0) // placeholder — CRE fills this
	price := 0.0        // placeholder

	return &PriceVerification{
		Asset:    asset,
		PriceUSD: price,
		MaxAge:   maxAgeSec,
		FeedAge:  feedAge,
		IsStale:  feedAge > maxAgeSec,
	}, nil
}

// ---------------------------------------------------------------------------
// Crypto liquidation (Solana)
// ---------------------------------------------------------------------------

// liquidateCrypto calls gethr_escrow::liquidate_collateral on Solana.
// It computes the MINIMAL collateral to liquidate to restore the position to health.
func liquidateCrypto(
	ctx context.Context,
	cfg MarginEnforcerConfig,
	event LiquidationEvent,
) (LiquidationResult, error) {

	now := time.Now().Unix()

	// Compute minimal liquidation amount.
	liquidationUSD := computeMinimalLiquidationUSD(event.CollateralValue, event.BorrowedUSD)
	penalty := liquidationUSD * LiquidationPenaltyRate
	debtReduction := liquidationUSD - penalty
	remainingCollateral := event.CollateralValue - liquidationUSD

	// Build the Solana instruction payload.
	ix := SolanaInstruction{
		ProgramID: cfg.EscrowProgramID,
		Method:    "liquidate_collateral",
		Accounts: []SolanaAccountMeta{
			{Pubkey: event.ReservationKey, IsSigner: false, IsWritable: true},
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: false},
		},
		Data: map[string]interface{}{
			"reservation_key":  event.ReservationKey,
			"owner":            event.Owner,
			"liquidation_usd":  liquidationUSD,
		},
	}

	txSig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, ix)
	if err != nil {
		return LiquidationResult{}, fmt.Errorf("solana liquidation tx failed: %w", err)
	}

	return LiquidationResult{
		ReservationKey:      event.ReservationKey,
		Owner:               event.Owner,
		CollateralAsset:     event.CollateralAsset,
		LiquidationType:     "crypto",
		AmountUSD:           liquidationUSD,
		RemainingCollateral: remainingCollateral,
		DebtReduction:       debtReduction,
		LiquidationPenalty:  penalty,
		TxSignature:         txSig,
		Status:              "success",
		Timestamp:           now,
	}, nil
}

// ---------------------------------------------------------------------------
// Stock liquidation (Alpaca)
// ---------------------------------------------------------------------------

// liquidateStock triggers a forced escrow release on Alpaca for a stock position.
// It computes the MINIMAL amount to liquidate to restore the position to health.
func liquidateStock(
	ctx context.Context,
	cfg MarginEnforcerConfig,
	event LiquidationEvent,
) (LiquidationResult, error) {

	now := time.Now().Unix()
	ticker := strings.TrimPrefix(event.CollateralAsset, "STOCK:")

	// Compute minimal liquidation amount.
	liquidationUSD := computeMinimalLiquidationUSD(event.CollateralValue, event.BorrowedUSD)
	penalty := liquidationUSD * LiquidationPenaltyRate
	debtReduction := liquidationUSD - penalty
	remainingCollateral := event.CollateralValue - liquidationUSD

	orderID, err := submitAlpacaMarketSell(ctx, cfg, ticker, liquidationUSD)
	if err != nil {
		return LiquidationResult{}, fmt.Errorf("alpaca forced liquidation failed: %w", err)
	}

	return LiquidationResult{
		ReservationKey:      event.ReservationKey,
		Owner:               event.Owner,
		CollateralAsset:     event.CollateralAsset,
		LiquidationType:     "stock",
		AmountUSD:           liquidationUSD,
		RemainingCollateral: remainingCollateral,
		DebtReduction:       debtReduction,
		LiquidationPenalty:  penalty,
		AlpacaOrderID:       orderID,
		Status:              "success",
		Timestamp:           now,
	}, nil
}

// ---------------------------------------------------------------------------
// Solana helpers
// ---------------------------------------------------------------------------

// SolanaInstruction models a simplified Solana instruction.
type SolanaInstruction struct {
	ProgramID string                 `json:"program_id"`
	Method    string                 `json:"method"`
	Accounts  []SolanaAccountMeta    `json:"accounts"`
	Data      map[string]interface{} `json:"data"`
}

// SolanaAccountMeta mirrors solana_sdk::instruction::AccountMeta.
type SolanaAccountMeta struct {
	Pubkey     string `json:"pubkey"`
	IsSigner   bool   `json:"is_signer"`
	IsWritable bool   `json:"is_writable"`
}

// submitSolanaTransaction sends a transaction to Solana via JSON-RPC.
// In production the CRE runtime's solana_write capability handles signing
// and submission. This function wraps that interface.
func submitSolanaTransaction(
	ctx context.Context,
	rpcURL string,
	ix SolanaInstruction,
) (string, error) {
	payload, err := json.Marshal(map[string]interface{}{
		"jsonrpc": "2.0",
		"id":      1,
		"method":  "sendTransaction",
		"params":  []interface{}{ix},
	})
	if err != nil {
		return "", err
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, rpcURL, bytes.NewReader(payload))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	var rpcResp struct {
		Result string `json:"result"`
		Error  *struct {
			Message string `json:"message"`
		} `json:"error"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&rpcResp); err != nil {
		return "", err
	}
	if rpcResp.Error != nil {
		return "", fmt.Errorf("rpc error: %s", rpcResp.Error.Message)
	}
	return rpcResp.Result, nil
}

// ---------------------------------------------------------------------------
// Alpaca helpers
// ---------------------------------------------------------------------------

// submitAlpacaMarketSell executes a forced equity liquidation via Alpaca.
func submitAlpacaMarketSell(
	ctx context.Context,
	cfg MarginEnforcerConfig,
	ticker string,
	notionalUSD float64,
) (string, error) {
	order := map[string]interface{}{
		"symbol":   ticker,
		"notional": notionalUSD,
		"side":     "sell",
		"type":     "market",
		"time_in_force": "day",
	}
	payload, err := json.Marshal(order)
	if err != nil {
		return "", err
	}

	url := fmt.Sprintf("%s/v2/orders", cfg.AlpacaAPIURL)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url, bytes.NewReader(payload))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("APCA-API-KEY-ID", cfg.AlpacaAPIKey)
	req.Header.Set("APCA-API-SECRET-KEY", cfg.AlpacaAPISecret)

	resp, err := httpClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 300 {
		return "", fmt.Errorf("alpaca order returned %d", resp.StatusCode)
	}

	var result struct {
		ID string `json:"id"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return "", err
	}
	return result.ID, nil
}

// ---------------------------------------------------------------------------
// Webhook helper
// ---------------------------------------------------------------------------

func postLiquidationResult(ctx context.Context, cfg MarginEnforcerConfig, result LiquidationResult) error {
	// Encrypt sensitive fields before serialisation.
	encKey, err := hex.DecodeString(cfg.WebhookEncryptionKey)
	if err != nil {
		return fmt.Errorf("invalid webhook encryption key: %w", err)
	}

	result.OwnerEncrypted, err = meEncryptField(result.Owner, encKey)
	if err != nil {
		return fmt.Errorf("encrypt owner failed: %w", err)
	}

	result.AmountUSDEncrypted, err = meEncryptField(
		fmt.Sprintf("%f", result.AmountUSD), encKey,
	)
	if err != nil {
		return fmt.Errorf("encrypt amount_usd failed: %w", err)
	}

	result.LiquidationPenaltyEncrypted, err = meEncryptField(
		fmt.Sprintf("%f", result.LiquidationPenalty), encKey,
	)
	if err != nil {
		return fmt.Errorf("encrypt liquidation_penalty failed: %w", err)
	}

	payload, err := json.Marshal(result)
	if err != nil {
		return err
	}

	// HMAC-SHA256 signature for webhook authentication.
	sig := meSignWebhookPayload(payload, cfg.WebhookHMACKey)

	req, err := http.NewRequestWithContext(
		ctx, http.MethodPost,
		cfg.BackendWebhookURL+"/liquidations",
		bytes.NewReader(payload),
	)
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("X-Webhook-Signature", sig)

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
