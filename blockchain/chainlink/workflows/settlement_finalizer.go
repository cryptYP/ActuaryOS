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
	"net/http"
	"time"

	"github.com/smartcontractkit/chainlink-common/pkg/capabilities"
	"github.com/smartcontractkit/chainlink-common/pkg/workflows"
)

// ---------------------------------------------------------------------------
// SettlementFinalizerConfig
// ---------------------------------------------------------------------------
type SettlementFinalizerConfig struct {
	SolanaRPCURL        string `toml:"solana_rpc_url"`
	SettlementProgramID string `toml:"settlement_program_id"`
	JupiterProgramID    string `toml:"jupiter_program_id"`
	CCIPRouterAddress   string `toml:"ccip_router_address"`
	BackendWebhookURL   string `toml:"backend_webhook_url"`
	AuthorityKeypair    string `toml:"authority_keypair"`
	USDCMint            string `toml:"usdc_mint"`
	MerchantWallet      string `toml:"merchant_wallet"`
	WebhookHMACKey       string `toml:"webhook_hmac_key"`
	WebhookEncryptionKey string `toml:"webhook_encryption_key"` // 32-byte hex-encoded AES-256 key

	// Wormhole CCTP bridge (primary cross-chain path for Solana)
	WormholeCoreAddress     string `toml:"wormhole_core_address"`
	WormholeTokenBridge     string `toml:"wormhole_token_bridge"`
	WormholeCCTPAddress     string `toml:"wormhole_cctp_address"`
	CircleCCTPDomain        int    `toml:"circle_cctp_domain"`         // 5 for Solana
	CircleTokenMessenger    string `toml:"circle_token_messenger"`
	CircleMessageTransmitter string `toml:"circle_message_transmitter"`
}

// ---------------------------------------------------------------------------
// Security helpers — HMAC signing + AES-256-GCM field encryption
// ---------------------------------------------------------------------------

func sfSignWebhookPayload(payload []byte, hmacKey string) string {
	mac := hmac.New(sha256.New, []byte(hmacKey))
	mac.Write(payload)
	return hex.EncodeToString(mac.Sum(nil))
}

