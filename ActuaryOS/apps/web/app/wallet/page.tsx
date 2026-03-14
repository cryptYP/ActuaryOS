'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useWalletStore } from '@/lib/stores/wallet';
import { usePoliciesList } from '@/lib/hooks/use-policies';
import { usePoolsList, useRecordDeposit } from '@/lib/hooks/use-pools';
import { useClaimsList } from '@/lib/hooks/use-claims';
import { StatusBadge } from '@/components/ui/status-badge';
import { truncateAddress, formatDateTime, formatCurrency } from '@/lib/utils';
import {
  Wallet,
  Circle,
  Copy,
  ExternalLink,
  CheckCircle2,
  Unplug,
  Plug,
  ShieldCheck,
  DollarSign,
  AlertTriangle,
  Loader2,
  Layers,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

const DEFAULT_ADDRESS = 'rEQoocrGBhaUjqffit21GpGYLjSCW9QmrX';

export default function WalletPage() {
  const router = useRouter();
  const { address, isConnected, network, connect, disconnect } =
    useWalletStore();
  const [inputAddress, setInputAddress] = useState(DEFAULT_ADDRESS);
  const [copied, setCopied] = useState(false);

  const { data: policiesData, isLoading: policiesLoading } = usePoliciesList();
  const { data: poolsData, isLoading: poolsLoading } = usePoolsList();
  const { data: claimsData, isLoading: claimsLoading } = useClaimsList();
  const recordDeposit = useRecordDeposit();

  const [depositAmount, setDepositAmount] = useState(10000);
  const [depositPoolId, setDepositPoolId] = useState('');
  const [expandedMemo, setExpandedMemo] = useState<string | null>(null);

  const policies = policiesData?.policies ?? [];
  const pools = poolsData?.pools ?? [];
  const claims = claimsData?.claims ?? [];

  const handleConnect = () => {
    connect(inputAddress, 'xrpl_testnet', 'xrpl');
  };

  const handleCopy = () => {
    if (address) {
      navigator.clipboard.writeText(address);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleDeposit = async () => {
    if (!depositPoolId || depositAmount <= 0) return;
    try {
      await recordDeposit.mutateAsync({
        poolId: depositPoolId,
        amount: depositAmount,
        currency: 'RLUSD',
      });
      setDepositAmount(10000);
    } catch {
      // error handled by mutation state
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
                XRPL Testnet Address
              </label>
              <input
                type="text"
                value={inputAddress}
                onChange={(e) => setInputAddress(e.target.value)}
                placeholder="rEQoocrGBhaUjqffit21GpGYLjSCW9QmrX"
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
            </div>
            <div className="flex gap-3">
              <button
                onClick={handleConnect}
                className="flex items-center gap-2 rounded-lg bg-primary px-6 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90"
              >
                <Plug className="h-4 w-4" />
                Connect Wallet
              </button>
              <button
                onClick={() => {
                  setInputAddress(DEFAULT_ADDRESS);
                  connect(DEFAULT_ADDRESS, 'xrpl_testnet', 'xrpl');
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
                <p className="mt-1 text-xs font-medium text-emerald-400">
                  XRPL Testnet &bull; Live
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

      {/* Section 1: Load Capital */}
      <div className="rounded-lg border border-border bg-card">
        <div className="flex items-center gap-2 border-b border-border px-5 py-3">
          <DollarSign className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">
            Load Capital
          </h3>
        </div>
        <div className="p-5">
          {poolsLoading ? (
            <div className="flex items-center justify-center gap-2 py-6 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading pools...
            </div>
          ) : pools.length === 0 ? (
            <div className="py-6 text-center text-sm text-muted-foreground">
              No pools available. Create a pool first.
            </div>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Pool
                </label>
                <select
                  value={depositPoolId}
                  onChange={(e) => setDepositPoolId(e.target.value)}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                >
                  <option value="">Select a pool...</option>
                  {pools.map((pool) => (
                    <option key={pool.id} value={pool.id}>
                      {pool.name} ({pool.coverageType} - {pool.currency})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Amount (RLUSD)
                </label>
                <input
                  type="number"
                  value={depositAmount}
                  onChange={(e) => setDepositAmount(Number(e.target.value))}
                  min={1}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
              </div>
              <button
                onClick={handleDeposit}
                disabled={!depositPoolId || depositAmount <= 0 || recordDeposit.isPending}
                className="flex items-center gap-2 rounded-lg bg-primary px-6 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {recordDeposit.isPending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Layers className="h-4 w-4" />
                )}
                {recordDeposit.isPending ? 'Depositing...' : 'Deposit'}
              </button>
              {recordDeposit.isSuccess && (
                <p className="text-sm text-emerald-400">
                  Deposit recorded successfully.
                </p>
              )}
              {recordDeposit.isError && (
                <p className="text-sm text-red-400">
                  Deposit failed. Please try again.
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Section 2: My Policies */}
      <div className="rounded-lg border border-border bg-card">
        <div className="flex items-center gap-2 border-b border-border px-5 py-3">
          <ShieldCheck className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">
            My Policies
          </h3>
          <span className="ml-auto text-xs text-muted-foreground">
            {policies.length} total
          </span>
        </div>
        <div className="divide-y divide-border">
          {policiesLoading ? (
            <div className="flex items-center justify-center gap-2 px-5 py-8 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading policies...
            </div>
          ) : policies.length === 0 ? (
            <div className="px-5 py-8 text-center text-sm text-muted-foreground">
              No policies yet. Visit{' '}
              <button
                onClick={() => router.push('/underwrite')}
                className="text-primary underline hover:text-primary/80"
              >
                Underwrite
              </button>{' '}
              to purchase coverage.
            </div>
          ) : (
            policies.map((policy) => (
              <div key={policy.id} className="px-5 py-4">
                <div className="flex items-start justify-between">
                  <div className="space-y-1">
                    <p className="text-sm font-medium text-foreground">
                      {policy.airline} {policy.flightNumber}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {policy.origin} &rarr; {policy.destination} &middot;{' '}
                      {policy.departureDate}
                    </p>
                    <div className="flex items-center gap-4 text-xs text-muted-foreground">
                      <span>
                        Premium:{' '}
                        <span className="font-mono text-foreground">
                          {policy.premiumPaid.toFixed(2)} RLUSD
                        </span>
                      </span>
                      <span>
                        Payout:{' '}
                        <span className="font-mono text-emerald-400">
                          {policy.payoutAmount.toFixed(2)} RLUSD
                        </span>
                      </span>
                    </div>
                    {policy.premiumTxHash && (
                      <p className="font-mono text-xs text-muted-foreground">
                        Tx: {truncateAddress(policy.premiumTxHash, 8)}
                        <a
                          href={`https://testnet.xrpl.org/transactions/${policy.premiumTxHash}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="ml-1.5 inline-block text-muted-foreground hover:text-primary"
                          title="View on XRPL Explorer"
                        >
                          <ExternalLink className="inline h-3 w-3" />
                        </a>
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <StatusBadge status={policy.status} />
                    <span className="text-xs text-muted-foreground">
                      {formatDateTime(new Date(policy.createdAt))}
                    </span>
                    {policy.status === 'active' && (
                      <button
                        onClick={() => router.push('/claims')}
                        className="flex items-center gap-1.5 rounded-md border border-amber-500/30 px-3 py-1.5 text-xs font-medium text-amber-400 hover:bg-amber-500/10"
                      >
                        <AlertTriangle className="h-3 w-3" />
                        File Claim
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Section 3: My Claims */}
      <div className="rounded-lg border border-border bg-card">
        <div className="flex items-center gap-2 border-b border-border px-5 py-3">
          <AlertTriangle className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">
            My Claims
          </h3>
          <span className="ml-auto text-xs text-muted-foreground">
            {claims.length} total
          </span>
        </div>
        <div className="divide-y divide-border">
          {claimsLoading ? (
            <div className="flex items-center justify-center gap-2 px-5 py-8 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading claims...
            </div>
          ) : claims.length === 0 ? (
            <div className="px-5 py-8 text-center text-sm text-muted-foreground">
              No claims filed.
            </div>
          ) : (
            claims.map((claim) => (
              <div key={claim.id} className="px-5 py-4">
                <div className="flex items-start justify-between">
                  <div className="space-y-1">
                    <p className="text-sm text-muted-foreground">
                      Policy:{' '}
                      <span className="font-mono text-foreground">
                        {truncateAddress(claim.policyId, 8)}
                      </span>
                    </p>
                    <div className="flex items-center gap-3 text-xs">
                      <span className="flex items-center gap-1">
                        Trigger:{' '}
                        {claim.triggerMet ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                        ) : (
                          <Circle className="h-3.5 w-3.5 fill-zinc-500 text-zinc-500" />
                        )}
                      </span>
                      <span className="text-muted-foreground">
                        Payout:{' '}
                        <span className="font-mono text-emerald-400">
                          {claim.payoutAmount.toFixed(2)} RLUSD
                        </span>
                      </span>
                    </div>
                    {claim.triggerReason && (
                      <p className="text-xs text-muted-foreground">
                        {claim.triggerReason}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-col items-end gap-2">
                    <StatusBadge status={claim.status} />
                    <span className="text-xs text-muted-foreground">
                      {formatDateTime(new Date(claim.createdAt))}
                    </span>
                  </div>
                </div>
                {claim.memoMarkdown && (
                  <div className="mt-2">
                    <button
                      onClick={() =>
                        setExpandedMemo(
                          expandedMemo === claim.id ? null : claim.id,
                        )
                      }
                      className="flex items-center gap-1 text-xs font-medium text-primary hover:text-primary/80"
                    >
                      {expandedMemo === claim.id ? (
                        <ChevronUp className="h-3 w-3" />
                      ) : (
                        <ChevronDown className="h-3 w-3" />
                      )}
                      {expandedMemo === claim.id ? 'Hide Memo' : 'View Memo'}
                    </button>
                    {expandedMemo === claim.id && (
                      <div className="mt-2 rounded-md bg-muted/50 p-3 text-xs text-muted-foreground whitespace-pre-wrap">
                        {claim.memoMarkdown}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
