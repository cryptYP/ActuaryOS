'use client';

import {
  Brain,
  Database,
  Shield,
  Zap,
  FileText,
  TrendingUp,
  CheckCircle,
  ArrowDown,
  GitBranch,
} from 'lucide-react';

interface TreeNode {
  icon: React.ReactNode;
  label: string;
  sublabel: string;
  color: string;
}

const PIPELINE_STEPS: TreeNode[] = [
  {
    icon: <Database className="h-5 w-5" />,
    label: 'Data Ingestion',
    sublabel: 'Event data, risk factors, historical claims',
    color: 'bg-neutral-900 text-white',
  },
  {
    icon: <Brain className="h-5 w-5" />,
    label: 'Gemini Extraction',
    sublabel: 'Structured feature extraction & event parsing',
    color: 'bg-neutral-800 text-white',
  },
  {
    icon: <TrendingUp className="h-5 w-5" />,
    label: 'Actuarial Engine',
    sublabel: 'Pricing, reserve impact, solvency stress test',
    color: 'bg-neutral-700 text-white',
  },
];

const DECISION_BRANCHES: { left: TreeNode; right: TreeNode } = {
  left: {
    icon: <CheckCircle className="h-5 w-5" />,
    label: 'Approve',
    sublabel: 'Risk within tolerance — issue policy',
    color: 'bg-emerald-600 text-white',
  },
  right: {
    icon: <Shield className="h-5 w-5" />,
    label: 'Review / Decline',
    sublabel: 'Exceeds threshold — flag for review',
    color: 'bg-neutral-400 text-white',
  },
};

const POST_STEPS: TreeNode[] = [
  {
    icon: <FileText className="h-5 w-5" />,
    label: 'Claude Memo',
    sublabel: 'Human-readable underwriting rationale',
    color: 'bg-neutral-800 text-white',
  },
  {
    icon: <Zap className="h-5 w-5" />,
    label: 'XRPL Settlement',
    sublabel: 'RLUSD payout on-chain with audit trail',
    color: 'bg-neutral-900 text-white',
  },
];

function NodeCard({ node, className }: { node: TreeNode; className?: string }) {
  return (
    <div
      className={`group relative rounded-xl ${node.color} px-5 py-4 transition-all duration-300 hover:scale-[1.03] hover:shadow-lg ${className ?? ''}`}
    >
      <div className="flex items-start gap-3">
        <div className="mt-0.5 flex-shrink-0 opacity-80">{node.icon}</div>
        <div>
          <p className="text-sm font-semibold">{node.label}</p>
          <p className="mt-0.5 text-xs opacity-70">{node.sublabel}</p>
        </div>
      </div>
    </div>
  );
}

function Connector({ className }: { className?: string }) {
  return (
    <div className={`flex justify-center ${className ?? ''}`}>
      <div className="flex flex-col items-center">
        <div className="h-6 w-px bg-neutral-300" />
        <ArrowDown className="h-4 w-4 text-neutral-400 -mt-1" />
      </div>
    </div>
  );
}

export function AILogicTree() {
  return (
    <div className="w-full py-20 lg:py-32">
      <div className="container mx-auto px-4">
        {/* Header */}
        <div className="mb-12">
          <div className="inline-flex items-center rounded-full border border-neutral-200 bg-white px-3 py-1 text-xs font-semibold text-neutral-900 mb-4">
            AI-Powered
          </div>
          <h2 className="text-3xl md:text-5xl tracking-tighter lg:max-w-xl font-regular text-neutral-900">
            How the AI System Works
          </h2>
          <p className="mt-3 text-lg max-w-xl leading-relaxed tracking-tight text-neutral-500">
            Dual-AI pipeline from raw event data to on-chain settlement — every
            decision auditable, every payout automatic.
          </p>
        </div>

        {/* Logic Tree */}
        <div className="max-w-2xl mx-auto">
          {/* Linear pipeline steps */}
          {PIPELINE_STEPS.map((step, i) => (
            <div key={step.label}>
              <NodeCard node={step} />
              <Connector />
            </div>
          ))}

          {/* Decision node */}
          <div className="relative rounded-xl border-2 border-dashed border-neutral-300 bg-white px-5 py-4">
            <div className="flex items-start gap-3">
              <div className="mt-0.5 flex-shrink-0 text-neutral-700">
                <GitBranch className="h-5 w-5" />
              </div>
              <div>
                <p className="text-sm font-semibold text-neutral-900">
                  Risk Decision
                </p>
                <p className="mt-0.5 text-xs text-neutral-500">
                  Probability, reserve sufficiency, concentration score
                </p>
              </div>
            </div>
          </div>

          {/* Branch connectors */}
          <div className="relative h-10">
            {/* Center vertical line */}
            <div className="absolute left-1/2 top-0 h-4 w-px bg-neutral-300 -translate-x-1/2" />
            {/* Horizontal bar */}
            <div className="absolute top-4 left-[25%] right-[25%] h-px bg-neutral-300" />
            {/* Left drop */}
            <div className="absolute top-4 left-[25%] h-6 w-px bg-neutral-300">
              <ArrowDown className="h-4 w-4 text-neutral-400 absolute -bottom-2 -left-[7px]" />
            </div>
            {/* Right drop */}
            <div className="absolute top-4 right-[25%] h-6 w-px bg-neutral-300">
              <ArrowDown className="h-4 w-4 text-neutral-400 absolute -bottom-2 -left-[7px]" />
            </div>
          </div>

          {/* Branch cards */}
          <div className="grid grid-cols-2 gap-4">
            <NodeCard node={DECISION_BRANCHES.left} />
            <NodeCard node={DECISION_BRANCHES.right} />
          </div>

          {/* Merge connectors */}
          <div className="relative h-10">
            {/* Left rise */}
            <div className="absolute top-0 left-[25%] h-4 w-px bg-neutral-300" />
            {/* Right rise */}
            <div className="absolute top-0 right-[25%] h-4 w-px bg-neutral-300" />
            {/* Horizontal bar */}
            <div className="absolute top-4 left-[25%] right-[25%] h-px bg-neutral-300" />
            {/* Center drop */}
            <div className="absolute left-1/2 top-4 h-6 w-px bg-neutral-300 -translate-x-1/2">
              <ArrowDown className="h-4 w-4 text-neutral-400 absolute -bottom-2 -left-[7px]" />
            </div>
          </div>

          {/* Post-decision steps */}
          {POST_STEPS.map((step, i) => (
            <div key={step.label}>
              <NodeCard node={step} />
              {i < POST_STEPS.length - 1 && <Connector />}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
