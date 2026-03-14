'use client';

import React, { useState } from 'react';
import { useClaimsList } from '@/lib/hooks/use-claims';
import { usePoliciesList } from '@/lib/hooks/use-policies';
import { useSimulateTrigger } from '@/lib/hooks/use-triggers';
import { StatusBadge } from '@/components/ui/status-badge';
import { MemoPanel } from '@/components/ui/memo-panel';
import { Timeline } from '@/components/ui/timeline';
import { MetricCard } from '@/components/ui/metric-card';
import { formatCurrency, formatDateTime } from '@/lib/utils';
import {
  AlertTriangle,
  CheckCircle2,
  XCircle,
  FileText,
  Loader2,
  ChevronDown,
  ChevronRight,
  Zap,
  Shield,
  DollarSign,
  Clock,
  Plane,
  Activity,
} from 'lucide-react';

export default function ClaimsPage() {
  const [expandedClaimId, setExpandedClaimId] = useState<string | null>(null);
  const [showFileForm, setShowFileForm] = useState(false);
  const [selectedPolicyId, setSelectedPolicyId] = useState('');
  const [delayMinutes, setDelayMinutes] = useState(60);
  const [fileResult, setFileResult] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');

  const { data: claimsData, isLoading: claimsLoading } = useClaimsList(
    statusFilter ? { status: statusFilter } : undefined,
  );
  const { data: policiesData } = usePoliciesList();
  const simulateTrigger = useSimulateTrigger();

  const claims = claimsData?.claims ?? [];
  const policies = policiesData?.policies ?? [];
  const activePolicies = policies.filter((p) => p.status === 'active');

  // Compute stats
  const totalClaims = claims.length;
  const approvedClaims = claims.filter((c: any) => c.triggerMet).length;
  const declinedClaims = claims.filter((c: any) => !c.triggerMet).length;
  const totalPayouts = claims
    .filter((c: any) => c.triggerMet)
    .reduce((sum: number, c: any) => sum + Number(c.payoutAmount), 0);

  const handleFileClaim = async () => {
    if (!selectedPolicyId) return;
    setFileResult(null);

    // Find the policy to use its flight number and departure date
    const policy = policies.find((p) => p.id === selectedPolicyId) as any;
    if (!policy) return;

    try {
      const result = await simulateTrigger.mutateAsync({
        flightNumber: policy.flightNumber,
        departureDate: policy.departureDate,
        delayMinutes,
      });
      setFileResult(result);
      setShowFileForm(false);
    } catch (e: any) {
      setFileResult({ error: e.message });
    }
  };

  // Build a lookup of policyId -> policy for inline display
  const policyMap = new Map(policies.map((p) => [p.id, p]));

  return (
    <div className="space-y-6">
      {/* Stats row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard
          title="Total Claims"
          value={String(totalClaims)}
          icon={<FileText className="h-5 w-5" />}
        />
        <MetricCard
          title="Approved"
          value={String(approvedClaims)}
          icon={<CheckCircle2 className="h-5 w-5" />}
        />
        <MetricCard
          title="Declined"
          value={String(declinedClaims)}
          icon={<XCircle className="h-5 w-5" />}
        />
        <MetricCard
          title="Total Payouts"
          value={formatCurrency(totalPayouts)}
          icon={<DollarSign className="h-5 w-5" />}
        />
      </div>

      {/* File a Claim + Activity row */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* File a Claim */}
        <div className="lg:col-span-2 rounded-lg border border-border bg-card">
          <div className="flex items-center justify-between border-b border-border px-5 py-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-primary" />
              <h3 className="text-sm font-semibold text-foreground">
                File a Claim
              </h3>
            </div>
            <button
              onClick={() => setShowFileForm(!showFileForm)}
              className="rounded-md border border-border px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted/50 transition-colors"
            >
              {showFileForm ? 'Cancel' : 'New Claim'}
            </button>
          </div>

          {showFileForm ? (
            <div className="p-5 space-y-4">
              {activePolicies.length === 0 ? (
                <div className="py-6 text-center text-sm text-muted-foreground">
                  No active policies to file claims against. Purchase a policy first in{' '}
                  <a href="/underwrite" className="text-primary underline">
                    Underwrite
                  </a>
                  .
                </div>
              ) : (
                <>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                      Select Policy
                    </label>
                    <div className="space-y-2">
                      {activePolicies.map((policy: any) => (
                        <button
                          key={policy.id}
                          onClick={() => setSelectedPolicyId(policy.id)}
                          className={`w-full rounded-lg border p-3 text-left transition-colors ${
                            selectedPolicyId === policy.id
                              ? 'border-primary bg-primary/5'
                              : 'border-border hover:border-primary/30 hover:bg-muted/30'
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-3">
                              <div className={`rounded-md p-1.5 ${
                                selectedPolicyId === policy.id
                                  ? 'bg-primary/10 text-primary'
                                  : 'bg-muted text-muted-foreground'
                              }`}>
                                <Plane className="h-4 w-4" />
                              </div>
                              <div>
                                <p className="text-sm font-medium text-foreground">
                                  {policy.flightNumber}
                                </p>
                                <p className="text-xs text-muted-foreground">
                                  {policy.airline} &middot; {policy.origin} &rarr; {policy.destination} &middot; {policy.departureDate}
                                </p>
                              </div>
                            </div>
                            <div className="text-right">
                              <p className="font-mono text-sm font-semibold text-emerald-500">
                                {formatCurrency(Number(policy.payoutAmount))}
                              </p>
                              <p className="text-xs text-muted-foreground">
                                Threshold: {policy.triggerThresholdMinutes}min
                              </p>
                            </div>
                          </div>
                        </button>
                      ))}
                    </div>
                  </div>

                  {selectedPolicyId && (
                    <>
                      <div>
                        <label className="mb-1.5 flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                          <Clock className="h-3 w-3" />
                          Actual Delay (minutes)
                        </label>
                        <input
                          type="number"
                          value={delayMinutes}
                          onChange={(e) => setDelayMinutes(Number(e.target.value))}
                          min={0}
                          max={999}
                          className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                        />
                        {(() => {
                          const policy = policies.find((p) => p.id === selectedPolicyId) as any;
                          if (!policy) return null;
                          const threshold = policy.triggerThresholdMinutes;
                          const met = delayMinutes >= threshold;
                          return (
                            <div className={`mt-2 flex items-center gap-2 rounded-md px-3 py-2 text-xs ${
                              met
                                ? 'bg-emerald-500/10 text-emerald-400'
                                : 'bg-amber-500/10 text-amber-400'
                            }`}>
                              {met ? (
                                <CheckCircle2 className="h-3.5 w-3.5" />
                              ) : (
                                <AlertTriangle className="h-3.5 w-3.5" />
                              )}
                              {met
                                ? `Trigger will be met (${delayMinutes}min >= ${threshold}min threshold)`
                                : `Trigger will NOT be met (${delayMinutes}min < ${threshold}min threshold)`}
                            </div>
                          );
                        })()}
                      </div>

                      <button
                        onClick={handleFileClaim}
                        disabled={simulateTrigger.isPending}
                        className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
                      >
                        {simulateTrigger.isPending ? (
                          <>
                            <Loader2 className="h-4 w-4 animate-spin" />
                            Filing Claim...
                          </>
                        ) : (
                          <>
                            <Zap className="h-4 w-4" />
                            File Claim & Trigger Evaluation
                          </>
                        )}
                      </button>
                    </>
                  )}
                </>
              )}
            </div>
          ) : (
            <div className="p-5">
              {fileResult && !fileResult.error ? (
                <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                    <p className="text-sm font-semibold text-emerald-400">Claim Filed Successfully</p>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs text-muted-foreground">Flight</p>
                      <p className="font-mono text-sm font-bold text-foreground">{fileResult.flightNumber}</p>
                    </div>
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs text-muted-foreground">Delay</p>
                      <p className="font-mono text-sm font-bold text-foreground">{fileResult.actualDelayMinutes} min</p>
                    </div>
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs text-muted-foreground">Outcome</p>
                      <StatusBadge status={fileResult.outcome} />
                    </div>
                    <div className="rounded-md bg-muted/50 p-3">
                      <p className="text-xs text-muted-foreground">Claims Created</p>
                      <p className="font-mono text-sm font-bold text-foreground">{fileResult.claimsCreated}</p>
                    </div>
                  </div>
                </div>
              ) : fileResult?.error ? (
                <div className="rounded-lg border border-red-500/20 bg-red-500/5 p-4">
                  <p className="text-sm text-red-400">{fileResult.error}</p>
                </div>
              ) : (
                <div className="flex items-center gap-4 py-4">
                  <div className="rounded-lg bg-muted p-3">
                    <Shield className="h-6 w-6 text-muted-foreground" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      File a claim against an active policy
                    </p>
                    <p className="text-xs text-muted-foreground">
                      Click &ldquo;New Claim&rdquo; to select a policy and enter the event delay. The system will
                      automatically evaluate the trigger, generate an AI memo, and create a payout intent if approved.
                    </p>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Activity Feed */}
        <div className="rounded-lg border border-border bg-card">
          <div className="flex items-center gap-2 border-b border-border px-5 py-3">
            <Activity className="h-4 w-4 text-primary" />
            <h3 className="text-sm font-semibold text-foreground">
              Recent Activity
            </h3>
          </div>
          <div className="divide-y divide-border/50">
            {claims.length === 0 ? (
              <div className="px-5 py-8 text-center text-sm text-muted-foreground">
                No claim activity yet
              </div>
            ) : (
              claims.slice(0, 8).map((claim: any) => {
                const policy = policyMap.get(claim.policyId) as any;
                return (
                  <div key={claim.id} className="px-5 py-3 hover:bg-muted/30 transition-colors">
                    <div className="flex items-start gap-3">
                      <div className={`mt-0.5 rounded-full p-1 ${
                        claim.triggerMet ? 'bg-emerald-500/10' : 'bg-red-500/10'
                      }`}>
                        {claim.triggerMet ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                        ) : (
                          <XCircle className="h-3.5 w-3.5 text-red-400" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm text-foreground">
                          <span className="font-medium">
                            {claim.triggerMet ? 'Claim approved' : 'Claim declined'}
                          </span>
                          {policy && (
                            <span className="text-muted-foreground">
                              {' '}&middot; {policy.flightNumber}
                            </span>
                          )}
                        </p>
                        <div className="flex items-center gap-2 mt-0.5">
                          {claim.triggerMet && (
                            <span className="font-mono text-xs text-emerald-400">
                              +{formatCurrency(claim.payoutAmount)}
                            </span>
                          )}
                          <span className="text-xs text-muted-foreground">
                            {formatDateTime(claim.createdAt)}
                          </span>
                        </div>
                      </div>
                      <StatusBadge status={claim.status} />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* Claims list with filters */}
      <div className="rounded-lg border border-border bg-card">
        <div className="flex items-center justify-between border-b border-border px-5 py-3">
          <h3 className="text-sm font-semibold text-foreground">
            All Claims ({claims.length})
          </h3>
          <div className="flex items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-md border border-border bg-background px-2.5 py-1.5 text-xs text-foreground outline-none focus:border-primary"
            >
              <option value="">All Statuses</option>
              <option value="approved">Approved</option>
              <option value="declined">Declined</option>
              <option value="paid">Paid</option>
              <option value="pending">Pending</option>
            </select>
          </div>
        </div>

        {claimsLoading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-sm text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading claims...
          </div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/50">
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  &nbsp;
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Policy / Flight
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Route
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Trigger
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Payout
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Filed
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {claims.length === 0 ? (
                <tr>
                  <td
                    colSpan={7}
                    className="px-5 py-12 text-center text-sm text-muted-foreground"
                  >
                    No claims yet. Click &ldquo;New Claim&rdquo; above to file your first claim.
                  </td>
                </tr>
              ) : (
                (claims as any[]).map((claim: any) => {
                  const policy = policyMap.get(claim.policyId) as any;
                  return (
                    <React.Fragment key={claim.id}>
                      <tr
                        className="cursor-pointer transition-colors hover:bg-muted/30"
                        onClick={() =>
                          setExpandedClaimId(
                            expandedClaimId === claim.id ? null : claim.id,
                          )
                        }
                      >
                        <td className="px-4 py-3">
                          {expandedClaimId === claim.id ? (
                            <ChevronDown className="h-4 w-4 text-muted-foreground" />
                          ) : (
                            <ChevronRight className="h-4 w-4 text-muted-foreground" />
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <div>
                            <p className="text-sm font-medium text-foreground">
                              {policy?.flightNumber ?? claim.policyId.slice(0, 8)}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {policy?.airline ?? 'Unknown'}
                            </p>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {policy
                            ? `${policy.origin} → ${policy.destination}`
                            : 'N/A'}
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-1.5">
                            {claim.triggerMet ? (
                              <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                            ) : (
                              <XCircle className="h-4 w-4 text-red-400" />
                            )}
                            <span className="text-xs text-muted-foreground">
                              {claim.triggerMet ? 'Met' : 'Not met'}
                            </span>
                          </div>
                        </td>
                        <td className="px-4 py-3 font-mono text-sm">
                          {claim.triggerMet ? (
                            <span className="text-emerald-400">
                              {formatCurrency(claim.payoutAmount)}
                            </span>
                          ) : (
                            <span className="text-muted-foreground">$0.00</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge status={claim.status} />
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground">
                          {formatDateTime(claim.createdAt)}
                        </td>
                      </tr>
                      {expandedClaimId === claim.id && (
                        <tr key={`${claim.id}-expanded`}>
                          <td colSpan={7} className="bg-muted/20 px-8 py-4">
                            <div className="grid gap-4 lg:grid-cols-2">
                              <div>
                                <p className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                                  Trigger Reason
                                </p>
                                <p className="text-sm text-foreground">
                                  {claim.triggerReason}
                                </p>
                                {claim.memoMarkdown && (
                                  <div className="mt-3">
                                    <MemoPanel
                                      content={claim.memoMarkdown}
                                      title="AI Claim Memo"
                                    />
                                  </div>
                                )}
                              </div>
                              <div>
                                <p className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                                  Payout Timeline
                                </p>
                                <Timeline
                                  events={[
                                    {
                                      id: '1',
                                      label: 'Claim filed',
                                      timestamp: formatDateTime(claim.createdAt),
                                      detail: policy?.flightNumber
                                        ? `Policy: ${policy.flightNumber}`
                                        : undefined,
                                    },
                                    {
                                      id: '2',
                                      label: 'Trigger evaluated',
                                      timestamp: formatDateTime(claim.createdAt),
                                      detail: claim.triggerMet
                                        ? 'Trigger condition met — payout approved'
                                        : 'Trigger condition not met — claim declined',
                                    },
                                    ...(claim.triggerMet
                                      ? [
                                          {
                                            id: '3',
                                            label: 'Payout intent created',
                                            timestamp: formatDateTime(
                                              claim.createdAt,
                                            ),
                                            detail: `${formatCurrency(claim.payoutAmount)} RLUSD`,
                                          },
                                          ...(claim.status === 'paid'
                                            ? [
                                                {
                                                  id: '4',
                                                  label: 'Settlement confirmed',
                                                  timestamp: formatDateTime(
                                                    claim.createdAt,
                                                  ),
                                                  detail: 'On-chain settlement complete',
                                                },
                                              ]
                                            : []),
                                        ]
                                      : []),
                                  ]}
                                />
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })
              )}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
