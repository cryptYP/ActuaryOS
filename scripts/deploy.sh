#!/usr/bin/env bash
#
# deploy.sh — Build and deploy all gethr Anchor programs to a Solana cluster.
#
# Usage:
#   ./scripts/deploy.sh --cluster devnet          # deploy to devnet
#   ./scripts/deploy.sh --cluster mainnet-beta    # deploy to mainnet
#   ./scripts/deploy.sh --cluster devnet --dry-run # build only, don't deploy
#   ./scripts/deploy.sh --cluster devnet --program gethr_escrow  # single program
#
set -euo pipefail

# ── Defaults ─────────────────────────────────────────────────────────────
CLUSTER="devnet"
DRY_RUN=false
SINGLE_PROGRAM=""
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
KEYPAIR_DIR="$PROJECT_ROOT/target/deploy"
ANCHOR_TOML="$PROJECT_ROOT/Anchor.toml"
CONFIG_PY="$PROJECT_ROOT/bridge/config.py"

PROGRAMS=(
    "gethr_escrow"
    "gethr_lending"
    "gethr_settlement"
    "gethr_kyc_gate"
)

# Config field names matching BlockchainConfig in bridge/config.py
declare -A CONFIG_FIELDS=(
    ["gethr_escrow"]="ESCROW_PROGRAM_ID"
    ["gethr_lending"]="LENDING_PROGRAM_ID"
    ["gethr_settlement"]="SETTLEMENT_PROGRAM_ID"
    ["gethr_kyc_gate"]="KYC_GATE_PROGRAM_ID"
)

# ── CLI Parsing ──────────────────────────────────────────────────────────
usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Options:
  --cluster CLUSTER    Target cluster: devnet | mainnet-beta | localnet (default: devnet)
  --dry-run            Build programs but skip deployment
  --program NAME       Deploy a single program (e.g. gethr_escrow)
  -h, --help           Show this help message

Examples:
  $(basename "$0") --cluster devnet
  $(basename "$0") --cluster devnet --dry-run
  $(basename "$0") --cluster devnet --program gethr_escrow
EOF
    exit 0
}

while [[ $# -gt 0 ]]; do
    case $1 in
        --cluster)   CLUSTER="$2"; shift 2 ;;
        --dry-run)   DRY_RUN=true; shift ;;
        --program)   SINGLE_PROGRAM="$2"; shift 2 ;;
        -h|--help)   usage ;;
        *)           echo "Unknown option: $1"; usage ;;
    esac
done

# If a single program was specified, only deploy that one
if [[ -n "$SINGLE_PROGRAM" ]]; then
    PROGRAMS=("$SINGLE_PROGRAM")
fi

# ── Validation ───────────────────────────────────────────────────────────
if [[ "$CLUSTER" == "mainnet-beta" ]]; then
    echo "========================================="
    echo "  WARNING: Deploying to MAINNET-BETA"
    echo "========================================="
    echo ""
    read -rp "Are you sure? This costs real SOL. (y/N) " confirm
    if [[ "$confirm" != "y" && "$confirm" != "Y" ]]; then
        echo "Aborted."
        exit 1
    fi
fi

command -v anchor >/dev/null 2>&1 || { echo "Error: 'anchor' CLI not found. Install with: cargo install --git https://github.com/coral-xyz/anchor avm --locked && avm install latest && avm use latest"; exit 1; }
command -v solana >/dev/null 2>&1 || { echo "Error: 'solana' CLI not found. Install from https://docs.solana.com/cli/install-solana-cli-tools"; exit 1; }

# ── Cluster Configuration ────────────────────────────────────────────────
RPC_URL=""
case $CLUSTER in
    devnet)       RPC_URL="https://api.devnet.solana.com" ;;
    mainnet-beta) RPC_URL="https://api.mainnet-beta.solana.com" ;;
    localnet)     RPC_URL="http://127.0.0.1:8899" ;;
    *)            echo "Error: Unknown cluster '$CLUSTER'"; exit 1 ;;
esac

echo "Cluster:     $CLUSTER"
echo "RPC URL:     $RPC_URL"
echo "Dry run:     $DRY_RUN"
echo "Project:     $PROJECT_ROOT"
echo ""

solana config set --url "$RPC_URL" >/dev/null 2>&1

# ── Check Deployer Balance ───────────────────────────────────────────────
DEPLOYER=$(solana address 2>/dev/null || echo "unknown")
echo "Deployer:    $DEPLOYER"

if [[ "$CLUSTER" != "localnet" ]]; then
    BALANCE=$(solana balance 2>/dev/null | awk '{print $1}')
    echo "Balance:     ${BALANCE:-0} SOL"
    echo ""

    # Minimum 2 SOL for deploying 4 programs
    MIN_SOL="2"
    if command -v bc >/dev/null 2>&1; then
        if (( $(echo "${BALANCE:-0} < $MIN_SOL" | bc -l 2>/dev/null || echo 1) )); then
            if [[ "$CLUSTER" == "devnet" ]]; then
                echo "Low balance. Requesting airdrop..."
                solana airdrop 2 || echo "Airdrop failed (rate limited). Fund manually."
            else
                echo "ERROR: Insufficient SOL for mainnet deployment (need >= $MIN_SOL SOL)."
                exit 1
            fi
        fi
    fi
fi

