#!/usr/bin/env bash
#
# setup-devnet.sh — Initialize gethr programs on devnet after deployment.
#
# This script:
#   1. Airdrops SOL to the deployer wallet
#   2. Creates mock USDC and USDT token mints for testing
#   3. Initializes on-chain program state (escrow vault, lending pool, etc.)
#   4. Prints a summary of all deployed addresses
#
# Prerequisites:
#   - Programs already deployed via deploy.sh
#   - solana CLI configured for devnet
#   - spl-token CLI installed
#
# Usage:
#   ./scripts/setup-devnet.sh
#   ./scripts/setup-devnet.sh --skip-airdrop    # if already funded
#   ./scripts/setup-devnet.sh --skip-mints      # if mints already exist
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
KEYPAIR_DIR="$PROJECT_ROOT/target/deploy"
DEVNET_STATE="$PROJECT_ROOT/.devnet-state.json"

SKIP_AIRDROP=false
SKIP_MINTS=false

# ── CLI Parsing ──────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-airdrop)  SKIP_AIRDROP=true; shift ;;
        --skip-mints)    SKIP_MINTS=true; shift ;;
        -h|--help)
            echo "Usage: $(basename "$0") [--skip-airdrop] [--skip-mints]"
            exit 0
            ;;
        *)  echo "Unknown option: $1"; exit 1 ;;
    esac
done

# ── Prerequisites ────────────────────────────────────────────────────────
command -v solana >/dev/null 2>&1 || { echo "Error: solana CLI not found"; exit 1; }
command -v spl-token >/dev/null 2>&1 || { echo "Error: spl-token CLI not found. Install with: cargo install spl-token-cli"; exit 1; }
command -v anchor >/dev/null 2>&1 || { echo "Error: anchor CLI not found"; exit 1; }

# Force devnet
solana config set --url https://api.devnet.solana.com >/dev/null 2>&1

DEPLOYER=$(solana address)
echo "Deployer:    $DEPLOYER"
echo "Cluster:     devnet"
echo ""

# ── 1. Airdrop SOL ──────────────────────────────────────────────────────
if [[ "$SKIP_AIRDROP" == false ]]; then
    echo "=== Step 1: Airdrop SOL ==="
    BALANCE=$(solana balance | awk '{print $1}')
    echo "Current balance: $BALANCE SOL"

    if command -v bc >/dev/null 2>&1; then
        if (( $(echo "$BALANCE < 4" | bc -l 2>/dev/null || echo 1) )); then
            echo "Requesting airdrops (max 2 SOL per request)..."
            solana airdrop 2 2>/dev/null && echo "  +2 SOL" || echo "  Airdrop 1 failed (rate limited)"
            sleep 2
            solana airdrop 2 2>/dev/null && echo "  +2 SOL" || echo "  Airdrop 2 failed (rate limited)"
            sleep 2
        fi
    else
        solana airdrop 2 2>/dev/null && echo "  +2 SOL" || echo "  Airdrop failed (rate limited)"
        sleep 2
    fi

    BALANCE=$(solana balance | awk '{print $1}')
    echo "New balance: $BALANCE SOL"
    echo ""
else
    echo "=== Step 1: Airdrop SOL (skipped) ==="
    echo ""
fi

# ── 2. Create Mock Token Mints ──────────────────────────────────────────
USDC_MINT=""
USDT_MINT=""
MINT_AUTHORITY_FILE="$KEYPAIR_DIR/mint-authority-keypair.json"

