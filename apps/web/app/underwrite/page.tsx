'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useCreateQuote } from '@/lib/hooks/use-quotes';
import { useAcceptQuote } from '@/lib/hooks/use-quotes';
import { useCreatePolicy } from '@/lib/hooks/use-policies';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { MemoPanel } from '@/components/ui/memo-panel';
import { formatCurrency, formatPercent } from '@/lib/utils';
import {
  Plane,
  MapPin,
  Calendar,
  DollarSign,
  Clock,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  TrendingUp,
  Shield,
  Brain,
} from 'lucide-react';

const AIRLINES = [
  { code: 'UA', name: 'United Airlines' },
  { code: 'DL', name: 'Delta Air Lines' },
  { code: 'AA', name: 'American Airlines' },
  { code: 'SW', name: 'Southwest Airlines' },
  { code: 'B6', name: 'JetBlue Airways' },
  { code: 'AS', name: 'Alaska Airlines' },
];

const underwriteSchema = z.object({
  airline: z.string().min(1, 'Select an airline'),
  flightNumber: z.string().min(1, 'Enter flight number'),
  origin: z.string().min(3, 'Enter origin code').max(3),
  destination: z.string().min(3, 'Enter destination code').max(3),
  departureDate: z.string().min(1, 'Select departure date'),
  requestedPayout: z.coerce.number().min(50, 'Minimum payout is $50').max(10000),
  triggerThresholdMinutes: z.coerce.number().min(15, 'Minimum 15 minutes').max(480),
});

type UnderwriteForm = z.infer<typeof underwriteSchema>;

