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

  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
  } = useForm<UnderwriteForm>({
    resolver: zodResolver(underwriteSchema),
    defaultValues: {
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

  const createQuote = useCreateQuote();
  const acceptQuote = useAcceptQuote();
  const createPolicy = useCreatePolicy();

  const onSubmit = async (data: UnderwriteForm) => {
    const result = await createQuote.mutateAsync({
      poolId: '00000000-0000-0000-0000-000000000001',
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
    await acceptQuote.mutateAsync({
      id: quoteResult.id,
      policyholderId: '00000000-0000-0000-0000-000000000001',
    });
    await createPolicy.mutateAsync({
      quoteId: quoteResult.id,
      policyholderId: '00000000-0000-0000-0000-000000000001',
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
            {/* Risk Category */}
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Risk Category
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
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Event Identifier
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