if [[ "$SKIP_MINTS" == false ]]; then
    echo "=== Step 2: Create Mock Token Mints ==="

    # Generate a mint authority keypair if it doesn't exist
    if [[ ! -f "$MINT_AUTHORITY_FILE" ]]; then
        solana-keygen new --no-bip39-passphrase --outfile "$MINT_AUTHORITY_FILE" --force
        echo "Created mint authority: $(solana-keygen pubkey "$MINT_AUTHORITY_FILE")"
    fi

    # Create mock USDC (6 decimals, matching real USDC)
    echo "Creating mock USDC mint (6 decimals)..."
    USDC_MINT_FILE="$KEYPAIR_DIR/mock-usdc-keypair.json"
    if [[ ! -f "$USDC_MINT_FILE" ]]; then
        solana-keygen new --no-bip39-passphrase --outfile "$USDC_MINT_FILE" --force
    fi
    USDC_MINT=$(spl-token create-token \
        --decimals 6 \
        --mint-authority "$(solana address)" \
        "$USDC_MINT_FILE" 2>/dev/null \
        | grep "Creating token" | awk '{print $3}' || echo "")

    if [[ -z "$USDC_MINT" ]]; then
        # Mint may already exist
        USDC_MINT=$(solana-keygen pubkey "$USDC_MINT_FILE")
        echo "  USDC mint already exists: $USDC_MINT"
    else
        echo "  Mock USDC mint: $USDC_MINT"
    fi

    # Create mock USDT (6 decimals, matching real USDT)
    echo "Creating mock USDT mint (6 decimals)..."
    USDT_MINT_FILE="$KEYPAIR_DIR/mock-usdt-keypair.json"
    if [[ ! -f "$USDT_MINT_FILE" ]]; then
        solana-keygen new --no-bip39-passphrase --outfile "$USDT_MINT_FILE" --force
    fi
    USDT_MINT=$(spl-token create-token \
        --decimals 6 \
        --mint-authority "$(solana address)" \
        "$USDT_MINT_FILE" 2>/dev/null \
        | grep "Creating token" | awk '{print $3}' || echo "")

    if [[ -z "$USDT_MINT" ]]; then
        USDT_MINT=$(solana-keygen pubkey "$USDT_MINT_FILE")
        echo "  USDT mint already exists: $USDT_MINT"
    else
        echo "  Mock USDT mint: $USDT_MINT"
    fi

    # Create deployer token accounts and mint test tokens
    echo "Creating token accounts and minting test tokens..."

    # USDC account
    USDC_ATA=$(spl-token create-account "$USDC_MINT" 2>/dev/null \
        | grep "Creating account" | awk '{print $3}' || echo "exists")
    echo "  USDC token account: $USDC_ATA"

    # Mint 10,000 mock USDC
    spl-token mint "$USDC_MINT" 10000 2>/dev/null && echo "  Minted 10,000 mock USDC" || echo "  USDC mint skipped (already minted or error)"

    # USDT account
    USDT_ATA=$(spl-token create-account "$USDT_MINT" 2>/dev/null \
        | grep "Creating account" | awk '{print $3}' || echo "exists")
    echo "  USDT token account: $USDT_ATA"

    # Mint 10,000 mock USDT
    spl-token mint "$USDT_MINT" 10000 2>/dev/null && echo "  Minted 10,000 mock USDT" || echo "  USDT mint skipped (already minted or error)"

    echo ""
else
    echo "=== Step 2: Create Mock Token Mints (skipped) ==="
    echo ""
fi

# ── 3. Initialize Program State ─────────────────────────────────────────
echo "=== Step 3: Initialize Program State ==="

# Read program IDs from keypair files
get_program_id() {
    local prog="$1"
    local kp="$KEYPAIR_DIR/${prog}-keypair.json"
    if [[ -f "$kp" ]]; then
        solana-keygen pubkey "$kp"
    else
        echo "MISSING"
    fi
}

ESCROW_ID=$(get_program_id "gethr_escrow")
LENDING_ID=$(get_program_id "gethr_lending")
SETTLEMENT_ID=$(get_program_id "gethr_settlement")
KYC_GATE_ID=$(get_program_id "gethr_kyc_gate")

echo "Program IDs:"
echo "  Escrow:     $ESCROW_ID"
echo "  Lending:    $LENDING_ID"
echo "  Settlement: $SETTLEMENT_ID"
echo "  KYC Gate:   $KYC_GATE_ID"
echo ""

# Initialize each program using anchor CLI
# These commands call the initialize instruction on each program.
# Parameters match the Anchor program signatures.

cd "$PROJECT_ROOT"