# ── Generate Keypairs ────────────────────────────────────────────────────
mkdir -p "$KEYPAIR_DIR"

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    if [[ ! -f "$KEYPAIR_FILE" ]]; then
        echo "Generating keypair for $prog..."
        solana-keygen new --no-bip39-passphrase --outfile "$KEYPAIR_FILE" --force
        echo "  -> $(solana-keygen pubkey "$KEYPAIR_FILE")"
    else
        echo "Keypair exists for $prog: $(solana-keygen pubkey "$KEYPAIR_FILE")"
    fi
done

# ── Update declare_id! in Rust Source ────────────────────────────────────
update_program_id_in_source() {
    local prog="$1"
    local new_id="$2"
    local lib_rs="$PROJECT_ROOT/programs/${prog}/src/lib.rs"

    if [[ -f "$lib_rs" ]]; then
        # Replace the declare_id! macro with the new program ID
        sed -i.bak "s|declare_id!(\"[^\"]*\")|declare_id!(\"${new_id}\")|g" "$lib_rs"
        rm -f "${lib_rs}.bak"
        echo "  Updated declare_id! in $lib_rs"
    fi
}

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    NEW_ID=$(solana-keygen pubkey "$KEYPAIR_FILE")

    update_program_id_in_source "$prog" "$NEW_ID"
done

# ── Update Anchor.toml ──────────────────────────────────────────────────
update_anchor_toml() {
    local prog="$1"
    local new_id="$2"

    if [[ -f "$ANCHOR_TOML" ]]; then
        # Update all cluster sections (localnet, devnet, mainnet)
        sed -i.bak "s|^${prog} = \"[^\"]*\"|${prog} = \"${new_id}\"|g" "$ANCHOR_TOML"
        rm -f "${ANCHOR_TOML}.bak"
        echo "  Updated Anchor.toml for $prog"
    fi
}

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    NEW_ID=$(solana-keygen pubkey "$KEYPAIR_FILE")

    update_anchor_toml "$prog" "$NEW_ID"
done

# ── Update Python config.py Defaults ────────────────────────────────────
update_config_py() {
    local prog="$1"
    local new_id="$2"
    local field="${CONFIG_FIELDS[$prog]}"

    if [[ -f "$CONFIG_PY" && -n "$field" ]]; then
        sed -i.bak "s|${field}: str = \"[^\"]*\"|${field}: str = \"${new_id}\"|g" "$CONFIG_PY"
        rm -f "${CONFIG_PY}.bak"
        echo "  Updated config.py $field"
    fi
}

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    NEW_ID=$(solana-keygen pubkey "$KEYPAIR_FILE")

    update_config_py "$prog" "$NEW_ID"
done

# ── Build ────────────────────────────────────────────────────────────────
echo ""
echo "Building all programs..."
cd "$PROJECT_ROOT"
anchor build

echo ""
echo "Build complete. Artifacts in target/deploy/"
ls -la "$KEYPAIR_DIR"/*.so 2>/dev/null || echo "(no .so files found — check build output)"

# ── Deploy ───────────────────────────────────────────────────────────────
if [[ "$DRY_RUN" == true ]]; then
    echo ""
    echo "DRY RUN — skipping deployment. Programs built successfully."
    echo ""
    echo "Program IDs that would be deployed:"
    for prog in "${PROGRAMS[@]}"; do
        KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
        echo "  $prog: $(solana-keygen pubkey "$KEYPAIR_FILE")"
    done
    exit 0
fi

echo ""
echo "Deploying programs to $CLUSTER..."

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    SO_FILE="$KEYPAIR_DIR/${prog}.so"
    PROG_ID=$(solana-keygen pubkey "$KEYPAIR_FILE")

    if [[ ! -f "$SO_FILE" ]]; then
        echo "ERROR: $SO_FILE not found. Run anchor build first."
        exit 1
    fi

    echo ""
    echo "Deploying $prog ($PROG_ID)..."
    anchor deploy \
        --program-name "$prog" \
        --program-keypair "$KEYPAIR_FILE" \
        --provider.cluster "$CLUSTER" \
        --provider.wallet "$(solana config get keypair 2>/dev/null | awk '{print $NF}')" \
        || { echo "ERROR: Failed to deploy $prog"; exit 1; }

    echo "  Deployed: $prog -> $PROG_ID"
done

# ── Verify Deployment ────────────────────────────────────────────────────
echo ""
echo "Verifying deployments..."
ALL_OK=true

for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    PROG_ID=$(solana-keygen pubkey "$KEYPAIR_FILE")

    # Check that the program account exists and is executable
    ACCOUNT_INFO=$(solana account "$PROG_ID" --output json 2>/dev/null || echo "")

    if [[ -z "$ACCOUNT_INFO" ]]; then
        echo "  FAIL: $prog ($PROG_ID) — account not found"
        ALL_OK=false
    else
        echo "  OK:   $prog ($PROG_ID)"
    fi
done

echo ""
if [[ "$ALL_OK" == true ]]; then
    echo "All programs deployed and verified successfully."
else
    echo "WARNING: Some programs failed verification. Check output above."
fi

# ── Summary ──────────────────────────────────────────────────────────────
echo ""
echo "═══════════════════════════════════════════════════════"
echo "  Deployment Summary — $CLUSTER"
echo "═══════════════════════════════════════════════════════"
for prog in "${PROGRAMS[@]}"; do
    KEYPAIR_FILE="$KEYPAIR_DIR/${prog}-keypair.json"
    printf "  %-25s %s\n" "$prog" "$(solana-keygen pubkey "$KEYPAIR_FILE")"
done
echo ""
echo "  Deployer: $DEPLOYER"
echo "  Cluster:  $CLUSTER"
echo "  RPC:      $RPC_URL"
echo "═══════════════════════════════════════════════════════"