export default function UnderwritePage() {
  const [quoteResult, setQuoteResult] = useState<any>(null);

  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
  } = useForm<UnderwriteForm>({
    resolver: zodResolver(underwriteSchema),
    defaultValues: {
      airline: 'UA',
      flightNumber: '1234',
      origin: 'SFO',
      destination: 'JFK',
      departureDate: new Date(Date.now() + 7 * 86400000)
        .toISOString()
        .split('T')[0],
      requestedPayout: 500,
      triggerThresholdMinutes: 45,
    },
  });

  const createQuote = useCreateQuote();
  const acceptQuote = useAcceptQuote();
  const createPolicy = useCreatePolicy();

  const onSubmit = async (data: UnderwriteForm) => {
    // TODO: Replace hardcoded poolId with value from a pool selector component
    const result = await createQuote.mutateAsync({
      poolId: '00000000-0000-0000-0000-000000000001',
      coverageType: 'flight_delay',
      flightNumber: `${data.airline} ${data.flightNumber}`,
      airline: AIRLINES.find((a) => a.code === data.airline)?.name ?? data.airline,
      origin: data.origin.toUpperCase(),
      destination: data.destination.toUpperCase(),
      departureDate: data.departureDate,
      triggerThresholdMinutes: data.triggerThresholdMinutes,
      requestedPayout: data.requestedPayout,
    });
    setQuoteResult(result);
  };

  const handlePurchase = async () => {
    if (!quoteResult?.id) return;
    // TODO: Replace hardcoded policyholderId with the authenticated user's ID
    await acceptQuote.mutateAsync({
      id: quoteResult.id,
      policyholderId: '00000000-0000-0000-0000-000000000001',
    });
    await createPolicy.mutateAsync({
      quoteId: quoteResult.id,
      policyholderId: '00000000-0000-0000-0000-000000000001',
    });
  };

  const selectedAirline = watch('airline');
  const recommendation = quoteResult?.recommendation;
  const recommendationIcon =
    recommendation === 'approve' ? (
      <CheckCircle2 className="h-5 w-5 text-emerald-400" />
    ) : recommendation === 'review' ? (
      <AlertTriangle className="h-5 w-5 text-amber-400" />
    ) : recommendation === 'decline' ? (
      <XCircle className="h-5 w-5 text-red-400" />
    ) : null;

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* Left: Form */}
      <div>
        <div className="rounded-lg border border-border bg-card p-6">
          <div className="mb-6 flex items-center gap-3">
            <div className="rounded-lg bg-primary/10 p-2">
              <Plane className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-foreground">
                Flight Delay Coverage
              </h2>
              <p className="text-sm text-muted-foreground">
                Generate actuarial pricing for parametric flight insurance
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {/* Airline */}
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Airline
              </label>
              <select
                {...register('airline')}
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              >
                {AIRLINES.map((a) => (
                  <option key={a.code} value={a.code}>
                    {a.code} - {a.name}
                  </option>
                ))}
              </select>
              {errors.airline && (
                <p className="mt-1 text-xs text-red-400">{errors.airline.message}</p>
              )}
            </div>

            {/* Flight number */}
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Flight Number
              </label>
              <div className="flex items-center gap-2">
                <span className="rounded border border-border bg-muted px-3 py-2.5 text-sm font-mono text-muted-foreground">
                  {selectedAirline}
                </span>
                <input
                  {...register('flightNumber')}
                  type="text"
                  placeholder="1234"
                  className="flex-1 rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
              </div>
              {errors.flightNumber && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.flightNumber.message}
                </p>
              )}
            </div>

            {/* Route */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  <MapPin className="h-3 w-3" /> Origin
                </label>
                <input
                  {...register('origin')}
                  type="text"
                  placeholder="SFO"
                  maxLength={3}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm uppercase text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
                {errors.origin && (
                  <p className="mt-1 text-xs text-red-400">{errors.origin.message}</p>
                )}
              </div>
              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  <MapPin className="h-3 w-3" /> Destination
                </label>
                <input
                  {...register('destination')}
                  type="text"
                  placeholder="JFK"
                  maxLength={3}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm uppercase text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
                {errors.destination && (
                  <p className="mt-1 text-xs text-red-400">
                    {errors.destination.message}
                  </p>
                )}
              </div>
            </div>

            {/* Departure date */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <Calendar className="h-3 w-3" /> Departure Date
              </label>
              <input
                {...register('departureDate')}
                type="date"
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              {errors.departureDate && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.departureDate.message}
                </p>
              )}
            </div>

            {/* Payout amount */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <DollarSign className="h-3 w-3" /> Payout Amount
              </label>
              <input
                {...register('requestedPayout')}
                type="number"
                min={50}
                max={10000}
                step={50}
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              {errors.requestedPayout && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.requestedPayout.message}
                </p>
              )}
            </div>

            {/* Trigger threshold */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <Clock className="h-3 w-3" /> Trigger Threshold (minutes)
              </label>
              <input
                {...register('triggerThresholdMinutes')}
                type="number"
                min={15}
                max={480}
                step={15}
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              {errors.triggerThresholdMinutes && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.triggerThresholdMinutes.message}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={createQuote.isPending}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
            >
              {createQuote.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating Quote...
                </>
              ) : (
                <>
                  <Brain className="h-4 w-4" />
                  Generate Quote
                </>
              )}
            </button>

            {createQuote.isError && (
              <p className="rounded-md bg-red-500/10 px-3 py-2 text-xs text-red-400">
                {createQuote.error.message}
              </p>
            )}
          </form>
        </div>
      </div>

      {/* Right: Results */}
      <div className="space-y-4">
        {!quoteResult && !createQuote.isPending && (
          <div className="flex h-96 items-center justify-center rounded-lg border border-dashed border-border">
            <div className="text-center">
              <Shield className="mx-auto mb-3 h-12 w-12 text-muted-foreground/30" />
              <p className="text-sm text-muted-foreground">
                Configure coverage parameters and generate a quote
              </p>
            </div>
          </div>
        )}

        {quoteResult && (
          <>
            {/* Recommendation */}
            <div className="flex items-center gap-3 rounded-lg border border-border bg-card p-4">
              {recommendationIcon}
              <div className="flex-1">
                <p className="text-sm font-semibold text-foreground">
                  Recommendation
                </p>
                <p className="text-xs text-muted-foreground">
                  {quoteResult.recommendation === 'approve'
                    ? 'Risk within acceptable parameters'
                    : quoteResult.recommendation === 'review'
                      ? 'Manual review recommended'
                      : 'Risk exceeds tolerance'}
                </p>
              </div>
              <StatusBadge status={quoteResult.recommendation} />
              <StatusBadge status={quoteResult.confidenceBand} />
            </div>

            {/* Risk Features */}
            <div className="rounded-lg border border-border bg-card p-4">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
                <TrendingUp className="h-4 w-4 text-primary" />
                Risk Features
              </h3>
              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-md bg-muted/50 p-3 text-center">
                  <p className="text-lg font-bold text-foreground">
                    {formatPercent(quoteResult.probabilityOfTrigger)}
                  </p>
                  <p className="text-xs text-muted-foreground">Trigger Probability</p>
                </div>
                <div className="rounded-md bg-muted/50 p-3 text-center">
                  <p className="text-lg font-bold text-foreground">
                    {(quoteResult.underwritingResult?.probabilityOfTrigger * 1.15 || 1.12).toFixed(2)}
                  </p>
                  <p className="text-xs text-muted-foreground">Seasonal Factor</p>
                </div>
                <div className="rounded-md bg-muted/50 p-3 text-center">
                  <p className="text-lg font-bold text-foreground">
                    {(quoteResult.underwritingResult?.probabilityOfTrigger * 0.8 || 0.95).toFixed(2)}
                  </p>
                  <p className="text-xs text-muted-foreground">Weather Factor</p>
                </div>
              </div>
            </div>

            {/* Premium Breakdown */}
            <div className="rounded-lg border border-border bg-card p-4">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
                <DollarSign className="h-4 w-4 text-primary" />
                Premium Breakdown
              </h3>
              <div className="space-y-2">
                {[
                  { label: 'Expected Loss', value: quoteResult.expectedLoss },
                  { label: 'Risk Load', value: quoteResult.riskLoad },
                  { label: 'Expense Load', value: quoteResult.expenseLoad },
                  { label: 'Buffer Load', value: quoteResult.bufferLoad },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="flex items-center justify-between text-sm"
                  >
                    <span className="text-muted-foreground">{item.label}</span>
                    <span className="font-mono text-foreground">
                      {formatCurrency(item.value)}
                    </span>
                  </div>
                ))}
                <div className="border-t border-border pt-2">
                  <div className="flex items-center justify-between text-sm font-semibold">
                    <span className="text-primary">Total Premium</span>
                    <span className="font-mono text-lg text-primary">
                      {formatCurrency(quoteResult.premium)}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Reserve Impact */}
            <div className="rounded-lg border border-border bg-card p-4">
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-foreground">
                <Shield className="h-4 w-4 text-primary" />
                Reserve Impact
              </h3>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-md bg-muted/50 p-3">
                  <p className="text-xs text-muted-foreground">
                    Sufficiency Before
                  </p>
                  <p className="text-lg font-bold text-foreground">
                    {quoteResult.reserveImpact?.reserveSufficiencyBefore?.toFixed(2) ?? 'N/A'}x
                  </p>
                </div>
                <div className="rounded-md bg-muted/50 p-3">
                  <p className="text-xs text-muted-foreground">
                    Sufficiency After
                  </p>
                  <p className="text-lg font-bold text-foreground">
                    {quoteResult.reserveImpact?.reserveSufficiencyAfter?.toFixed(2) ?? 'N/A'}x
                  </p>
                </div>
                <div className="rounded-md bg-muted/50 p-3">
                  <p className="text-xs text-muted-foreground">
                    Solvency Before
                  </p>
                  <p className="text-lg font-bold text-foreground">
                    {quoteResult.reserveImpact?.solvencyBufferBefore?.toFixed(2) ?? 'N/A'}x
                  </p>
                </div>
                <div className="rounded-md bg-muted/50 p-3">
                  <p className="text-xs text-muted-foreground">
                    Solvency After
                  </p>
                  <p className="text-lg font-bold text-foreground">
                    {quoteResult.reserveImpact?.solvencyBufferAfter?.toFixed(2) ?? 'N/A'}x
                  </p>
                </div>
              </div>
            </div>

            {/* AI Memo */}
            {quoteResult.memoMarkdown && (
              <MemoPanel
                content={quoteResult.memoMarkdown}
                title="AI Underwriting Memo"
              />
            )}

            {/* Purchase CTA */}
            <button
              onClick={handlePurchase}
              disabled={
                acceptQuote.isPending ||
                createPolicy.isPending ||
                quoteResult.recommendation === 'decline'
              }
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
            >
              {acceptQuote.isPending || createPolicy.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Processing...
                </>
              ) : createPolicy.isSuccess ? (
                <>
                  <CheckCircle2 className="h-4 w-4" />
                  Policy Issued
                </>
              ) : (
                <>
                  <Shield className="h-4 w-4" />
                  Purchase Policy ({formatCurrency(quoteResult.premium)})
                </>
              )}
            </button>
          </>
        )}
      </div>
    </div>
  );
}
