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
	"math"
	"net/http"
	"strings"
	"time"

	"github.com/smartcontractkit/chainlink-common/pkg/capabilities"
	"github.com/smartcontractkit/chainlink-common/pkg/workflows"
)

// httpClient is a package-level HTTP client with a 30-second timeout.
var httpClient = &http.Client{Timeout: 30 * time.Second}

// ---------------------------------------------------------------------------
// PriceMonitorConfig holds all tunables for the PriceMonitor workflow.
// ---------------------------------------------------------------------------
type PriceMonitorConfig struct {
	BackendWebhookURL    string            `toml:"backend_webhook_url"`
	PriceFeedIDs         map[string]string `toml:"price_feed_ids"`   // asset → Chainlink feed ID
	MarginCallThreshold  float64           `toml:"margin_call_threshold"`  // default 0.80
	LiquidationThreshold float64           `toml:"liquidation_threshold"` // default 0.90
	SolanaRPCURL         string            `toml:"solana_rpc_url"`
	EscrowProgramID      string            `toml:"escrow_program_id"`
	AlpacaAPIURL         string            `toml:"alpaca_api_url"`
	AlpacaAPIKey         string            `toml:"alpaca_api_key"`
	AlpacaAPISecret      string            `toml:"alpaca_api_secret"`
	WebhookHMACKey       string            `toml:"webhook_hmac_key"`
	WebhookEncryptionKey string            `toml:"webhook_encryption_key"` // 32-byte hex-encoded AES-256 key
}

// ---------------------------------------------------------------------------
// Security helpers — HMAC signing + AES-256-GCM field encryption
// ---------------------------------------------------------------------------

// signWebhookPayload computes HMAC-SHA256 over the raw JSON payload.
func signWebhookPayload(payload []byte, hmacKey string) string {
	mac := hmac.New(sha256.New, []byte(hmacKey))
	mac.Write(payload)
	return hex.EncodeToString(mac.Sum(nil))
}

// encryptField encrypts a plaintext string with AES-256-GCM.
// Returns a base64-encoded ciphertext (nonce prepended).
func encryptField(plaintext string, key []byte) (string, error) {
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

// maskAddress redacts a wallet address to first4...last4.
func maskAddress(addr string) string {
	if len(addr) <= 8 {
		return "***"
	}
	return addr[:4] + "..." + addr[len(addr)-4:]
}

// DefaultPriceMonitorConfig returns production-safe defaults.
func DefaultPriceMonitorConfig() PriceMonitorConfig {
	return PriceMonitorConfig{
		MarginCallThreshold:  0.80,
		LiquidationThreshold: 0.90,
		PriceFeedIDs: map[string]string{
			"BTC/USD": "0xf9c0172ba10dfa4d19088d94f5bf61d3b54d5bd7483a322a982e1373ee8ea31b",
			"ETH/USD": "0xca80ba6dc32e08d06f1aa886011eed1d77c77be9eb761cc10d72b7d0a2fd57a6",
			"SOL/USD": "0xfe650f0367d4a7ef9815a593ea15d36593f0643aaaf0149bb04be67ab851decd",
		},
	}
}

// ---------------------------------------------------------------------------
// Domain types
// ---------------------------------------------------------------------------

// CollateralReservation mirrors the on-chain PDA layout from gethr_escrow.
type CollateralReservation struct {
	PublicKey       string  `json:"public_key"`
	Owner           string  `json:"owner"`
	CollateralAsset string  `json:"collateral_asset"` // "BTC", "ETH", "SOL", "STOCK:AAPL", …
	CollateralQty   float64 `json:"collateral_qty"`
	BorrowedUSD     float64 `json:"borrowed_usd"`
	IsActive        bool    `json:"is_active"`
}

// PriceFeedResult is the decoded value from a Chainlink Data Feed.
type PriceFeedResult struct {
	Asset     string  `json:"asset"`
	PriceUSD  float64 `json:"price_usd"`
	Timestamp int64   `json:"timestamp"`
}

// MarginAlert is the payload pushed to the backend webhook.
// Sensitive fields (Owner, BorrowedUSD) are encrypted with AES-256-GCM
// before transmission; the cleartext fields are omitted from the JSON.
type MarginAlert struct {
	AlertType          string  `json:"alert_type"` // "margin_call" | "liquidation_required"
	ReservationKey     string  `json:"reservation_key"`
	Owner              string  `json:"-"`                          // cleartext — never serialised
	OwnerEncrypted     string  `json:"owner_encrypted,omitempty"`  // AES-256-GCM ciphertext
	CollateralAsset    string  `json:"collateral_asset"`
	CurrentLTV         float64 `json:"current_ltv"`
	CollateralValue    float64 `json:"collateral_value"`
	BorrowedUSD        float64 `json:"-"`                                  // cleartext — never serialised
	BorrowedUSDEncrypted string `json:"borrowed_usd_encrypted,omitempty"` // AES-256-GCM ciphertext
	Timestamp          int64   `json:"timestamp"`
}

// ---------------------------------------------------------------------------
// WorkflowSpec — Chainlink CRE registration
// ---------------------------------------------------------------------------

// PriceMonitorWorkflowSpec returns the CRE WorkflowSpec for PriceMonitor.
func PriceMonitorWorkflowSpec(cfg PriceMonitorConfig) workflows.WorkflowSpec {
	return workflows.WorkflowSpec{
		Name:  "gethr_price_monitor",
		Owner: "gethr",
		Triggers: []capabilities.TriggerConfig{
			{
				ID:             "cron_60s",
				Type:           "cron",
				ScheduleConfig: capabilities.CronSchedule{Every: "60s"},
			},
		},
		Actions: []capabilities.ActionConfig{
			{
				ID:   "fetch_prices",
				Type: "data_feeds_read",
				Config: map[string]interface{}{
					"feed_ids": feedIDSlice(cfg.PriceFeedIDs),
				},
			},
			{
				ID:   "read_reservations",
				Type: "solana_read",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.EscrowProgramID,
					"account":    "all_active_reservations",
				},
			},
		},
		Compute: []capabilities.ComputeConfig{
			{
				ID:   "evaluate_ltv",
				Type: "wasm",
				Config: map[string]interface{}{
					"handler": "EvaluateLTV",
				},
			},
		},
	}
}