# Escrow: initialize(margin_call_ltv_bps=8000, liquidation_ltv_bps=9000, max_ltv_bps=9500)
echo "Initializing escrow program..."
anchor run init-escrow 2>/dev/null || {
    echo "  Note: 'anchor run init-escrow' not configured."
    echo "  Initialize manually or via Python bridge:"
    echo "    from blockchain.bridge import BlockchainBridge, BlockchainConfig"
    echo "    bridge = BlockchainBridge(BlockchainConfig())"
    echo "    # Call initialize instructions through the bridge"
}

# Lending: initialize(default_due_days=30, interest_rate_bps=500, max_position_usd=100000)
echo "Initializing lending program..."
anchor run init-lending 2>/dev/null || {
    echo "  Note: 'anchor run init-lending' not configured."
    echo "  Use the Python bridge to initialize."
}

# Settlement: initialize(fee_bps=150)
echo "Initializing settlement program..."
anchor run init-settlement 2>/dev/null || {
    echo "  Note: 'anchor run init-settlement' not configured."
    echo "  Use the Python bridge to initialize."
}

# KYC Gate: initialize()
echo "Initializing KYC gate program..."
anchor run init-kyc 2>/dev/null || {
    echo "  Note: 'anchor run init-kyc' not configured."
    echo "  Use the Python bridge to initialize."
}

echo ""

# ── 4. Save State & Print Summary ───────────────────────────────────────
echo "=== Step 4: Summary ==="

# Save state to JSON for other scripts / CI to consume
cat > "$DEVNET_STATE" <<ENDJSON
{
    "cluster": "devnet",
    "rpc_url": "https://api.devnet.solana.com",
    "deployer": "$DEPLOYER",
    "programs": {
        "gethr_escrow": "$ESCROW_ID",
        "gethr_lending": "$LENDING_ID",
        "gethr_settlement": "$SETTLEMENT_ID",
        "gethr_kyc_gate": "$KYC_GATE_ID"
    },
    "mints": {
        "mock_usdc": "${USDC_MINT:-not_created}",
        "mock_usdt": "${USDT_MINT:-not_created}"
    },
    "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
}
ENDJSON

echo "State saved to: $DEVNET_STATE"
echo ""
echo "═══════════════════════════════════════════════════════"
echo "  gethr Devnet Setup Complete"
echo "═══════════════════════════════════════════════════════"
echo ""
echo "  Programs:"
printf "    %-25s %s\n" "gethr_escrow" "$ESCROW_ID"
printf "    %-25s %s\n" "gethr_lending" "$LENDING_ID"
printf "    %-25s %s\n" "gethr_settlement" "$SETTLEMENT_ID"
printf "    %-25s %s\n" "gethr_kyc_gate" "$KYC_GATE_ID"
echo ""
echo "  Mints:"
printf "    %-25s %s\n" "Mock USDC" "${USDC_MINT:-not_created}"
printf "    %-25s %s\n" "Mock USDT" "${USDT_MINT:-not_created}"
echo ""
echo "  Deployer:  $DEPLOYER"
echo "  Balance:   $(solana balance | awk '{print $1}') SOL"
echo ""
echo "  Environment variables for your .env:"
echo "    GETHR_BLOCKCHAIN_SOLANA_RPC_URL=https://api.devnet.solana.com"
echo "    GETHR_BLOCKCHAIN_ESCROW_PROGRAM_ID=$ESCROW_ID"
echo "    GETHR_BLOCKCHAIN_LENDING_PROGRAM_ID=$LENDING_ID"
echo "    GETHR_BLOCKCHAIN_SETTLEMENT_PROGRAM_ID=$SETTLEMENT_ID"
echo "    GETHR_BLOCKCHAIN_KYC_GATE_PROGRAM_ID=$KYC_GATE_ID"
if [[ -n "${USDC_MINT:-}" ]]; then
    echo "    GETHR_BLOCKCHAIN_USDC_MINT=$USDC_MINT"
fi
if [[ -n "${USDT_MINT:-}" ]]; then
    echo "    GETHR_BLOCKCHAIN_USDT_MINT=$USDT_MINT"
fi
echo ""
echo "═══════════════════════════════════════════════════════"
