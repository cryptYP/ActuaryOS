'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { StatusBadge } from '@/components/ui/status-badge';
import { api } from '@/lib/api-client';
import { useSimulateTrigger } from '@/lib/hooks/use-triggers';
import {
  Settings,
  Server,
  Database,
  Brain,
  Landmark,
  Globe,
  Zap,
  Loader2,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react';

export default function AdminPage() {
  const { data: healthData } = useQuery({
    queryKey: ['health'],
    queryFn: () => api.get<{ adapters: Record<string, string> }>('/health'),
  });

  const integrations = [
    {
      name: 'XRPL Ledger',
      icon: <Globe className="h-5 w-5" />,
      status: healthData?.adapters?.xrpl ?? 'mock',
      description: 'On-chain settlement and payment processing',
      envVar: 'XRPL_ADAPTER',
    },
    {
      name: 'Liquid Network',
      icon: <Landmark className="h-5 w-5" />,
      status: healthData?.adapters?.liquid ?? 'mock',
      description: 'Simulated yields and deployment costs',
      envVar: 'LIQUID_ADAPTER',
    },
    {
      name: 'AI Provider',
      icon: <Brain className="h-5 w-5" />,
      status: healthData?.adapters?.ai ?? 'mock',
      description: 'Claude + Gemini for underwriting and claims memos',
      envVar: 'AI_PROVIDER',
    },
    {
      name: 'Event Data',
      icon: <Zap className="h-5 w-5" />,
      status: healthData?.adapters?.events ?? 'mock',
      description: 'Historical event rates and risk factor scoring',
      envVar: 'EVENT_DATA_ADAPTER',
    },
    {
      name: 'PostgreSQL',
      icon: <Database className="h-5 w-5" />,
      status: 'live',
      description: 'Primary database with Drizzle ORM',
      envVar: 'DATABASE_URL',
    },
  ];

  const [triggerEventId, setTriggerEventId] = useState('EVT-1234');
  const [triggerDate, setTriggerDate] = useState('2026-03-20');
  const [triggerDelay, setTriggerDelay] = useState(60);
  const [seeded, setSeeded] = useState(false);

  const simulateTrigger = useSimulateTrigger();

  const handleSimulate = async () => {
    await simulateTrigger.mutateAsync({
      flightNumber: triggerEventId,
      departureDate: triggerDate,
      delayMinutes: triggerDelay,
    });
  };

  const [seedResult, setSeedResult] = useState<string | null>(null);
  const [seeding, setSeeding] = useState(false);

  const handleSeed = async () => {
    setSeeding(true);
    setSeedResult(null);
    try {
      const res = await fetch('/api/seed', { method: 'POST' });
      const data = await res.json();
      setSeedResult(data.message);
      setSeeded(true);
      setTimeout(() => setSeeded(false), 5000);
    } catch (e: any) {
      setSeedResult(`Seed failed: ${e.message}`);
    } finally {
      setSeeding(false);
    }
  };

  const inputClass =
    'w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Settings className="h-5 w-5 text-primary" />
        <h2 className="text-lg font-semibold text-foreground">
          Admin Simulation Panel
        </h2>
      </div>

      {/* Integration status */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {integrations.map((integration) => (
          <div
            key={integration.name}
            className="rounded-lg border border-border bg-card p-4"
          >
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-3">
                <div className="rounded-md bg-muted p-2 text-primary">
                  {integration.icon}
                </div>
                <div>
                  <h4 className="text-sm font-semibold text-foreground">
                    {integration.name}
                  </h4>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {integration.description}
                  </p>
                </div>
              </div>
              <StatusBadge status={integration.status} />
            </div>
            <div className="mt-3 rounded bg-muted/50 px-2 py-1">
              <code className="text-xs text-muted-foreground">
                {integration.envVar}
              </code>
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Seed data */}
        <div className="rounded-lg border border-border bg-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Database className="h-4 w-4 text-primary" />
            <h3 className="text-sm font-semibold text-foreground">
              Seed Data
            </h3>
          </div>
          <p className="mb-4 text-sm text-muted-foreground">
            Populate the database with demo pools, policies, claims, and
            reserve accounts for testing.
          </p>
          <button
            onClick={handleSeed}
            disabled={seeded || seeding}
            className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
          >
            {seeding ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Seeding...
              </>
            ) : seeded ? (
              <>
                <CheckCircle2 className="h-4 w-4" />
                Data Seeded
              </>
            ) : (
              <>
                <RefreshCw className="h-4 w-4" />
                Seed Demo Data ($10M Capital)
              </>
            )}
          </button>
          {seedResult && (
            <p className="mt-2 text-xs text-emerald-400">{seedResult}</p>
          )}
        </div>

        {/* Manual trigger simulation */}
        <div className="rounded-lg border border-border bg-card p-6">
          <div className="mb-4 flex items-center gap-2">
            <Zap className="h-4 w-4 text-primary" />
            <h3 className="text-sm font-semibold text-foreground">
              Manual Trigger Simulation
            </h3>
          </div>
          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">
                Event Identifier
              </label>
              <input
                type="text"
                value={triggerEventId}
                onChange={(e) => setTriggerEventId(e.target.value)}
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">
                Event Date
              </label>
              <input
                type="date"
                value={triggerDate}
                onChange={(e) => setTriggerDate(e.target.value)}
                className={inputClass}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-muted-foreground">
                Threshold (minutes)
              </label>
              <input
                type="number"
                value={triggerDelay}
                onChange={(e) => setTriggerDelay(Number(e.target.value))}
                min={0}
                step={15}
                className={inputClass}
              />
            </div>
            <button
              onClick={handleSimulate}
              disabled={simulateTrigger.isPending}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-primary bg-primary/10 px-4 py-2.5 text-sm font-semibold text-primary hover:bg-primary/20 disabled:opacity-50"
            >
              {simulateTrigger.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Simulating...
                </>
              ) : (
                <>
                  <Zap className="h-4 w-4" />
                  Simulate Trigger
                </>
              )}
            </button>

            {simulateTrigger.isSuccess && (
              <div className="rounded-md bg-emerald-500/10 px-3 py-2 text-xs text-emerald-400">
                Trigger simulated successfully. Check Claims page for results.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Environment info */}
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Server className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">
            Environment
          </h3>
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: 'Node Env', value: 'development' },
            { label: 'App Version', value: '0.0.1' },
            { label: 'API Base', value: '/api' },
            { label: 'DB Engine', value: 'PostgreSQL + Drizzle' },
          ].map((item) => (
            <div
              key={item.label}
              className="rounded-md bg-muted/50 p-3"
            >
              <p className="text-xs text-muted-foreground">{item.label}</p>
              <p className="mt-1 font-mono text-sm text-foreground">
                {item.value}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
