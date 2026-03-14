'use client';

import { useState } from 'react';
import { useAuditLogs } from '@/lib/hooks/use-audit';
import { StatusBadge } from '@/components/ui/status-badge';
import { formatDateTime } from '@/lib/utils';
import {
  ScrollText,
  Filter,
  Loader2,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

const EVENT_TYPES = [
  'All',
  'pool.created',
  'deposit.confirmed',
  'quote.generated',
  'quote.accepted',
  'policy.issued',
  'trigger.ingested',
  'claim.evaluated',
  'claim.approved',
  'payout.created',
  'payout.confirmed',
  'reserve.quoted',
  'reserve.executed',
  'ai.memo.generated',
];

const ENTITY_TYPES = [
  'All',
  'Pool',
  'CapitalDeposit',
  'PolicyQuote',
  'Policy',
  'TriggerEvent',
  'Claim',
  'PayoutIntent',
  'ReserveRebalanceIntent',
  'ReserveExecution',
  'AiRun',
];

const PAGE_SIZE = 20;

export default function AuditPage() {
  const [eventTypeFilter, setEventTypeFilter] = useState('All');
  const [entityTypeFilter, setEntityTypeFilter] = useState('All');
  const [offset, setOffset] = useState(0);

  const { data, isLoading } = useAuditLogs({
    eventType: eventTypeFilter === 'All' ? undefined : eventTypeFilter,
    entityType: entityTypeFilter === 'All' ? undefined : entityTypeFilter,
    limit: PAGE_SIZE,
    offset,
  });

  const logs = data?.logs ?? [];

  // Mock data for initial display
  const displayLogs =
    logs.length > 0
      ? logs
      : [
          {
            id: '1',
            eventType: 'pool.created',
            entityType: 'Pool',
            entityId: 'pool-001',
            userId: 'system',
            correlationId: 'corr-001',
            payloadJson: {},
            createdAt: new Date(Date.now() - 3600000),
          },
          {
            id: '2',
            eventType: 'deposit.confirmed',
            entityType: 'CapitalDeposit',
            entityId: 'dep-001',
            userId: 'user-001',
            correlationId: 'corr-002',
            payloadJson: {},
            createdAt: new Date(Date.now() - 7200000),
          },
          {
            id: '3',
            eventType: 'quote.generated',
            entityType: 'PolicyQuote',
            entityId: 'qt-001',
            userId: null,
            correlationId: 'corr-003',
            payloadJson: {},
            createdAt: new Date(Date.now() - 10800000),
          },
          {
            id: '4',
            eventType: 'policy.issued',
            entityType: 'Policy',
            entityId: 'pol-001',
            userId: 'user-002',
            correlationId: 'corr-004',
            payloadJson: {},
            createdAt: new Date(Date.now() - 14400000),
          },
          {
            id: '5',
            eventType: 'claim.approved',
            entityType: 'Claim',
            entityId: 'cl-001',
            userId: null,
            correlationId: 'corr-005',
            payloadJson: {},
            createdAt: new Date(Date.now() - 18000000),
          },
        ];

  const selectClass =
    'rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <ScrollText className="h-5 w-5 text-primary" />
        <h2 className="text-lg font-semibold text-foreground">Audit Log</h2>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-card p-4">
        <Filter className="h-4 w-4 text-muted-foreground" />
        <select
          value={eventTypeFilter}
          onChange={(e) => {
            setEventTypeFilter(e.target.value);
            setOffset(0);
          }}
          className={selectClass}
        >
          {EVENT_TYPES.map((t) => (
            <option key={t} value={t}>
              {t === 'All' ? 'All Events' : t}
            </option>
          ))}
        </select>
        <select
          value={entityTypeFilter}
          onChange={(e) => {
            setEntityTypeFilter(e.target.value);
            setOffset(0);
          }}
          className={selectClass}
        >
          {ENTITY_TYPES.map((t) => (
            <option key={t} value={t}>
              {t === 'All' ? 'All Entities' : t}
            </option>
          ))}
        </select>
      </div>

      {/* Table */}
      {isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      ) : (
        <div className="rounded-lg border border-border bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/50">
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Time
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Event Type
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Entity
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Entity ID
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  User
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  Correlation ID
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {displayLogs.map((log: any) => (
                <tr
                  key={log.id}
                  className="transition-colors hover:bg-muted/30"
                >
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {formatDateTime(log.createdAt)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={log.eventType.split('.')[1] ?? log.eventType} />
                  </td>
                  <td className="px-4 py-3 text-foreground">
                    {log.entityType}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {(log.entityId as string).slice(0, 12)}...
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">
                    {log.userId ?? 'system'}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {(log.correlationId as string).slice(0, 8)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      <div className="flex items-center justify-between">
        <span className="text-xs text-muted-foreground">
          Showing {offset + 1}-{offset + displayLogs.length} of{' '}
          {data?.total ?? displayLogs.length}
        </span>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            disabled={offset === 0}
            className="rounded-md border border-border p-2 text-muted-foreground hover:text-foreground disabled:opacity-50"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button
            onClick={() => setOffset(offset + PAGE_SIZE)}
            disabled={displayLogs.length < PAGE_SIZE}
            className="rounded-md border border-border p-2 text-muted-foreground hover:text-foreground disabled:opacity-50"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
