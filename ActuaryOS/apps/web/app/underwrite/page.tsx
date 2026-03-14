'use client';

import { useState, useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useCreateQuote } from '@/lib/hooks/use-quotes';
import { useAcceptQuote } from '@/lib/hooks/use-quotes';
import { useCreatePolicy } from '@/lib/hooks/use-policies';
import { usePoolsList } from '@/lib/hooks/use-pools';
import { MetricCard } from '@/components/ui/metric-card';
import { StatusBadge } from '@/components/ui/status-badge';
import { MemoPanel } from '@/components/ui/memo-panel';
import { formatCurrency, formatPercent } from '@/lib/utils';
import {
  Shield,
  Tag,
  Calendar,
  DollarSign,
  Clock,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  TrendingUp,
  Brain,
  MapPin,
  Info,
} from 'lucide-react';

const RISK_CATEGORIES = [
  { code: 'PROP', name: 'Property' },
  { code: 'LIAB', name: 'Liability' },
  { code: 'HLTH', name: 'Health' },
  { code: 'CROP', name: 'Crop & Agriculture' },
  { code: 'NATC', name: 'Natural Catastrophe' },
  { code: 'CUST', name: 'Custom' },
];

const underwriteSchema = z.object({
  poolId: z.string().min(1, 'Select a pool'),
  riskCategory: z.string().min(1, 'Select a risk category'),
  eventId: z.string().min(1, 'Enter event identifier'),
  region: z.string().min(2, 'Enter region code').max(5),
  exposureType: z.string().min(2, 'Enter exposure type').max(20),
  effectiveDate: z.string().min(1, 'Select effective date'),
  requestedPayout: z.coerce.number().min(50, 'Minimum payout is $50').max(10000),
  triggerThresholdMinutes: z.coerce.number().min(15, 'Minimum 15 minutes').max(480),
});

type UnderwriteForm = z.infer<typeof underwriteSchema>;