func sfEncryptField(plaintext string, key []byte) (string, error) {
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

func sfMaskAddress(addr string) string {
	if len(addr) <= 8 {
		return "***"
	}
	return addr[:4] + "..." + addr[len(addr)-4:]
}

// BridgeMethod indicates which cross-chain bridge was used.
type BridgeMethod string

const (
	BridgeWormholeCCTP BridgeMethod = "wormhole_cctp"
	BridgeCCIP         BridgeMethod = "ccip"
)

// Wormhole chain IDs (different from EVM chain IDs).
var wormholeChainIDs = map[string]uint16{
	"ethereum":  2,
	"polygon":   5,
	"avalanche": 6,
	"bsc":       4,
	"arbitrum":  23,
	"optimism":  24,
	"base":      30,
	"solana":    1,
}

// Circle CCTP domain IDs for destination chains.
var circleCCTPDomains = map[string]uint32{
	"ethereum":  0,
	"avalanche": 1,
	"arbitrum":  3,
	"optimism":  2,
	"base":      6,
	"polygon":   7,
	"solana":    5,
}

// ---------------------------------------------------------------------------
// Domain types
// ---------------------------------------------------------------------------

// SettlementPath enumerates the three settlement rails.
type SettlementPath string

const (
	PathCryptoSwap    SettlementPath = "crypto_swap"    // non-USDC → Jupiter → USDC → merchant
	PathCryptoDirect  SettlementPath = "crypto_direct"  // USDC → direct transfer → merchant
	PathCrossChain    SettlementPath = "cross_chain"     // CCIP bridge → destination chain
)

// ClearingEvent is the inbound webhook payload from the gethr backend
// when a card transaction clears and settlement is due.
type ClearingEvent struct {
	SettlementID     string         `json:"settlement_id"`
	ReservationKey   string         `json:"reservation_key"`
	Owner            string         `json:"owner"`
	Path             SettlementPath `json:"path"`
	SourceAsset      string         `json:"source_asset"`       // e.g. "SOL", "USDC"
	AmountUSD        float64        `json:"amount_usd"`
	MerchantWallet   string         `json:"merchant_wallet"`
	DestinationChain string         `json:"destination_chain,omitempty"` // for cross-chain
}

// SettlementConfirmation is sent back to the backend.
// MerchantWallet and AmountUSDC are encrypted with AES-256-GCM before transmission.
// NOTE: WormholeSequence is intentionally sent in the clear — Wormhole sequence
// numbers are publicly observable on-chain and bridge transparency is expected.
type SettlementConfirmation struct {
	SettlementID              string         `json:"settlement_id"`
	Path                      SettlementPath `json:"path"`
	Status                    string         `json:"status"` // "confirmed" | "failed"
	TxSignatures              []string       `json:"tx_signatures"`
	CCIPMessageID             string         `json:"ccip_message_id,omitempty"`
	WormholeSequence          uint64         `json:"wormhole_sequence,omitempty"` // public — bridge transparency expected
	BridgeMethod              BridgeMethod   `json:"bridge_method,omitempty"`
	AmountUSDC                float64        `json:"-"`                                        // cleartext — never serialised
	AmountUSDCEncrypted       string         `json:"amount_usdc_encrypted,omitempty"`           // AES-256-GCM
	MerchantWallet            string         `json:"-"`                                        // cleartext — never serialised
	MerchantWalletEncrypted   string         `json:"merchant_wallet_encrypted,omitempty"`      // AES-256-GCM
	DestinationChain          string         `json:"destination_chain,omitempty"`
	FeeUSD                    float64        `json:"fee_usd"`
	Error                     string         `json:"error,omitempty"`
	Timestamp                 int64          `json:"timestamp"`
}

// ---------------------------------------------------------------------------
// WorkflowSpec
// ---------------------------------------------------------------------------

// SettlementFinalizerWorkflowSpec returns the CRE spec for SettlementFinalizer.
func SettlementFinalizerWorkflowSpec(cfg SettlementFinalizerConfig) workflows.WorkflowSpec {
	return workflows.WorkflowSpec{
		Name:  "gethr_settlement_finalizer",
		Owner: "gethr",
		Triggers: []capabilities.TriggerConfig{
			{
				ID:   "clearing_webhook",
				Type: "webhook",
				Config: map[string]interface{}{
					"path":   "/settlement/clear",
					"method": "POST",
				},
			},
		},
		Actions: []capabilities.ActionConfig{
			{
				ID:   "jupiter_swap",
				Type: "solana_write",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.JupiterProgramID,
					"instruction": "route_swap",
				},
			},
			{
				ID:   "direct_transfer",
				Type: "solana_write",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.SettlementProgramID,
					"instruction": "transfer_usdc",
				},
			},
			{
				ID:   "wormhole_cctp_bridge",
				Type: "solana_write",
				Config: map[string]interface{}{
					"rpc_url":    cfg.SolanaRPCURL,
					"program_id": cfg.WormholeCCTPAddress,
					"instruction": "transfer_tokens_with_payload",
				},
			},
			{
				ID:   "ccip_bridge_fallback",
				Type: "ccip_send",
				Config: map[string]interface{}{
					"router":  cfg.CCIPRouterAddress,
					"enabled": cfg.CCIPRouterAddress != "",
				},
			},
		},
		Compute: []capabilities.ComputeConfig{
			{
				ID:   "finalize_settlement",
				Type: "wasm",
				Config: map[string]interface{}{
					"handler": "FinalizeSettlement",
				},
			},
		},
	}
}

// ---------------------------------------------------------------------------
// Core logic — FinalizeSettlement
// ---------------------------------------------------------------------------

