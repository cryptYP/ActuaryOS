'use client';

import { useState, useCallback } from 'react';
import Link from 'next/link';
import { SpiralAnimation } from '@/components/ui/spiral-animation';
import { FeaturesSectionWithHoverEffects } from '@/components/ui/feature-section-with-hover-effects';
import { AILogicTree } from '@/components/ui/ai-logic-tree';
import { Shield, ArrowRight, Zap } from 'lucide-react';

export default function LandingPage() {
  const [revealed, setRevealed] = useState(false);

  const handleAnimationReady = useCallback(() => {
    setRevealed(true);
  }, []);

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-black">
      {/* ─── HERO SECTION ─── */}
      <section className="relative h-screen overflow-hidden">
        {/* Spiral animation — full-screen behind everything, low opacity */}
        <SpiralAnimation onAnimationReady={handleAnimationReady} opacity={0.18} />

        {/* Top Header */}
        <div className="absolute top-0 left-0 right-0 z-20 border-b border-white/10">
          <div className="container mx-auto px-4 lg:px-8 py-3 lg:py-4 flex items-center justify-between">
            <div className="flex items-center gap-2 lg:gap-4">
              <Shield className="h-5 w-5 lg:h-6 lg:w-6 text-white" />
              <div className="font-mono text-white text-xl lg:text-2xl font-bold tracking-widest">
                ACTUARY<span className="text-white/40">OS</span>
              </div>
            </div>
            <Link
              href="/dashboard"
              className="text-white/60 hover:text-white text-xs lg:text-sm font-mono border border-white/20 px-4 py-1.5 hover:border-white/60 transition-all"
            >
              LAUNCH DASHBOARD
            </Link>
          </div>
        </div>

        {/* Centered hero content */}
        <div className="absolute inset-0 z-10 flex items-center justify-center">
          <div className="text-center px-6 max-w-3xl">
            {/* Title */}
            <h1 className="text-4xl sm:text-5xl lg:text-7xl font-bold text-white font-mono tracking-wider leading-tight">
              INSURANCE THAT
              <br />
              EXECUTES{' '}
              <span className="text-white/40">ITSELF.</span>
            </h1>

            {/* Subtitle + buttons — fade in after spiral reverses */}
            <div
              className={`transition-all duration-1000 ease-out ${
                revealed
                  ? 'opacity-100 translate-y-0'
                  : 'opacity-0 translate-y-6'
              }`}
            >
              <p className="mt-6 lg:mt-8 text-sm lg:text-lg text-white/90 font-mono leading-relaxed max-w-2xl mx-auto">
                Model risk, analyze claims, and generate actuarial insights
                across any industry. AI-powered underwriting, predictive
                modeling, automated reporting, and institutional-grade reserve
                management.
              </p>

              <div className="mt-8 lg:mt-10 flex flex-col sm:flex-row items-center justify-center gap-3 lg:gap-4">
                <Link
                  href="/dashboard"
                  className="group relative px-6 lg:px-8 py-2.5 lg:py-3 bg-white text-black font-mono text-xs lg:text-sm border border-white hover:bg-transparent hover:text-white transition-all duration-300 flex items-center gap-2"
                >
                  <span className="absolute -top-1 -left-1 w-2 h-2 border-t border-l border-white opacity-0 group-hover:opacity-100 transition-opacity" />
                  <span className="absolute -bottom-1 -right-1 w-2 h-2 border-b border-r border-white opacity-0 group-hover:opacity-100 transition-opacity" />
                  LAUNCH DASHBOARD
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>

                <Link
                  href="/underwrite"
                  className="px-6 lg:px-8 py-2.5 lg:py-3 bg-transparent border border-white/30 text-white font-mono text-xs lg:text-sm hover:bg-white hover:text-black hover:border-white transition-all duration-300"
                >
                  TRY UNDERWRITING
                </Link>
              </div>
            </div>

            {/* Bottom notation */}
            <div
              className={`mt-12 flex items-center justify-center gap-3 transition-all duration-1000 delay-300 ${
                revealed ? 'opacity-40' : 'opacity-0'
              }`}
            >
              <div className="w-12 h-px bg-white" />
              <Zap className="h-3 w-3 text-white" />
              <span className="text-white text-[9px] font-mono tracking-widest">
                ACTUARYOS.PROTOCOL
              </span>
              <Zap className="h-3 w-3 text-white" />
              <div className="w-12 h-px bg-white" />
            </div>
          </div>
        </div>

        {/* Corner accents */}
        <div className="absolute top-0 left-0 w-8 h-8 lg:w-12 lg:h-12 border-t-2 border-l-2 border-white/20 z-20" />
        <div className="absolute top-0 right-0 w-8 h-8 lg:w-12 lg:h-12 border-t-2 border-r-2 border-white/20 z-20" />
        <div className="absolute bottom-0 left-0 w-8 h-8 lg:w-12 lg:h-12 border-b-2 border-l-2 border-white/20 z-20" />
        <div className="absolute bottom-0 right-0 w-8 h-8 lg:w-12 lg:h-12 border-b-2 border-r-2 border-white/20 z-20" />

        {/* Bottom bar */}
        <div className="absolute left-0 right-0 bottom-0 z-20 border-t border-white/10 bg-black/60 backdrop-blur-sm">
          <div className="container mx-auto px-4 lg:px-8 py-2 lg:py-3 flex items-center justify-between">
            <div className="flex items-center gap-3 lg:gap-6 text-[8px] lg:text-[9px] font-mono text-white/30">
              <span>SYSTEM.ACTIVE</span>
              <div className="hidden lg:flex gap-1">
                {[12, 8, 16, 6, 14, 10, 18, 4].map((h, i) => (
                  <div key={i} className="w-1 bg-white/20" style={{ height: `${h}px` }} />
                ))}
              </div>
              <span>V1.0.0</span>
            </div>
            <div className="flex items-center gap-4 text-[8px] lg:text-[9px] font-mono text-white/30">
              <div className="hidden lg:flex gap-3">
                {['XRPL', 'LIQUID', 'CLAUDE', 'GEMINI'].map((s) => (
                  <span key={s}>{s}</span>
                ))}
              </div>
              <div className="flex gap-1">
                <div className="w-1 h-1 bg-white/40 rounded-full animate-pulse" />
                <div className="w-1 h-1 bg-white/30 rounded-full animate-pulse" style={{ animationDelay: '0.2s' }} />
                <div className="w-1 h-1 bg-white/20 rounded-full animate-pulse" style={{ animationDelay: '0.4s' }} />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── FEATURES WITH HOVER EFFECTS ─── */}
      <section className="bg-white py-20">
        <div className="container mx-auto px-4">
          <div className="text-center mb-4">
            <p className="text-xs font-mono uppercase tracking-widest text-neutral-500 mb-3">
              Capabilities
            </p>
            <h2 className="text-3xl md:text-4xl font-bold text-neutral-900 tracking-tight">
              Built for Risk Professionals
            </h2>
            <p className="mt-3 text-neutral-500 max-w-xl mx-auto">
              Every component engineered for institutional-grade actuarial risk infrastructure.
            </p>
          </div>
          <FeaturesSectionWithHoverEffects />
        </div>
      </section>

      {/* ─── AI LOGIC TREE ─── */}
      <section className="bg-neutral-50">
        <AILogicTree />
      </section>

      {/* ─── SPONSOR BADGES ─── */}
      <section className="bg-white py-16 border-t border-neutral-200">
        <div className="container mx-auto px-4">
          <p className="mb-6 text-center text-xs font-mono uppercase tracking-widest text-neutral-400">
            Powered By
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4">
            {['XRPL', 'RLUSD', 'Liquid Network', 'Anthropic Claude', 'Google Gemini', 'Drizzle ORM'].map((name) => (
              <span
                key={name}
                className="rounded-full border border-neutral-200 bg-white px-4 py-1.5 font-mono text-xs text-neutral-600 hover:border-black hover:text-black transition-colors"
              >
                {name}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* ─── FOOTER ─── */}
      <footer className="bg-black border-t border-white/10 py-8">
        <div className="container mx-auto px-4 text-center">
          <div className="flex items-center justify-center gap-2 mb-3">
            <Shield className="h-4 w-4 text-white/60" />
            <span className="font-mono text-sm text-white/60 tracking-wider">
              ACTUARY<span className="text-white/30">OS</span>
            </span>
          </div>
          <p className="text-white/30 text-xs font-mono">
            A unified platform for actuarial risk assessment, predictive modeling,
            and reporting across insurance, finance, healthcare, and logistics.
          </p>
        </div>
      </footer>
    </div>
  );
}
