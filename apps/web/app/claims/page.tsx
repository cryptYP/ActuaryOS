'use client';

import { useState } from 'react';
import { useClaimsList } from '@/lib/hooks/use-claims';
import { useSimulateTrigger } from '@/lib/hooks/use-triggers';
import { StatusBadge } from '@/components/ui/status-badge';
import { MemoPanel } from '@/components/ui/memo-panel';
import { Timeline } from '@/components/ui/timeline';
import { formatCurrency, formatDateTime } from '@/lib/utils';
import {
  AlertTriangle,
  Clock,
  XCircle,
  CloudRain,
  Plane,
  Loader2,
  ChevronDown,
  ChevronRight,
  CheckCircle2,
  Zap,
} from 'lucide-react';

const QUICK_TRIGGERS = [
  {
    label: '45-min Delay',
    icon: <Clock className="h-4 w-4" />,
    data: { flightNumber: 'UA 1234', departureDate: '2026-03-20', delayMinutes: 45 },
  },
  {
    label: 'Cancellation',
    icon: <XCircle className="h-4 w-4" />,
    data: { flightNumber: 'DL 789', departureDate: '2026-03-20', delayMinutes: 999 },
  },
  {
    label: 'On-Time',
    icon: <CheckCircle2 className="h-4 w-4" />,
    data: { flightNumber: 'AA 456', departureDate: '2026-03-20', delayMinutes: 0 },
  },
  {
    label: 'Weather Cluster',
    icon: <CloudRain className="h-4 w-4" />,
    data: { flightNumber: 'SW 321', departureDate: '2026-03-20', delayMinutes: 120 },
  },
];

export default function ClaimsPage() {
  const [expandedClaimId, setExpandedClaimId] = useState<string | null>(null);
  const [triggerResult, setTriggerResult] = useState<any>(null);

  const { data: claimsData } = useClaimsList();
  const simulateTrigger = useSimulateTrigger();

  const claims = claimsData?.claims ?? [];

  const handleSimulate = async (data: {
    flightNumber: string;
    departureDate: string;
    delayMinutes: number;
  }) => {
    const result = await simulateTrigger.mutateAsync(data);
    setTriggerResult(result);
  };

  return (
    <div className="space-y-6">
      {/* Trigger simulator bar */}
      <div className="rounded-lg border border-border bg-card p-4">
        <div className="mb-3 flex items-center gap-2">
          <Zap className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">
            Trigger Simulator
          </h3>
        </div>
        <div className="flex flex-wrap gap-2">
          {QUICK_TRIGGERS.map((trigger) => (
            <button
              key={trigger.label}
              onClick={() => handleSimulate(trigger.data)}
              disabled={simulateTrigger.isPending}
              className="flex items-center gap-2 rounded-md border border-border bg-muted/50 px-4 py-2 text-sm font-medium text-foreground transition-colors hover:border-primary/40 hover:bg-muted disabled:opacity-50"
            >
              {trigger.icon}
              {trigger.label}
            </button>
          ))}
          {simulateTrigger.isPending && (
            <div className="flex items-center gap-2 px-3 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              Simulating...
            </div>
          )}
        </div>
        {triggerResult && (
          <div className="mt-3 flex items-center gap-4 rounded-md bg-primary/5 px-4 py-2 text-sm">
            <span className="text-muted-foreground">
              Flight: <strong className="text-foreground">{triggerResult.flightNumber}</strong>
            </span>
            <span className="text-muted-foreground">
              Delay: <strong className="text-foreground">{triggerResult.actualDelayMinutes}min</strong>
            </span>
            <StatusBadge status={triggerResult.outcome} />
            <span className="text-muted-foreground">
              Policies affected: <strong className="text-foreground">{triggerResult.affectedPolicies}</strong>
            </span>
            <span className="text-muted-foreground">
              Claims created: <strong className="text-foreground">{triggerResult.claimsCreated}</strong>
            </span>
          </div>
        )}
      </div>

      {/* Claims table */}
      <div className="rounded-lg border border-border bg-card">
        <div className="border-b border-border px-5 py-3">
          <h3 className="text-sm font-semibold text-foreground">
            Claims ({claims.length})
          </h3>
        </div>
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/50">
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                &nbsp;
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Policy
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Flight
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Delay
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Trigger Met
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Payout
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Status
              </th>
              <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Date
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {claims.length === 0 && (
              <tr>
                <td colSpan={8} className="px-4 py-12 text-center text-sm text-muted-foreground">
                  No claims yet. Use the Trigger Simulator above to create claims, or underwrite a policy first.
                </td>
              </tr>
            )}
            {(claims as any[]).map((claim: any) => (
              <>
                <tr
                  key={claim.id}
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
                  <td className="px-4 py-3 font-mono text-xs">
                    {(claim.policyId as string).slice(0, 8)}...
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-1.5">
                      <Plane className="h-3.5 w-3.5 text-muted-foreground" />
                      {claim.flightNumber ?? 'N/A'}
                    </div>
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {claim.delay ?? claim.actualDelayMinutes ?? '?'}min
                  </td>
                  <td className="px-4 py-3">
                    {claim.triggerMet ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <XCircle className="h-4 w-4 text-red-400" />
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono">
                    {formatCurrency(claim.payoutAmount)}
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
                    <td colSpan={8} className="bg-muted/20 px-8 py-4">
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
                                label: 'Trigger event received',
                                timestamp: formatDateTime(claim.createdAt),
                              },
                              {
                                id: '2',
                                label: 'Claim auto-evaluated',
                                timestamp: formatDateTime(claim.createdAt),
                                detail: claim.triggerMet
                                  ? 'Trigger condition met'
                                  : 'Trigger condition not met',
                              },
                              ...(claim.triggerMet
                                ? [
                                    {
                                      id: '3',
                                      label: 'Payout intent created',
                                      timestamp: formatDateTime(claim.createdAt),
                                      detail: formatCurrency(claim.payoutAmount),
                                    },
                                    ...(claim.status === 'paid'
                                      ? [
                                          {
                                            id: '4',
                                            label: 'Settlement confirmed',
                                            timestamp: formatDateTime(
                                              claim.createdAt,
                                            ),
                                            detail: 'XRPL payment confirmed',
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
              </>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
