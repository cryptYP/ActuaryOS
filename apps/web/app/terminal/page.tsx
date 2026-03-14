'use client';

import { useState } from 'react';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { MemoPanel } from '@/components/ui/memo-panel';
import { Gauge } from '@/components/ui/gauge';
import { useReserveQuote, useReserveRebalance, useExecutionsList } from '@/lib/hooks/use-reserve';
import { formatCurrency, formatCompact, formatPercent, formatDateTime } from '@/lib/utils';
import {
  Landmark,
  Lock,
  ShieldAlert,
  TrendingUp,
  ArrowDownToLine,
  ArrowUpFromLine,
  RefreshCw,
  Loader2,
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
} from 'lucide-react';

type TabType = 'deploy' | 'unwind' | 'rebalance';
type Strategy = 'conservative' | 'balanced' | 'aggressive';

// Placeholder reserve values displayed until a pool selector is added.
// TODO: Replace with real data fetched from the selected pool's reserve account.
const MOCK_RESERVE = {
  availableCapital: 480000,
  lockedLiabilities: 120000,
  reserveFloor: 100000,
  surplus: 380000,
  activePolicies: 24,
  reserveRatio: 4.0,
};

// Placeholder scenario data displayed until a pool selector is added.
// TODO: Replace with real stress-test results from the selected pool.
const MOCK_SCENARIOS = [
  { severity: 'Normal', loss: 15000, solvency: 3.8, status: 'ok' },
  { severity: 'Moderate', loss: 45000, solvency: 2.1, status: 'ok' },
  { severity: 'Severe', loss: 120000, solvency: 0.8, status: 'warning' },
  { severity: 'Black Swan', loss: 300000, solvency: -0.2, status: 'critical' },
];

