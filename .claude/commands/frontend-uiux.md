# Frontend UI/UX Design Systems & Component Building

You are an expert frontend engineer and UI/UX designer. Build polished, production-grade interfaces using modern design systems. Apply these patterns for distinctive, non-generic frontends.

## Design System Stack Selection

| Need | Recommended | Why |
|------|-------------|-----|
| Rapid, polished UI | shadcn/ui + Tailwind | Copy-paste components, full customization |
| Enterprise dashboard | Tremor + shadcn/ui | Charts + data tables built-in |
| Web3/DeFi UI | RainbowKit + wagmi + shadcn | Wallet connection + DeFi patterns |
| Mobile-first | Tailwind + Radix Primitives | Accessible primitives, responsive |
| Animations | Framer Motion + Tailwind | Production animations without jank |
| 3D/WebGL | Three.js + React Three Fiber | 3D visuals in React |
| Charts/Data Viz | Recharts or D3 + visx | React-friendly charting |

## Component Architecture

### File Structure (Feature-Based)
```
src/
  components/
    ui/                    # Base design system (shadcn/ui components)
      button.tsx
      input.tsx
      card.tsx
      dialog.tsx
    features/
      wallet/
        connect-button.tsx
        balance-display.tsx
        network-switcher.tsx
      lending/
        borrow-form.tsx
        position-card.tsx
        ltv-gauge.tsx
      dashboard/
        stats-grid.tsx
        activity-feed.tsx
        chart-panel.tsx
    layouts/
      app-layout.tsx
      dashboard-layout.tsx
      auth-layout.tsx
  hooks/
    use-wallet.ts
    use-contract.ts
    use-media-query.ts
  lib/
    utils.ts
    constants.ts
    format.ts            # Number/date formatting
```

## Design Patterns That Avoid "AI Look"

### Color Systems (Not Generic)
```css
/* Don't use default Tailwind colors. Create a custom palette. */

/* Method 1: HSL-based theme (best for dark/light mode) */
:root {
  --background: 0 0% 100%;
  --foreground: 240 10% 3.9%;
  --primary: 262 83% 58%;      /* Custom purple, not default blue */
  --primary-foreground: 0 0% 98%;
  --secondary: 160 60% 45%;    /* Teal accent */
  --accent: 35 92% 60%;        /* Warm amber */
  --muted: 240 4.8% 95.9%;
  --destructive: 0 84% 60%;
  --border: 240 5.9% 90%;
  --ring: 262 83% 58%;
  --radius: 0.625rem;
}

.dark {
  --background: 240 10% 3.9%;
  --foreground: 0 0% 98%;
  --primary: 262 83% 68%;
  --muted: 240 3.7% 15.9%;
  --border: 240 3.7% 15.9%;
}
```

### Typography That Stands Out
```css
/* Use variable fonts for performance + fine control */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300..800&family=JetBrains+Mono:wght@400;600&display=swap');

/* Or more distinctive: */
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300..700&display=swap');
/* Space Grotesk = techy but warm, great for Web3 */

body { font-family: 'Space Grotesk', system-ui, sans-serif; }
code, .mono { font-family: 'JetBrains Mono', monospace; }

/* Type scale (modular scale ratio 1.25) */
.text-display { font-size: 3.052rem; line-height: 1.1; letter-spacing: -0.02em; }
.text-h1 { font-size: 2.441rem; line-height: 1.2; letter-spacing: -0.015em; }
.text-h2 { font-size: 1.953rem; line-height: 1.3; }
.text-h3 { font-size: 1.563rem; line-height: 1.4; }
.text-body { font-size: 1rem; line-height: 1.6; }
.text-small { font-size: 0.8rem; line-height: 1.5; }
```

### Micro-Interactions (What Makes UI Feel Premium)
```tsx
// Framer Motion patterns
import { motion, AnimatePresence } from 'framer-motion';

// Staggered list animation
const container = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.05 }
  }
};

const item = {
  hidden: { opacity: 0, y: 20 },
  show: { opacity: 1, y: 0 }
};

function ActivityFeed({ items }) {
  return (
    <motion.ul variants={container} initial="hidden" animate="show">
      {items.map(i => (
        <motion.li key={i.id} variants={item} layout>
          {i.content}
        </motion.li>
      ))}
    </motion.ul>
  );
}

// Number counter animation (great for dashboards)
function AnimatedNumber({ value }: { value: number }) {
  const spring = useSpring(value, { stiffness: 100, damping: 30 });
  const display = useTransform(spring, v => formatCurrency(v));
  return <motion.span>{display}</motion.span>;
}

// Hover card with 3D tilt effect
function TiltCard({ children }) {
  return (
    <motion.div
      whileHover={{ scale: 1.02, rotateY: 5, rotateX: -5 }}
      transition={{ type: "spring", stiffness: 300 }}
      style={{ perspective: 1000 }}
      className="rounded-xl border bg-card p-6 shadow-lg"
    >
      {children}
    </motion.div>
  );
}
```

## Web3 Frontend Patterns