// FinalizeSettlement routes the clearing event to the correct settlement path.
func FinalizeSettlement(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (*SettlementConfirmation, error) {

	var confirmation SettlementConfirmation
	var err error

	switch event.Path {
	case PathCryptoSwap:
		confirmation, err = settleCryptoSwap(ctx, cfg, event)
	case PathCryptoDirect:
		confirmation, err = settleCryptoDirect(ctx, cfg, event)
	case PathCrossChain:
		confirmation, err = settleCrossChain(ctx, cfg, event)
	default:
		return nil, fmt.Errorf("unknown settlement path: %s", event.Path)
	}

	if err != nil {
		confirmation = SettlementConfirmation{
			SettlementID: event.SettlementID,
			Path:         event.Path,
			Status:       "failed",
			Error:        err.Error(),
			Timestamp:    time.Now().Unix(),
		}
	}

	// Attach merchant wallet and destination chain for encrypted transmission.
	confirmation.MerchantWallet = event.MerchantWallet
	confirmation.DestinationChain = event.DestinationChain

	// Log with redacted merchant wallet (first 4 + last 4 chars only).
	fmt.Printf("[settlement_finalizer] settlement=%s path=%s merchant=%s status=%s\n",
		confirmation.SettlementID,
		confirmation.Path,
		sfMaskAddress(event.MerchantWallet),
		confirmation.Status,
	)

	// Confirm to backend regardless of success/failure (encrypted + HMAC-signed).
	if postErr := postSettlementConfirmation(ctx, cfg, confirmation); postErr != nil {
		fmt.Printf("[settlement_finalizer] webhook failed: %v\n", postErr)
	}

	return &confirmation, err
}

// ---------------------------------------------------------------------------
// Path A: Crypto (non-USDC) — Jupiter Swap → USDC → Merchant
// ---------------------------------------------------------------------------

func settleCryptoSwap(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (SettlementConfirmation, error) {

	now := time.Now().Unix()
	var sigs []string

	// Step 1: Swap source asset → USDC via Jupiter aggregator.
	swapIx := SolanaInstruction{
		ProgramID: cfg.JupiterProgramID,
		Method:    "route_swap",
		Accounts: []SolanaAccountMeta{
			{Pubkey: event.ReservationKey, IsSigner: false, IsWritable: true},
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: false},
		},
		Data: map[string]interface{}{
			"input_mint":   event.SourceAsset,
			"output_mint":  cfg.USDCMint,
			"amount":       event.AmountUSD, // amount computed off-chain
			"slippage_bps": 50,              // 0.5%
		},
	}
	swapSig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, swapIx)
	if err != nil {
		return SettlementConfirmation{}, fmt.Errorf("jupiter swap failed: %w", err)
	}
	sigs = append(sigs, swapSig)

	// Step 2: Transfer swapped USDC to merchant wallet.
	transferIx := SolanaInstruction{
		ProgramID: cfg.SettlementProgramID,
		Method:    "transfer_usdc",
		Accounts: []SolanaAccountMeta{
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: true},
			{Pubkey: event.MerchantWallet, IsSigner: false, IsWritable: true},
		},
		Data: map[string]interface{}{
			"amount":        event.AmountUSD,
			"settlement_id": event.SettlementID,
		},
	}
	transferSig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, transferIx)
	if err != nil {
		return SettlementConfirmation{}, fmt.Errorf("merchant transfer failed: %w", err)
	}
	sigs = append(sigs, transferSig)

	fee := event.AmountUSD * 0.015 // 1.5% gethr fee
	return SettlementConfirmation{
		SettlementID: event.SettlementID,
		Path:         PathCryptoSwap,
		Status:       "confirmed",
		TxSignatures: sigs,
		AmountUSDC:   event.AmountUSD - fee,
		FeeUSD:       fee,
		Timestamp:    now,
	}, nil
}

// ---------------------------------------------------------------------------
// Path B: Crypto (USDC) — Direct Transfer → Merchant
// ---------------------------------------------------------------------------

func settleCryptoDirect(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (SettlementConfirmation, error) {

	now := time.Now().Unix()

	transferIx := SolanaInstruction{
		ProgramID: cfg.SettlementProgramID,
		Method:    "transfer_usdc",
		Accounts: []SolanaAccountMeta{
			{Pubkey: event.ReservationKey, IsSigner: false, IsWritable: true},
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: true},
			{Pubkey: event.MerchantWallet, IsSigner: false, IsWritable: true},
		},
		Data: map[string]interface{}{
			"amount":        event.AmountUSD,
			"settlement_id": event.SettlementID,
		},
	}
	sig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, transferIx)
	if err != nil {
		return SettlementConfirmation{}, fmt.Errorf("direct USDC transfer failed: %w", err)
	}

	fee := event.AmountUSD * 0.015
	return SettlementConfirmation{
		SettlementID: event.SettlementID,
		Path:         PathCryptoDirect,
		Status:       "confirmed",
		TxSignatures: []string{sig},
		AmountUSDC:   event.AmountUSD - fee,
		FeeUSD:       fee,
		Timestamp:    now,
	}, nil
}