// feedIDSlice flattens the map to a string slice for the capability config.
func feedIDSlice(m map[string]string) []string {
	out := make([]string, 0, len(m))
	for _, id := range m {
		out = append(out, id)
	}
	return out
}

// ---------------------------------------------------------------------------
// Core logic — EvaluateLTV
// ---------------------------------------------------------------------------

// EvaluateLTV is the compute handler invoked every 60 s.
// It receives price-feed results and collateral reservations, computes LTV
// for each, and emits alerts when thresholds are breached.
func EvaluateLTV(
	ctx context.Context,
	cfg PriceMonitorConfig,
	prices []PriceFeedResult,
	reservations []CollateralReservation,
) ([]MarginAlert, error) {

	// Reject stale price feeds (older than 120 seconds).
	const maxFeedAgeSec int64 = 120
	now := time.Now().Unix()
	freshPrices := make([]PriceFeedResult, 0, len(prices))
	for _, p := range prices {
		if now-p.Timestamp > maxFeedAgeSec {
			fmt.Printf("[price_monitor] stale price feed for %s (age %ds > %ds) — skipping\n",
				p.Asset, now-p.Timestamp, maxFeedAgeSec)
			continue
		}
		freshPrices = append(freshPrices, p)
	}

	priceMap := buildPriceMap(freshPrices)
	var alerts []MarginAlert

	for _, r := range reservations {
		if !r.IsActive || r.BorrowedUSD == 0 {
			continue
		}

		unitPrice, err := resolvePrice(ctx, cfg, priceMap, r.CollateralAsset)
		if err != nil {
			// Log and skip — do not halt the whole batch.
			fmt.Printf("[price_monitor] cannot resolve price for %s: %v\n", r.CollateralAsset, err)
			continue
		}

		collateralValue := r.CollateralQty * unitPrice
		if collateralValue == 0 {
			continue
		}

		ltv := r.BorrowedUSD / collateralValue

		switch {
		case ltv >= cfg.LiquidationThreshold:
			alerts = append(alerts, MarginAlert{
				AlertType:       "liquidation_required",
				ReservationKey:  r.PublicKey,
				Owner:           r.Owner,
				CollateralAsset: r.CollateralAsset,
				CurrentLTV:      roundLTV(ltv),
				CollateralValue: collateralValue,
				BorrowedUSD:     r.BorrowedUSD,
				Timestamp:       now,
			})
		case ltv >= cfg.MarginCallThreshold:
			alerts = append(alerts, MarginAlert{
				AlertType:       "margin_call",
				ReservationKey:  r.PublicKey,
				Owner:           r.Owner,
				CollateralAsset: r.CollateralAsset,
				CurrentLTV:      roundLTV(ltv),
				CollateralValue: collateralValue,
				BorrowedUSD:     r.BorrowedUSD,
				Timestamp:       now,
			})
		}
	}

	// Fan-out alerts to backend (sensitive fields encrypted, payload HMAC-signed).
	for _, a := range alerts {
		if err := postAlert(ctx, cfg, a); err != nil {
			fmt.Printf("[price_monitor] webhook post failed for %s (owner=%s): %v\n",
				a.ReservationKey, maskAddress(a.Owner), err)
		}
	}

	return alerts, nil
}