### Wallet Connection (RainbowKit + wagmi)
```tsx
import { ConnectButton } from '@rainbow-me/rainbowkit';
import { useAccount, useBalance, useContractRead } from 'wagmi';

function WalletSection() {
  const { address, isConnected } = useAccount();
  const { data: balance } = useBalance({ address });

  return (
    <div className="flex items-center gap-4">
      <ConnectButton
        chainStatus="icon"
        showBalance={false}
        accountStatus={{
          smallScreen: 'avatar',
          largeScreen: 'full',
        }}
      />
      {isConnected && (
        <span className="text-sm text-muted-foreground">
          {formatEther(balance?.value ?? 0n)} ETH
        </span>
      )}
    </div>
  );
}
```

### Transaction Status UX
```tsx
function TransactionButton({ onSubmit }) {
  const [state, setState] = useState<'idle' | 'confirming' | 'pending' | 'success' | 'error'>('idle');

  return (
    <Button
      onClick={async () => {
        setState('confirming');  // Wallet popup
        try {
          const tx = await onSubmit();
          setState('pending');   // Waiting for confirmation
          await tx.wait();
          setState('success');
          setTimeout(() => setState('idle'), 3000);
        } catch (e) {
          setState('error');
          setTimeout(() => setState('idle'), 3000);
        }
      }}
      disabled={state !== 'idle'}
    >
      {state === 'idle' && 'Submit Transaction'}
      {state === 'confirming' && 'Confirm in Wallet...'}
      {state === 'pending' && <><Spinner /> Confirming...</>}
      {state === 'success' && <><CheckIcon /> Success!</>}
      {state === 'error' && 'Failed — Try Again'}
    </Button>
  );
}
```

### LTV Gauge Component (DeFi-specific)
```tsx
function LTVGauge({ currentLTV, maxLTV, liquidationLTV }: {
  currentLTV: number;
  maxLTV: number;
  liquidationLTV: number;
}) {
  const getColor = () => {
    if (currentLTV >= liquidationLTV) return 'text-destructive';
    if (currentLTV >= maxLTV * 0.8) return 'text-amber-500';
    return 'text-emerald-500';
  };

  return (
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span>LTV</span>
        <span className={getColor()}>{currentLTV.toFixed(1)}%</span>
      </div>
      <div className="relative h-2 rounded-full bg-muted overflow-hidden">
        {/* Current LTV bar */}
        <motion.div
          className={`absolute inset-y-0 left-0 rounded-full ${
            currentLTV >= liquidationLTV ? 'bg-destructive' :
            currentLTV >= maxLTV * 0.8 ? 'bg-amber-500' : 'bg-emerald-500'
          }`}
          initial={{ width: 0 }}
          animate={{ width: `${(currentLTV / 100) * 100}%` }}
        />
        {/* Max LTV marker */}
        <div
          className="absolute inset-y-0 w-0.5 bg-foreground/30"
          style={{ left: `${maxLTV}%` }}
        />
        {/* Liquidation marker */}
        <div
          className="absolute inset-y-0 w-0.5 bg-destructive"
          style={{ left: `${liquidationLTV}%` }}
        />
      </div>
      <div className="flex justify-between text-xs text-muted-foreground">
        <span>Safe</span>
        <span>Max {maxLTV}%</span>
        <span>Liq {liquidationLTV}%</span>
      </div>
    </div>
  );
}
```

## Design Resources & Inspiration Repositories

### Component Libraries to Pull From
- **shadcn/ui**: https://ui.shadcn.com — Copy-paste Radix + Tailwind components
- **Aceternity UI**: https://ui.aceternity.com — Premium animated components (cards, grids, effects)
- **Magic UI**: https://magicui.design — Animated components (marquees, borders, text effects)
- **Tremor**: https://tremor.so — Dashboard components (charts, KPI cards, tables)
- **daisyUI**: https://daisyui.com — Tailwind component classes
- **Animata**: https://animata.design — Copy-paste animated components
- **CultUI**: https://www.cult-ui.com — Experimental UI components
- **Luxe**: https://luxeui.com — Premium Tailwind components

### Design Inspiration
- **Dribbble Web3**: Search "DeFi dashboard", "Web3 UI", "crypto trading"
- **Mobbin**: https://mobbin.com — Real app UI patterns
- **Refero**: https://refero.design — Curated design references
- **Godly**: https://godly.website — Award-winning web design

### Icon Sets
- **Lucide**: https://lucide.dev — Clean, consistent (used by shadcn)
- **Phosphor**: https://phosphoricons.com — 6 weights per icon
- **Heroicons**: https://heroicons.com — By Tailwind team

## Accessibility Checklist
- [ ] All interactive elements keyboard-accessible
- [ ] Color contrast ratio ≥ 4.5:1 (text), ≥ 3:1 (large text/UI)
- [ ] Focus indicators visible
- [ ] Screen reader labels on icon-only buttons
- [ ] Reduced motion support: `prefers-reduced-motion` media query
- [ ] Form inputs have associated labels
- [ ] Error messages linked to inputs via `aria-describedby`

## Performance Patterns
- Lazy load below-fold components: `React.lazy()` + `Suspense`
- Use `next/image` or `<picture>` with WebP/AVIF
- Skeleton loaders for async content (never spinners for layout)
- Virtualize long lists: `@tanstack/react-virtual`
- Debounce search inputs: 300ms minimum
- Prefetch on hover: `<Link prefetch>` or `queryClient.prefetchQuery`