// ---------------------------------------------------------------------------
// Path C: Cross-Chain — Wormhole CCTP (primary) / CCIP (fallback)
// ---------------------------------------------------------------------------

func settleCrossChain(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (SettlementConfirmation, error) {

	now := time.Now().Unix()
	fee := event.AmountUSD * 0.015

	// Step 1: If source asset is not USDC, swap to USDC first via Jupiter.
	var sigs []string
	if event.SourceAsset != "" && event.SourceAsset != "USDC" {
		swapIx := SolanaInstruction{
			ProgramID: cfg.JupiterProgramID,
			Method:    "route_swap",
			Accounts: []SolanaAccountMeta{
				{Pubkey: event.ReservationKey, IsSigner: false, IsWritable: true},
				{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: false},
			},
			Data: map[string]interface{}{
				"input_mint":   event.SourceAsset,
				"output_mint":  cfg.USDCMint,
				"amount":       event.AmountUSD,
				"slippage_bps": 50,
			},
		}
		swapSig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, swapIx)
		if err != nil {
			return SettlementConfirmation{}, fmt.Errorf("pre-bridge Jupiter swap failed: %w", err)
		}
		sigs = append(sigs, swapSig)
	}

	// Step 2: Attempt Wormhole CCTP (Circle's native USDC burn/mint via Wormhole).
	// This is the primary path since CCIP does not yet support Solana natively.
	wormholeResult, wormholeErr := bridgeViaWormholeCCTP(ctx, cfg, event)
	if wormholeErr == nil {
		sigs = append(sigs, wormholeResult.TxSignature)
		return SettlementConfirmation{
			SettlementID:     event.SettlementID,
			Path:             PathCrossChain,
			Status:           "confirmed",
			TxSignatures:     sigs,
			WormholeSequence: wormholeResult.Sequence,
			BridgeMethod:     BridgeWormholeCCTP,
			AmountUSDC:       event.AmountUSD - fee,
			FeeUSD:           fee,
			Timestamp:        now,
		}, nil
	}

	fmt.Printf("[settlement_finalizer] wormhole CCTP failed, trying CCIP fallback: %v\n", wormholeErr)

	// Step 3: Fallback to CCIP if a router is configured (for when Chainlink ships Solana CCIP).
	if cfg.CCIPRouterAddress != "" {
		ccipResult, ccipErr := bridgeViaCCIPFallback(ctx, cfg, event)
		if ccipErr == nil {
			return SettlementConfirmation{
				SettlementID:  event.SettlementID,
				Path:          PathCrossChain,
				Status:        "confirmed",
				TxSignatures:  sigs,
				CCIPMessageID: ccipResult.MessageID,
				BridgeMethod:  BridgeCCIP,
				AmountUSDC:    event.AmountUSD - fee,
				FeeUSD:        fee,
				Timestamp:     now,
			}, nil
		}
		fmt.Printf("[settlement_finalizer] CCIP fallback also failed: %v\n", ccipErr)
		return SettlementConfirmation{}, fmt.Errorf(
			"cross-chain bridge failed: wormhole: %v, ccip: %v", wormholeErr, ccipErr,
		)
	}

	return SettlementConfirmation{}, fmt.Errorf("cross-chain bridge failed (wormhole): %w", wormholeErr)
}

// ---------------------------------------------------------------------------
// Wormhole CCTP bridge (primary cross-chain path for Solana → EVM)
// ---------------------------------------------------------------------------

// WormholeCCTPResult holds the result of a Wormhole CCTP transfer.
type WormholeCCTPResult struct {
	TxSignature string `json:"tx_signature"`
	Sequence    uint64 `json:"sequence"`
	EmitterAddr string `json:"emitter_address"`
}