export default function UnderwritePage() {
  const [quoteResult, setQuoteResult] = useState<any>(null);
  const { data: poolsData, isLoading: poolsLoading } = usePoolsList();
  const allPools = poolsData?.pools ?? [];

  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
    setValue,
  } = useForm<UnderwriteForm>({
    resolver: zodResolver(underwriteSchema),
    defaultValues: {
      poolId: '',
      riskCategory: 'PROP',
      eventId: 'EVT-1001',
      region: 'US-W',
      exposureType: 'Building',
      effectiveDate: new Date(Date.now() + 7 * 86400000)
        .toISOString()
        .split('T')[0],
      requestedPayout: 500,
      triggerThresholdMinutes: 45,
    },
  });

  // Auto-select the first pool when data loads
  const currentPoolId = watch('poolId');
  useEffect(() => {
    if (!currentPoolId && allPools.length > 0) {
      setValue('poolId', allPools[0]!.id);
    }
  }, [currentPoolId, allPools, setValue]);

  const createQuote = useCreateQuote();
  const acceptQuote = useAcceptQuote();
  const createPolicy = useCreatePolicy();

  const onSubmit = async (data: UnderwriteForm) => {
    const result = await createQuote.mutateAsync({
      poolId: data.poolId,
      coverageType: 'flight_delay',
      flightNumber: `${data.riskCategory}-${data.eventId}`,
      airline: RISK_CATEGORIES.find((c) => c.code === data.riskCategory)?.name ?? data.riskCategory,
      origin: data.region.toUpperCase(),
      destination: data.exposureType,
      departureDate: data.effectiveDate,
      triggerThresholdMinutes: data.triggerThresholdMinutes,
      requestedPayout: data.requestedPayout,
    });
    setQuoteResult(result);
  };

  const handlePurchase = async () => {
    if (!quoteResult?.id) return;
    // Get first policyholder from DB
    const phRes = await fetch('/api/policyholders').then((r) => r.json());
    const phId = phRes.policyholders?.[0]?.id;
    if (!phId) {
      alert('No policyholder found. Seed the database first.');
      return;
    }
    await acceptQuote.mutateAsync({
      id: quoteResult.id,
      policyholderId: phId,
    });
    await createPolicy.mutateAsync({
      quoteId: quoteResult.id,
      policyholderId: phId,
    });
  };

  const selectedCategory = watch('riskCategory');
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
              <Shield className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-foreground">
                Risk Event Coverage
              </h2>
              <p className="text-sm text-muted-foreground">
                Generate actuarial pricing for parametric risk coverage
              </p>
            </div>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            {/* Pool selector */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Insurance Pool
                <span title="The capital pool that underwrites this policy and pays out claims."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
              </label>
              {poolsLoading ? (
                <div className="flex items-center gap-2 text-sm text-muted-foreground">
                  <Loader2 className="h-3 w-3 animate-spin" /> Loading pools...
                </div>
              ) : allPools.length === 0 ? (
                <p className="text-sm text-red-400">No active pools found. Create a pool first.</p>
              ) : (
                <select
                  {...register('poolId')}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                >
                  {allPools.map((pool: any) => (
                    <option key={pool.id} value={pool.id}>
                      {pool.name} ({pool.currency}) [{pool.status}]
                    </option>
                  ))}
                </select>
              )}
              {errors.poolId && (
                <p className="mt-1 text-xs text-red-400">{errors.poolId.message}</p>
              )}
            </div>

            {/* Risk Category */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Risk Category
                <span title="The type of risk event being insured against."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
              </label>
              <select
                {...register('riskCategory')}
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              >
                {RISK_CATEGORIES.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.code} - {c.name}
                  </option>
                ))}
              </select>
              {errors.riskCategory && (
                <p className="mt-1 text-xs text-red-400">{errors.riskCategory.message}</p>
              )}
            </div>

            {/* Event Identifier */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Event Identifier
                <span title="A unique reference ID for the specific event or asset being covered."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
              </label>
              <div className="flex items-center gap-2">
                <span className="rounded border border-border bg-muted px-3 py-2.5 text-sm font-mono text-muted-foreground">
                  {selectedCategory}
                </span>
                <input
                  {...register('eventId')}
                  type="text"
                  placeholder="EVT-1001"
                  className="flex-1 rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
              </div>
              {errors.eventId && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.eventId.message}
                </p>
              )}
            </div>

            {/* Region & Exposure Type */}
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  <MapPin className="h-3 w-3" /> Region
                  <span title="Geographic region code where the risk event occurs (e.g. US-W, EU-N)."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
                </label>
                <input
                  {...register('region')}
                  type="text"
                  placeholder="US-W"
                  maxLength={5}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 font-mono text-sm uppercase text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
                {errors.region && (
                  <p className="mt-1 text-xs text-red-400">{errors.region.message}</p>
                )}
              </div>
              <div>
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  <Tag className="h-3 w-3" /> Exposure Type
                  <span title="The class of asset or activity exposed to the risk (e.g. Building, Cargo, Crop)."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
                </label>
                <input
                  {...register('exposureType')}
                  type="text"
                  placeholder="Building"
                  maxLength={20}
                  className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
                />
                {errors.exposureType && (
                  <p className="mt-1 text-xs text-red-400">
                    {errors.exposureType.message}
                  </p>
                )}
              </div>
            </div>

            {/* Effective Date */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <Calendar className="h-3 w-3" /> Effective Date
                <span title="The date coverage begins — the policy is active from this date forward."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
              </label>
              <input
                {...register('effectiveDate')}
                type="date"
                className="w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary"
              />
              {errors.effectiveDate && (
                <p className="mt-1 text-xs text-red-400">
                  {errors.effectiveDate.message}
                </p>
              )}
            </div>

            {/* Payout amount */}
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                <DollarSign className="h-3 w-3" /> Payout Amount
                <span title="The maximum amount paid to the policyholder if the trigger condition is met."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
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
                <span title="The minimum delay in minutes before the parametric trigger activates a payout."><Info className="h-3.5 w-3.5 text-muted-foreground cursor-help" /></span>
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
              disabled={createQuote.isPending || allPools.length === 0}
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

            {/* Risk override warning */}
            {(quoteResult.recommendation === 'decline' || quoteResult.recommendation === 'review') && (
              <div className={`flex items-center gap-2 rounded-lg border px-4 py-3 ${
                quoteResult.recommendation === 'decline'
                  ? 'border-red-500/30 bg-red-500/5'
                  : 'border-amber-500/30 bg-amber-500/5'
              }`}>
                <AlertTriangle className={`h-4 w-4 ${
                  quoteResult.recommendation === 'decline' ? 'text-red-400' : 'text-amber-400'
                }`} />
                <div className="flex-1">
                  <p className={`text-sm font-medium ${
                    quoteResult.recommendation === 'decline' ? 'text-red-400' : 'text-amber-400'
                  }`}>
                    {quoteResult.recommendation === 'decline'
                      ? 'High Risk — Actuarial model recommends decline'
                      : 'Elevated Risk — Manual review recommended'}
                  </p>
                  <p className="text-xs text-muted-foreground">
                    You can still override and purchase this policy at your discretion.
                  </p>
                </div>
              </div>
            )}

            {/* Purchase CTA */}
            <button
              onClick={handlePurchase}
              disabled={
                acceptQuote.isPending ||
                createPolicy.isPending
              }
              className={`flex w-full items-center justify-center gap-2 rounded-lg px-4 py-3 text-sm font-semibold transition-colors disabled:opacity-50 ${
                quoteResult.recommendation === 'decline'
                  ? 'bg-red-600 text-white hover:bg-red-700'
                  : quoteResult.recommendation === 'review'
                    ? 'bg-amber-600 text-white hover:bg-amber-700'
                    : 'bg-primary text-primary-foreground hover:bg-primary/90'
              }`}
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
                  {quoteResult.recommendation === 'decline'
                    ? `Override & Purchase (${formatCurrency(quoteResult.premium)})`
                    : `Purchase Policy (${formatCurrency(quoteResult.premium)})`}
                </>
              )}
            </button>
          </>
        )}
      </div>
    </div>
  );
}
