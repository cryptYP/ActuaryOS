'use client';

import { cn } from "@/lib/utils";
import {
  IconAdjustmentsBolt,
  IconCloud,
  IconCurrencyDollar,
  IconEaseInOut,
  IconHeart,
  IconHelp,
  IconRouteAltLeft,
  IconTerminal2,
} from "@tabler/icons-react";

export function FeaturesSectionWithHoverEffects() {
  const features = [
    {
      title: "Actuarial Engine",
      description:
        "Real-time pricing, loss ratios, and reserve adequacy scoring powered by pure mathematical models.",
      icon: <IconTerminal2 />,
    },
    {
      title: "AI Underwriting",
      description:
        "Dual AI pipeline — Gemini extracts risk features, Claude writes human-readable underwriting memos.",
      icon: <IconEaseInOut />,
    },
    {
      title: "Automated Triggers",
      description:
        "Event data auto-evaluates and auto-approves claims. No adjusters, no disputes, no delays.",
      icon: <IconCurrencyDollar />,
    },
    {
      title: "XRPL Settlement",
      description:
        "RLUSD stablecoin payouts on the XRP Ledger. Cryptographic proof-of-payment, full audit trail.",
      icon: <IconCloud />,
    },
    {
      title: "Reserve Management",
      description:
        "Liquid Network capital deployment with automated rebalancing and solvency stress testing.",
      icon: <IconRouteAltLeft />,
    },
    {
      title: "Risk Analytics",
      description:
        "Concentration scoring, solvency buffers, scenario stress tests, and confidence bands.",
      icon: <IconHelp />,
    },
    {
      title: "Insurance Pools",
      description:
        "Create and manage parametric coverage pools with real-time reserve sufficiency monitoring.",
      icon: <IconAdjustmentsBolt />,
    },
    {
      title: "Full Audit Trail",
      description:
        "Every quote, policy, claim, and payout event recorded with immutable audit logging.",
      icon: <IconHeart />,
    },
  ];
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 relative z-10 py-10 max-w-7xl mx-auto">
      {features.map((feature, index) => (
        <FeatureCard key={feature.title} {...feature} index={index} />
      ))}
    </div>
  );
}

const FeatureCard = ({
  title,
  description,
  icon,
  index,
}: {
  title: string;
  description: string;
  icon: React.ReactNode;
  index: number;
}) => {
  return (
    <div
      className={cn(
        "flex flex-col lg:border-r py-10 relative group/feature border-border",
        (index === 0 || index === 4) && "lg:border-l border-border",
        index < 4 && "lg:border-b border-border"
      )}
    >
      {index < 4 && (
        <div className="opacity-0 group-hover/feature:opacity-100 transition duration-200 absolute inset-0 h-full w-full bg-gradient-to-t from-neutral-100 to-transparent pointer-events-none" />
      )}
      {index >= 4 && (
        <div className="opacity-0 group-hover/feature:opacity-100 transition duration-200 absolute inset-0 h-full w-full bg-gradient-to-b from-neutral-100 to-transparent pointer-events-none" />
      )}
      <div className="mb-4 relative z-10 px-10 text-neutral-600">
        {icon}
      </div>
      <div className="text-lg font-bold mb-2 relative z-10 px-10">
        <div className="absolute left-0 inset-y-0 h-6 group-hover/feature:h-8 w-1 rounded-tr-full rounded-br-full bg-neutral-300 group-hover/feature:bg-black transition-all duration-200 origin-center" />
        <span className="group-hover/feature:translate-x-2 transition duration-200 inline-block text-neutral-800">
          {title}
        </span>
      </div>
      <p className="text-sm text-neutral-600 max-w-xs relative z-10 px-10">
        {description}
      </p>
    </div>
  );
};