// bridgeViaWormholeCCTP burns USDC on Solana via Circle CCTP through
// Wormhole and mints native USDC on the destination EVM chain.
func bridgeViaWormholeCCTP(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (*WormholeCCTPResult, error) {

	destChainID, ok := wormholeChainIDs[event.DestinationChain]
	if !ok {
		return nil, fmt.Errorf("unsupported wormhole destination chain: %s", event.DestinationChain)
	}

	destCCTPDomain, ok := circleCCTPDomains[event.DestinationChain]
	if !ok {
		return nil, fmt.Errorf("unsupported CCTP destination domain: %s", event.DestinationChain)
	}

	if cfg.WormholeCCTPAddress == "" {
		return nil, fmt.Errorf("wormhole CCTP program address not configured")
	}

	// Convert USD amount to USDC smallest unit (6 decimals).
	usdcAmount := uint64(event.AmountUSD * 1_000_000)

	// Build the Wormhole CCTP transfer instruction on Solana.
	// This calls the Wormhole CCTP Solana program which:
	//   1. Burns USDC via Circle's TokenMessenger on Solana
	//   2. Emits a Wormhole VAA for the burn attestation
	//   3. Relayers pick up the VAA and call receiveMessage on destination
	//   4. Circle mints native USDC to the receiver on the destination chain
	transferIx := SolanaInstruction{
		ProgramID: cfg.WormholeCCTPAddress,
		Method:    "transfer_tokens_with_payload",
		Accounts: []SolanaAccountMeta{
			// Payer / authority
			{Pubkey: cfg.AuthorityKeypair, IsSigner: true, IsWritable: true},
			// Source USDC token account (authority's ATA)
			{Pubkey: cfg.AuthorityKeypair, IsSigner: false, IsWritable: true},
			// USDC mint on Solana
			{Pubkey: cfg.USDCMint, IsSigner: false, IsWritable: true},
			// Wormhole core bridge
			{Pubkey: cfg.WormholeCoreAddress, IsSigner: false, IsWritable: false},
			// Circle Token Messenger (CCTP)
			{Pubkey: cfg.CircleTokenMessenger, IsSigner: false, IsWritable: false},
			// Circle Message Transmitter
			{Pubkey: cfg.CircleMessageTransmitter, IsSigner: false, IsWritable: true},
		},
		Data: map[string]interface{}{
			"amount":             usdcAmount,
			"destination_domain": destCCTPDomain,
			"destination_chain":  destChainID,
			"mint_recipient":     event.MerchantWallet, // EVM address (hex) of the receiver
			"payload": map[string]interface{}{
				"settlement_id": event.SettlementID,
				"sender_chain":  "solana",
			},
		},
	}

	txSig, err := submitSolanaTransaction(ctx, cfg.SolanaRPCURL, transferIx)
	if err != nil {
		return nil, fmt.Errorf("wormhole CCTP transfer_tokens_with_payload failed: %w", err)
	}

	// Fetch the Wormhole sequence number from the transaction logs.
	sequence, err := fetchWormholeSequence(ctx, cfg.SolanaRPCURL, txSig)
	if err != nil {
		// Transfer succeeded but we could not read the sequence.
		// Return the signature so the backend can poll for the VAA.
		fmt.Printf("[settlement_finalizer] warning: could not fetch wormhole sequence: %v\n", err)
		return &WormholeCCTPResult{
			TxSignature: txSig,
			Sequence:    0,
		}, nil
	}

	return &WormholeCCTPResult{
		TxSignature: txSig,
		Sequence:    sequence,
	}, nil
}

// fetchWormholeSequence extracts the Wormhole sequence number from a
// confirmed Solana transaction's log messages.
func fetchWormholeSequence(
	ctx context.Context,
	rpcURL string,
	txSignature string,
) (uint64, error) {
	// Query the transaction to extract log messages.
	reqBody := map[string]interface{}{
		"jsonrpc": "2.0",
		"id":      1,
		"method":  "getTransaction",
		"params": []interface{}{
			txSignature,
			map[string]interface{}{
				"encoding":                       "jsonParsed",
				"maxSupportedTransactionVersion": 0,
			},
		},
	}
	payload, err := json.Marshal(reqBody)
	if err != nil {
		return 0, err
	}

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, rpcURL, bytes.NewReader(payload))
	if err != nil {
		return 0, err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpClient.Do(req)
	if err != nil {
		return 0, fmt.Errorf("solana RPC getTransaction failed: %w", err)
	}
	defer resp.Body.Close()

	var rpcResp struct {
		Result struct {
			Meta struct {
				LogMessages []string `json:"logMessages"`
			} `json:"meta"`
		} `json:"result"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&rpcResp); err != nil {
		return 0, err
	}

	// Wormhole logs the sequence in the format: "Sequence: <number>"
	for _, logMsg := range rpcResp.Result.Meta.LogMessages {
		var seq uint64
		if n, _ := fmt.Sscanf(logMsg, "Program log: Sequence: %d", &seq); n == 1 {
			return seq, nil
		}
	}

	return 0, fmt.Errorf("wormhole sequence not found in transaction logs")
}

// ---------------------------------------------------------------------------
// CCIP fallback (for when Chainlink ships Solana CCIP support)
// ---------------------------------------------------------------------------

// CCIPResult holds the result of a CCIP cross-chain message.
type CCIPResult struct {
	MessageID string `json:"message_id"`
}

// bridgeViaCCIPFallback sends a cross-chain message via Chainlink CCIP.
// This path will become the primary once CCIP supports Solana natively.
// Until then it serves as a fallback that routes through an EVM relay.
func bridgeViaCCIPFallback(
	ctx context.Context,
	cfg SettlementFinalizerConfig,
	event ClearingEvent,
) (*CCIPResult, error) {

	if cfg.CCIPRouterAddress == "" {
		return nil, fmt.Errorf("CCIP router not configured — Solana CCIP not yet available")
	}

	// Construct the CCIP message payload for the CRE ccip_send capability.
	// When Chainlink ships Solana CCIP, this will be handled natively by
	// the CRE runtime through the on-chain CCIP router program.
	ccipPayload := map[string]interface{}{
		"destination_chain_selector": event.DestinationChain,
		"receiver":                   event.MerchantWallet,
		"token_amounts": []map[string]interface{}{
			{
				"token":  cfg.USDCMint,
				"amount": uint64(event.AmountUSD * 1_000_000),
			},
		},
		"data": map[string]interface{}{
			"settlement_id": event.SettlementID,
			"source_chain":  "solana",
		},
		"fee_token":      cfg.USDCMint,
		"extra_args":     map[string]interface{}{"gas_limit": 200_000},
	}

	payload, err := json.Marshal(ccipPayload)
	if err != nil {
		return nil, err
	}

	// Submit via CRE capability endpoint (not the fake ccip-router.chainlink.io).
	// The CRE node exposes CCIP send as a local capability at the configured endpoint.
	ccipEndpoint := fmt.Sprintf("%s/v1/ccip/send", cfg.CCIPRouterAddress)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, ccipEndpoint, bytes.NewReader(payload))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")

	resp, err := httpClient.Do(req)
	if err != nil {
		return nil, fmt.Errorf("CCIP send request failed: %w", err)
	}
	defer resp.Body.Close()

	if resp.StatusCode >= 300 {
		return nil, fmt.Errorf("CCIP send returned status %d", resp.StatusCode)
	}

	var result struct {
		MessageID string `json:"message_id"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return nil, fmt.Errorf("failed to decode CCIP response: %w", err)
	}

	if result.MessageID == "" {
		return nil, fmt.Errorf("CCIP returned empty message_id")
	}

	return &CCIPResult{MessageID: result.MessageID}, nil
}

// ---------------------------------------------------------------------------
// Webhook helper
// ---------------------------------------------------------------------------

func postSettlementConfirmation(ctx context.Context, cfg SettlementFinalizerConfig, conf SettlementConfirmation) error {
	// Encrypt sensitive fields before serialisation.
	encKey, err := hex.DecodeString(cfg.WebhookEncryptionKey)
	if err != nil {
		return fmt.Errorf("invalid webhook encryption key: %w", err)
	}

	conf.MerchantWalletEncrypted, err = sfEncryptField(conf.MerchantWallet, encKey)
	if err != nil {
		return fmt.Errorf("encrypt merchant_wallet failed: %w", err)
	}

	conf.AmountUSDCEncrypted, err = sfEncryptField(
		fmt.Sprintf("%f", conf.AmountUSDC), encKey,
	)
	if err != nil {
		return fmt.Errorf("encrypt amount_usdc failed: %w", err)
	}

	payload, err := json.Marshal(conf)
	if err != nil {
		return err
	}

	// HMAC-SHA256 signature for webhook authentication.
	sig := sfSignWebhookPayload(payload, cfg.WebhookHMACKey)

	req, err := http.NewRequestWithContext(
		ctx, http.MethodPost,
		cfg.BackendWebhookURL+"/settlements/confirm",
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