export default function TerminalPage() {
  const [activeTab, setActiveTab] = useState<TabType>('deploy');
  const [strategy, setStrategy] = useState<Strategy>('conservative');
  const [amount, setAmount] = useState<number>(50000);
  const [quoteResult, setQuoteResult] = useState<any>(null);

  const reserveQuote = useReserveQuote();
  const rebalance = useReserveRebalance();
  const { data: executionsData } = useExecutionsList();

  const handleGetQuote = async () => {
    const result = await reserveQuote.mutateAsync({
      poolId: '00000000-0000-0000-0000-000000000001',
      action: activeTab,
      notional: amount,
    });
    setQuoteResult(result);
  };

  const handleExecute = async () => {
    if (!quoteResult?.quoteId) return;
    await rebalance.mutateAsync({
      rebalanceIntentId: quoteResult.quoteId,
      confirm: true,
    });
  };

  const tabs: { key: TabType; label: string; icon: React.ReactNode }[] = [
    { key: 'deploy', label: 'Deploy', icon: <ArrowDownToLine className="h-4 w-4" /> },
    { key: 'unwind', label: 'Unwind', icon: <ArrowUpFromLine className="h-4 w-4" /> },
    { key: 'rebalance', label: 'Rebalance', icon: <RefreshCw className="h-4 w-4" /> },
  ];

  return (
    <div className="grid gap-6 lg:grid-cols-4">
      {/* Left: Reserve Overview */}
      <div className="space-y-4">
        <div className="rounded-lg border border-border bg-card p-4">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-foreground">
            <Landmark className="h-4 w-4 text-primary" />
            Reserve Overview
          </h3>
          <Gauge
            value={MOCK_RESERVE.reserveRatio}
            max={5}
            label="Reserve Ratio"
            className="mb-4"
          />
          <div className="space-y-3">
            <div className="rounded-md bg-muted/50 p-3">
              <p className="text-xs text-muted-foreground">Available Capital</p>
              <p className="text-lg font-bold text-emerald-400">
                {formatCompact(MOCK_RESERVE.availableCapital)}
              </p>
            </div>
            <div className="rounded-md bg-muted/50 p-3">
              <p className="text-xs text-muted-foreground">Locked Liabilities</p>
              <p className="text-lg font-bold text-amber-400">
                {formatCompact(MOCK_RESERVE.lockedLiabilities)}
              </p>
            </div>
            <div className="rounded-md bg-muted/50 p-3">
              <p className="text-xs text-muted-foreground">Reserve Floor</p>
              <p className="text-lg font-bold text-foreground">
                {formatCompact(MOCK_RESERVE.reserveFloor)}
              </p>
            </div>
            <div className="rounded-md bg-muted/50 p-3">
              <p className="text-xs text-muted-foreground">Surplus Capital</p>
              <p className="text-lg font-bold text-primary">
                {formatCompact(MOCK_RESERVE.surplus)}
              </p>
            </div>
          </div>
          <div className="mt-4 flex items-center justify-between rounded-md bg-primary/10 px-3 py-2">
            <span className="text-xs text-muted-foreground">Active Policies</span>
            <span className="text-sm font-bold text-primary">
              {MOCK_RESERVE.activePolicies}
            </span>
          </div>
        </div>
      </div>

      {/* Center: Operations */}
      <div className="space-y-4 lg:col-span-2">
        {/* Tab bar */}
        <div className="flex rounded-lg border border-border bg-card p-1">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => {
                setActiveTab(tab.key);
                setQuoteResult(null);
              }}
              className={`flex flex-1 items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                activeTab === tab.key
                  ? 'bg-primary/10 text-primary'
                  : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>

        {/* Strategy selector */}
        <div className="rounded-lg border border-border bg-card p-4">
          <label className="mb-2 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
            Strategy
          </label>
          <div className="grid grid-cols-3 gap-2">
            {(['conservative', 'balanced', 'aggressive'] as Strategy[]).map(
              (s) => (
                <button
                  key={s}
                  onClick={() => setStrategy(s)}
                  className={`rounded-md border px-3 py-2 text-sm font-medium capitalize transition-colors ${
                    strategy === s
                      ? 'border-primary bg-primary/10 text-primary'
                      : 'border-border text-muted-foreground hover:border-primary/30'
                  }`}
                >
                  {s}
                </button>
              ),
            )}
          </div>

          <div className="mt-4">
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Amount
            </label>
            <input
              type="number"
              value={amount}
              onChange={(e) => setAmount(Number(e.target.value))}
              min={1000}
              step={1000}
              className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
            />
          </div>

          <button
            onClick={handleGetQuote}
            disabled={reserveQuote.isPending}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
          >
            {reserveQuote.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Getting Quote...
              </>
            ) : (
              'Get Quote'
            )}
          </button>

          {reserveQuote.isError && (
            <p className="mt-2 rounded-md bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {reserveQuote.error.message}
            </p>
          )}
        </div>

        {/* Quote result */}
        {quoteResult && (
          <div className="rounded-lg border border-border bg-card p-4 space-y-3">
            <h3 className="text-sm font-semibold text-foreground">Quote Details</h3>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-md bg-muted/50 p-3">
                <p className="text-xs text-muted-foreground">Notional</p>
                <p className="font-mono text-sm font-bold text-foreground">
                  {formatCurrency(quoteResult.quotedNotional)}
                </p>
              </div>
              <div className="rounded-md bg-muted/50 p-3">
                <p className="text-xs text-muted-foreground">Est. Cost</p>
                <p className="font-mono text-sm font-bold text-foreground">
                  {formatCurrency(quoteResult.estimatedCost)}
                </p>
              </div>
              <div className="rounded-md bg-muted/50 p-3">
                <p className="text-xs text-muted-foreground">Slippage</p>
                <p className="font-mono text-sm font-bold text-foreground">
                  {formatPercent(quoteResult.estimatedSlippage)}
                </p>
              </div>
              <div className="rounded-md bg-muted/50 p-3">
                <p className="text-xs text-muted-foreground">Post-Action Ratio</p>
                <p className="font-mono text-sm font-bold text-foreground">
                  {quoteResult.postActionReserveRatio?.toFixed(2)}x
                </p>
              </div>
            </div>

            {quoteResult.liquidityWarning && (
              <div className="flex items-center gap-2 rounded-md bg-amber-500/10 px-3 py-2">
                <AlertTriangle className="h-4 w-4 text-amber-400" />
                <span className="text-xs text-amber-400">
                  {quoteResult.liquidityWarning}
                </span>
              </div>
            )}

            <div className="flex items-center justify-between rounded-md bg-muted/50 p-3">
              <span className="text-xs text-muted-foreground">
                Post-Action Solvency Buffer
              </span>
              <span className="font-mono text-sm font-bold text-primary">
                {quoteResult.postActionSolvencyBuffer?.toFixed(2)}x
              </span>
            </div>

            <button
              onClick={handleExecute}
              disabled={rebalance.isPending}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-primary bg-primary/10 px-4 py-3 text-sm font-semibold text-primary transition-colors hover:bg-primary/20 disabled:opacity-50"
            >
              {rebalance.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Executing...
                </>
              ) : rebalance.isSuccess ? (
                <>
                  <CheckCircle2 className="h-4 w-4" />
                  Executed
                </>
              ) : (
                `Execute ${activeTab.charAt(0).toUpperCase() + activeTab.slice(1)}`
              )}
            </button>
          </div>
        )}
      </div>

      {/* Right: AI Memo + Scenarios + History */}
      <div className="space-y-4">
        {/* AI Memo */}
        <MemoPanel
          content={
            quoteResult?.rationale ??
            '## Reserve Health\n\nGenerate a reserve operation quote to see AI analysis of the proposed action and its impact on solvency metrics.'
          }
          title="AI Reserve Memo"
        />

        {/* Scenario stress cards */}
        <div className="rounded-lg border border-border bg-card p-4">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
            <ShieldAlert className="h-4 w-4 text-primary" />
            Stress Scenarios
          </h3>
          <div className="space-y-2">
            {MOCK_SCENARIOS.map((scenario) => (
              <div
                key={scenario.severity}
                className="flex items-center justify-between rounded-md bg-muted/50 p-2.5"
              >
                <div>
                  <p className="text-xs font-medium text-foreground">
                    {scenario.severity}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Loss: {formatCompact(scenario.loss)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-foreground">
                    {scenario.solvency.toFixed(1)}x
                  </span>
                  {scenario.status === 'ok' ? (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                  ) : scenario.status === 'warning' ? (
                    <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5 text-red-400" />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Execution history */}
        <div className="rounded-lg border border-border bg-card p-4">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
            <Activity className="h-4 w-4 text-primary" />
            Execution History
          </h3>
          {executionsData?.executions && executionsData.executions.length > 0 ? (
            <div className="space-y-2">
              {(executionsData.executions as any[]).slice(0, 5).map((ex: any) => (
                <div
                  key={ex.id}
                  className="flex items-center justify-between rounded-md bg-muted/50 p-2.5"
                >
                  <div>
                    <p className="font-mono text-xs text-foreground">
                      {formatCurrency(Number(ex.executedNotional))}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {formatDateTime(ex.createdAt)}
                    </p>
                  </div>
                  <StatusBadge status={ex.status} />
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">No executions yet</p>
          )}
        </div>
      </div>
    </div>
  );
}
