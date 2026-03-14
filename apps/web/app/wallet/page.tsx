'use client';

import { useState } from 'react';
import { useWalletStore } from '@/lib/stores/wallet';
import { StatusBadge } from '@/components/ui/status-badge';
import { truncateAddress, formatDateTime } from '@/lib/utils';
import {
  Wallet,
  Circle,
  Copy,
  ExternalLink,
  CheckCircle2,
  Unplug,
  Plug,
} from 'lucide-react';

// Demo placeholder values - the wallet page does not yet have a real transaction
// history endpoint. Replace with live data when a wallet/transaction API is available.
const DEFAULT_ADDRESS = 'rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh';

// Demo placeholder transactions - no real transaction history endpoint exists yet.
const MOCK_TRANSACTIONS = [
  {
    id: 'tx-001',
    type: 'Premium Payment',
    amount: 42.5,
    currency: 'RLUSD',
    status: 'confirmed',
    txHash: 'ABCDEF1234567890ABCDEF1234567890',
    timestamp: new Date(Date.now() - 3600000),
  },
  {
    id: 'tx-002',
    type: 'Capital Deposit',
    amount: 10000,
    currency: 'RLUSD',
    status: 'confirmed',
    txHash: '1234567890ABCDEF1234567890ABCDEF',
    timestamp: new Date(Date.now() - 86400000),
  },
  {
    id: 'tx-003',
    type: 'Payout',
    amount: -500,
    currency: 'RLUSD',
    status: 'confirmed',
    txHash: 'FEDCBA0987654321FEDCBA0987654321',
    timestamp: new Date(Date.now() - 172800000),
  },
];

export default function WalletPage() {
  const { address, isConnected, network, connect, disconnect } =
    useWalletStore();
  const [inputAddress, setInputAddress] = useState(DEFAULT_ADDRESS);
  const [copied, setCopied] = useState(false);

  const handleConnect = () => {
    connect(inputAddress, 'xrpl_testnet', 'demo');
  };

  const handleCopy = () => {
    if (address) {
      navigator.clipboard.writeText(address);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* Connect section */}
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-lg bg-primary/10 p-2">
            <Wallet className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">
              Wallet Connection
            </h2>
            <p className="text-sm text-muted-foreground">
              {isConnected
                ? 'Connected to XRPL Testnet'
                : 'Connect to interact with ActuaryOS'}
            </p>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Circle
              className={`h-2.5 w-2.5 ${
                isConnected
                  ? 'fill-emerald-400 text-emerald-400'
                  : 'fill-zinc-500 text-zinc-500'
              }`}
            />
            <span className="text-sm text-muted-foreground">
              {isConnected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
        </div>

        {!isConnected ? (
          <div className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                XRPL Address (Demo Mode)
              </label>
              <input
                type="text"
                value={inputAddress}
                onChange={(e) => setInputAddress(e.target.value)}
                placeholder="rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh"
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
            </div>
            <div className="flex gap-3">
              <button
                onClick={handleConnect}
                className="flex items-center gap-2 rounded-lg bg-primary px-6 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90"
              >
                <Plug className="h-4 w-4" />
                Connect (Demo)
              </button>
              <button
                onClick={() => {
                  setInputAddress(DEFAULT_ADDRESS);
                  connect(DEFAULT_ADDRESS, 'xrpl_testnet', 'demo');
                }}
                className="rounded-lg border border-border px-4 py-2.5 text-sm font-medium text-foreground hover:border-primary/40 hover:bg-muted"
              >
                Use Default Address
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Address display */}
            <div className="flex items-center gap-3 rounded-lg bg-muted/50 p-4">
              <div className="flex-1">
                <p className="text-xs text-muted-foreground">Address</p>
                <p className="mt-1 font-mono text-sm text-foreground">
                  {address}
                </p>
              </div>
              <button
                onClick={handleCopy}
                className="rounded-md border border-border p-2 text-muted-foreground hover:text-foreground"
              >
                {copied ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : (
                  <Copy className="h-4 w-4" />
                )}
              </button>
            </div>

            {/* Network badge */}
            <div className="flex items-center gap-4">
              <div className="flex items-center gap-2">
                <span className="text-xs text-muted-foreground">Network:</span>
                <StatusBadge status={network} />
              </div>
              <button
                onClick={disconnect}
                className="flex items-center gap-1.5 rounded-md border border-red-500/30 px-3 py-1.5 text-xs font-medium text-red-400 hover:bg-red-500/10"
              >
                <Unplug className="h-3 w-3" />
                Disconnect
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Transactions */}
      <div className="rounded-lg border border-border bg-card">
        <div className="border-b border-border px-5 py-3">
          <h3 className="text-sm font-semibold text-foreground">
            Recent Transactions
          </h3>
        </div>
        <div className="divide-y divide-border">
          {MOCK_TRANSACTIONS.map((tx) => (
            <div
              key={tx.id}
              className="flex items-center justify-between px-5 py-3"
            >
              <div>
                <p className="text-sm font-medium text-foreground">
                  {tx.type}
                </p>
                <p className="mt-0.5 font-mono text-xs text-muted-foreground">
                  {truncateAddress(tx.txHash, 8)}
                </p>
              </div>
              <div className="flex items-center gap-4">
                <span
                  className={`font-mono text-sm font-medium ${
                    tx.amount < 0 ? 'text-red-400' : 'text-emerald-400'
                  }`}
                >
                  {tx.amount > 0 ? '+' : ''}
                  {tx.amount.toFixed(2)} {tx.currency}
                </span>
                <StatusBadge status={tx.status} />
                <span className="text-xs text-muted-foreground">
                  {formatDateTime(tx.timestamp)}
                </span>
                <a
                  href="#"
                  className="text-muted-foreground hover:text-primary"
                  title="View on explorer"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
