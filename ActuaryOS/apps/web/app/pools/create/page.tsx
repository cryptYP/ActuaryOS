'use client';

import { useRouter } from 'next/navigation';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useCreatePool } from '@/lib/hooks/use-pools';
import { Loader2, Layers, Info } from 'lucide-react';

const createPoolSchema = z.object({
  name: z.string().min(1, 'Pool name is required'),
  slug: z.string().min(1, 'Slug is required').regex(/^[a-z0-9-]+$/, 'Lowercase letters, numbers, and hyphens only'),
  coverageType: z.enum(['flight_delay', 'weather', 'shipping', 'event_cancellation', 'custom']),
  currency: z.string().min(1, 'Currency is required'),
  reserveTargetRatio: z.coerce.number().min(0.5, 'Minimum 0.5'),
  reserveMinimum: z.coerce.number().min(0, 'Minimum 0'),
  maxExposure: z.coerce.number().min(0, 'Minimum 0'),
  payoutRulesDescription: z.string().optional(),
});

type CreatePoolForm = z.infer<typeof createPoolSchema>;

export default function CreatePoolPage() {
  const router = useRouter();
  const createPool = useCreatePool();

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CreatePoolForm>({
    resolver: zodResolver(createPoolSchema),
    defaultValues: {
      name: '',
      slug: '',
      coverageType: 'flight_delay',
      currency: 'RLUSD',
      reserveTargetRatio: 2.0,
      reserveMinimum: 100000,
      maxExposure: 1000000,
    },
  });

  const onSubmit = async (data: CreatePoolForm) => {
    await createPool.mutateAsync({
      name: data.name,
      slug: data.slug,
      coverageType: data.coverageType,
      currency: data.currency,
      reserveTargetRatio: data.reserveTargetRatio,
      reserveMinimum: data.reserveMinimum,
      maxExposure: data.maxExposure,
      payoutRulesJson: {
        description: data.payoutRulesDescription ?? '',
      },
      underwritingConfigJson: {},
    });
    router.push('/pools');
  };

  const inputClass =
    'w-full rounded-md border border-border bg-background px-3 py-2.5 text-sm text-foreground outline-none focus:border-primary focus:ring-1 focus:ring-primary';

  return (
    <div className="mx-auto max-w-2xl">
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-lg bg-primary/10 p-2">
            <Layers className="h-5 w-5 text-primary" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-foreground">
              Create Insurance Pool
            </h2>
            <p className="text-sm text-muted-foreground">
              Configure a new parametric insurance pool
            </p>
          </div>
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Pool Name
              <span title="A human-readable name for this insurance pool, shown across the dashboard.">
                <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
              </span>
            </label>
            <input {...register('name')} className={inputClass} placeholder="Parametric Coverage Pool" />
            {errors.name && <p className="mt-1 text-xs text-red-400">{errors.name.message}</p>}
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Slug
              <span title="A unique URL-friendly identifier (e.g. 'flight-delay-us') used internally to reference this pool.">
                <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
              </span>
            </label>
            <input {...register('slug')} className={inputClass} placeholder="parametric-coverage" />
            {errors.slug && <p className="mt-1 text-xs text-red-400">{errors.slug.message}</p>}
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Coverage Type
              <span title="The category of risk this pool covers — determines which actuarial models are used for pricing.">
                <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
              </span>
            </label>
            <select {...register('coverageType')} className={inputClass}>
              <option value="flight_delay">Parametric Coverage</option>
              <option value="weather">Weather</option>
              <option value="shipping">Property & Logistics</option>
              <option value="event_cancellation">Event & Liability</option>
              <option value="custom">Custom</option>
            </select>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Currency
              <span title="The settlement currency for premiums and payouts (RLUSD = Ripple USD stablecoin).">
                <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
              </span>
            </label>
            <input {...register('currency')} className={inputClass} placeholder="RLUSD" />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Target Ratio
                <span title="The ideal ratio of reserves to liabilities — higher means more conservative (e.g. 2.0x = $2 in reserves per $1 of liability).">
                  <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
                </span>
              </label>
              <input {...register('reserveTargetRatio')} type="number" step="0.1" min="0.5" className={inputClass} />
              {errors.reserveTargetRatio && (
                <p className="mt-1 text-xs text-red-400">{errors.reserveTargetRatio.message}</p>
              )}
            </div>
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Reserve Min
                <span title="The minimum capital that must remain in the pool at all times, even after payouts.">
                  <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
                </span>
              </label>
              <input {...register('reserveMinimum')} type="number" step="1000" className={inputClass} />
            </div>
            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
                Max Exposure
                <span title="The maximum total payout liability this pool can underwrite across all active policies.">
                  <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
                </span>
              </label>
              <input {...register('maxExposure')} type="number" step="1000" className={inputClass} />
            </div>
          </div>

          <div>
            <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Payout Rules Description
              <span title="Conditions and tiers that determine how much is paid out when a covered event triggers.">
                <Info className="h-3.5 w-3.5 cursor-help text-muted-foreground" />
              </span>
            </label>
            <textarea
              {...register('payoutRulesDescription')}
              rows={3}
              className={inputClass}
              placeholder="Describe payout rules and conditions..."
            />
          </div>

          <button
            type="submit"
            disabled={createPool.isPending}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 py-3 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:opacity-50"
          >
            {createPool.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Creating...
              </>
            ) : (
              'Create Pool'
            )}
          </button>

          {createPool.isError && (
            <p className="rounded-md bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {createPool.error.message}
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