// ---------------------------------------------------------------------------
// Price resolution helpers
// ---------------------------------------------------------------------------

// buildPriceMap indexes Chainlink feed results by normalised asset key.
func buildPriceMap(prices []PriceFeedResult) map[string]float64 {
	m := make(map[string]float64, len(prices))
	for _, p := range prices {
		m[normaliseAsset(p.Asset)] = p.PriceUSD
	}
	return m
}

// normaliseAsset strips "/USD" and upper-cases: "ETH/USD" → "ETH".
func normaliseAsset(raw string) string {
	return strings.ToUpper(strings.TrimSuffix(raw, "/USD"))
}

// resolvePrice returns the USD unit price for an asset.
// Crypto assets come from the Chainlink price map.
// Stock assets (prefix "STOCK:") are fetched from Alpaca.
func resolvePrice(
	ctx context.Context,
	cfg PriceMonitorConfig,
	priceMap map[string]float64,
	asset string,
) (float64, error) {
	if strings.HasPrefix(asset, "STOCK:") {
		ticker := strings.TrimPrefix(asset, "STOCK:")
		return fetchAlpacaPrice(ctx, cfg, ticker)
	}
	p, ok := priceMap[normaliseAsset(asset)]
	if !ok {
		return 0, fmt.Errorf("no price feed for %s", asset)
	}
	return p, nil
}

// fetchAlpacaPrice queries the Alpaca Market Data API for the latest quote.
func fetchAlpacaPrice(ctx context.Context, cfg PriceMonitorConfig, ticker string) (float64, error) {
	url := fmt.Sprintf("%s/v2/stocks/%s/quotes/latest", cfg.AlpacaAPIURL, ticker)
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return 0, err
	}
	req.Header.Set("APCA-API-KEY-ID", cfg.AlpacaAPIKey)
	req.Header.Set("APCA-API-SECRET-KEY", cfg.AlpacaAPISecret)

	resp, err := httpClient.Do(req)
	if err != nil {
		return 0, fmt.Errorf("alpaca request failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		return 0, fmt.Errorf("alpaca returned %d", resp.StatusCode)
	}

	var body struct {
		Quote struct {
			AskPrice float64 `json:"ap"`
			BidPrice float64 `json:"bp"`
		} `json:"quote"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&body); err != nil {
		return 0, fmt.Errorf("alpaca decode error: %w", err)
	}
	mid := (body.Quote.AskPrice + body.Quote.BidPrice) / 2
	if mid == 0 {
		return 0, fmt.Errorf("alpaca returned zero price for %s", ticker)
	}
	return mid, nil
}

// ---------------------------------------------------------------------------
// Webhook helper
// ---------------------------------------------------------------------------

func postAlert(ctx context.Context, cfg PriceMonitorConfig, alert MarginAlert) error {
	// Encrypt sensitive fields before serialisation.
	encKey, err := hex.DecodeString(cfg.WebhookEncryptionKey)
	if err != nil {
		return fmt.Errorf("invalid webhook encryption key: %w", err)
	}

	alert.OwnerEncrypted, err = encryptField(alert.Owner, encKey)
	if err != nil {
		return fmt.Errorf("encrypt owner failed: %w", err)
	}

	alert.BorrowedUSDEncrypted, err = encryptField(
		fmt.Sprintf("%f", alert.BorrowedUSD), encKey,
	)
	if err != nil {
		return fmt.Errorf("encrypt borrowed_usd failed: %w", err)
	}

	payload, err := json.Marshal(alert)
	if err != nil {
		return err
	}

	// HMAC-SHA256 signature for webhook authentication.
	sig := signWebhookPayload(payload, cfg.WebhookHMACKey)

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, cfg.BackendWebhookURL+"/alerts", bytes.NewReader(payload))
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

// roundLTV rounds to 4 decimal places to keep payloads clean.
func roundLTV(v float64) float64 {
	return math.Round(v*10000) / 10000
}
