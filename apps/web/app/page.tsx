'use client';

import Link from 'next/link';
import {
  Shield,
  Zap,
  Brain,
  Landmark,
  ArrowRight,
  Activity,
  Lock,
  Globe,
} from 'lucide-react';

const FEATURES = [
  {
    icon: <Shield className="h-8 w-8" />,
    title: 'Parametric Coverage',
    description:
      'Trigger-based insurance with deterministic payouts. No adjusters, no disputes. Data in, payout out.',
  },
  {
    icon: <Brain className="h-8 w-8" />,
    title: 'AI Underwriting',
    description:
      'Actuarial pricing with AI-generated risk memos. Real-time probability assessment and reserve impact analysis.',
  },
  {
    icon: <Landmark className="h-8 w-8" />,
    title: 'On-Chain Settlement',
    description:
      'XRPL-native payouts with RLUSD. Cryptographic proof-of-payment. Full audit trail on-ledger.',
  },
];

const CAPABILITIES = [
  {
    icon: <Activity className="h-5 w-5" />,
    label: 'Actuarial Engine',
    detail: 'Real-time pricing, solvency stress testing, reserve adequacy',
  },
  {
    icon: <Lock className="h-5 w-5" />,
    label: 'Reserve Management',
    detail: 'Liquid Network surplus deployment with automated rebalancing',
  },
  {
    icon: <Globe className="h-5 w-5" />,
    label: 'Multi-Rail Settlement',
    detail: 'XRPL for payouts, Liquid for reserves, flight data oracles',
  },
  {
    icon: <Zap className="h-5 w-5" />,
    label: 'Instant Claims',
    detail: 'Parametric triggers auto-evaluate and auto-approve claims',
  },
];

export default function LandingPage() {
  return (
    <div className="relative min-h-screen overflow-hidden bg-background">
      {/* Background gradient */}
      <div className="pointer-events-none absolute inset-0">
        <div className="absolute left-1/2 top-0 h-[600px] w-[800px] -translate-x-1/2 rounded-full bg-primary/5 blur-[120px]" />
        <div className="absolute bottom-0 right-0 h-[400px] w-[600px] rounded-full bg-primary/3 blur-[100px]" />
      </div>

      {/* Header */}
      <header className="relative z-10 flex items-center justify-between px-8 py-6">
        <div className="flex items-center gap-2">
          <Shield className="h-7 w-7 text-primary" />
          <span className="text-xl font-bold tracking-tight">
            Actuary<span className="text-primary">OS</span>
          </span>
        </div>
        <Link
          href="/dashboard"
          className="rounded-md border border-border px-4 py-2 text-sm font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
        >
          Launch Dashboard
        </Link>
      </header>

      {/* Hero */}
      <section className="relative z-10 mx-auto max-w-5xl px-8 pb-20 pt-20 text-center">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/5 px-4 py-1.5 text-xs font-medium text-primary">
          <Zap className="h-3.5 w-3.5" />
          Parametric Insurance Operating System
        </div>

        <h1 className="text-balance text-5xl font-bold tracking-tight text-foreground sm:text-6xl lg:text-7xl">
          Insurance that executes
          <br />
          <span className="text-primary">itself.</span>
        </h1>

        <p className="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground">
          Full-stack actuarial engine with on-chain settlement. AI-powered
          underwriting, parametric triggers, automated payouts, and
          institutional-grade reserve management.
        </p>

        <div className="mt-10 flex items-center justify-center gap-4">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 rounded-lg bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90"
          >
            Launch Dashboard
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/underwrite"
            className="inline-flex items-center gap-2 rounded-lg border border-border px-6 py-3 text-sm font-medium text-foreground transition-colors hover:border-primary/40 hover:bg-muted"
          >
            Try Underwriting
          </Link>
        </div>
      </section>

      {/* Features grid */}
      <section className="relative z-10 mx-auto max-w-5xl px-8 pb-20">
        <div className="grid gap-6 md:grid-cols-3">
          {FEATURES.map((feature) => (
            <div
              key={feature.title}
              className="rounded-xl border border-border bg-card p-6 transition-colors hover:border-primary/30"
            >
              <div className="mb-4 inline-flex rounded-lg bg-primary/10 p-3 text-primary">
                {feature.icon}
              </div>
              <h3 className="mb-2 text-lg font-semibold text-foreground">
                {feature.title}
              </h3>
              <p className="text-sm text-muted-foreground">
                {feature.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Capabilities */}
      <section className="relative z-10 mx-auto max-w-5xl px-8 pb-20">
        <h2 className="mb-8 text-center text-2xl font-bold text-foreground">
          Built for Operators
        </h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {CAPABILITIES.map((cap) => (
            <div
              key={cap.label}
              className="flex items-start gap-4 rounded-lg border border-border bg-card p-5"
            >
              <div className="rounded-md bg-muted p-2 text-primary">
                {cap.icon}
              </div>
              <div>
                <h4 className="text-sm font-semibold text-foreground">
                  {cap.label}
                </h4>
                <p className="mt-1 text-xs text-muted-foreground">
                  {cap.detail}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Sponsor badges */}
      <section className="relative z-10 mx-auto max-w-5xl px-8 pb-16">
        <p className="mb-4 text-center text-xs font-medium uppercase tracking-widest text-muted-foreground">
          Powered By
        </p>
        <div className="flex flex-wrap items-center justify-center gap-6 text-sm text-muted-foreground">
          <span className="rounded border border-border px-3 py-1.5 font-mono text-xs">
            XRPL
          </span>
          <span className="rounded border border-border px-3 py-1.5 font-mono text-xs">
            Liquid Network
          </span>
          <span className="rounded border border-border px-3 py-1.5 font-mono text-xs">
            Anthropic Claude
          </span>
          <span className="rounded border border-border px-3 py-1.5 font-mono text-xs">
            Google Gemini
          </span>
          <span className="rounded border border-border px-3 py-1.5 font-mono text-xs">
            Prisma ORM
          </span>
        </div>
      </section>
    </div>
  );
}
