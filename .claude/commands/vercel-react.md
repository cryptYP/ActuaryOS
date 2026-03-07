# Vercel Hosting + React Deployment Suite

You are an expert in Vercel platform, React (Next.js App Router), and production deployment workflows. Apply these patterns for seamless dev-to-production pipelines.

## Vercel Project Setup Workflow

### 1. Initialize Project
```bash
# Next.js (preferred for Vercel)
npx create-next-app@latest my-app --typescript --tailwind --eslint --app --src-dir --import-alias "@/*"

# Or Vite React (for SPAs without SSR)
npm create vite@latest my-app -- --template react-ts
```

### 2. Vercel CLI Setup
```bash
npm i -g vercel
vercel login
vercel link  # Links local project to Vercel project
vercel env pull .env.local  # Pull env vars to local
```

### 3. vercel.json Configuration
```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "framework": "nextjs",
  "regions": ["iad1"],
  "headers": [
    {
      "source": "/api/(.*)",
      "headers": [
        { "key": "Cache-Control", "value": "no-store, max-age=0" },
        { "key": "X-Content-Type-Options", "value": "nosniff" },
        { "key": "X-Frame-Options", "value": "DENY" }
      ]
    },
    {
      "source": "/(.*)",
      "headers": [
        { "key": "Strict-Transport-Security", "value": "max-age=63072000; includeSubDomains; preload" },
        { "key": "Referrer-Policy", "value": "strict-origin-when-cross-origin" },
        { "key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=()" }
      ]
    }
  ],
  "rewrites": [
    { "source": "/api/health", "destination": "/api/health" }
  ],
  "crons": [
    {
      "path": "/api/cron/cleanup",
      "schedule": "0 3 * * *"
    }
  ]
}
```

## React + Next.js Architecture on Vercel

### App Router Structure
```
src/
  app/
    layout.tsx              # Root layout (providers, fonts, metadata)
    page.tsx                # Homepage
    loading.tsx             # Root loading UI
    error.tsx               # Root error boundary
    not-found.tsx           # 404 page
    globals.css             # Global styles
    (marketing)/            # Route group (no URL segment)
      page.tsx              # /
      about/page.tsx        # /about
      pricing/page.tsx      # /pricing
    (dashboard)/            # Route group
      layout.tsx            # Dashboard layout (sidebar, nav)
      dashboard/page.tsx    # /dashboard
      settings/page.tsx     # /settings
    api/
      health/route.ts       # GET /api/health
      webhook/route.ts      # POST /api/webhook
      cron/
        cleanup/route.ts    # Vercel Cron
  components/
    ui/                     # shadcn/ui base components
    features/               # Feature-specific components
    providers/              # Context providers
  lib/
    db.ts                   # Database client (Prisma/Drizzle)
    auth.ts                 # Auth config
    utils.ts                # Utility functions
  hooks/                    # Custom React hooks
  types/                    # TypeScript types
```

### Root Layout Pattern
```tsx
// src/app/layout.tsx
import type { Metadata } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { Toaster } from "@/components/ui/sonner";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: { default: "MyApp", template: "%s | MyApp" },
  description: "...",
  metadataBase: new URL(process.env.NEXT_PUBLIC_URL!),
  openGraph: { type: "website", locale: "en_US" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} ${mono.variable} font-sans antialiased`}>
        <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
          {children}
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}
```

### Server vs Client Component Rules
```tsx
// DEFAULT: Server Component (runs on Vercel serverless/edge)
// Use for: data fetching, DB queries, secrets, heavy computation
export default async function DashboardPage() {
  const data = await db.query.users.findMany();  // Direct DB access
  return <UserList users={data} />;
}

// CLIENT: Only when you NEED browser APIs, state, effects, event handlers
"use client";
export function SearchInput() {
  const [query, setQuery] = useState("");
  // ...
}
```

### API Routes on Vercel
```tsx
// src/app/api/health/route.ts
import { NextResponse } from "next/server";

export const runtime = "edge";  // Edge Runtime (fastest, 0ms cold start)
// OR
export const runtime = "nodejs";  // Node.js Runtime (full Node API, longer cold starts)

export async function GET() {
  return NextResponse.json({
    status: "ok",
    version: process.env.VERCEL_GIT_COMMIT_SHA?.slice(0, 7) ?? "dev",
    region: process.env.VERCEL_REGION ?? "local",
    timestamp: new Date().toISOString(),
  });
}
```

### Vercel Edge Functions for Blockchain
```tsx
// src/app/api/price/route.ts
import { NextRequest, NextResponse } from "next/server";

export const runtime = "edge";
export const revalidate = 10;  // ISR: cache for 10 seconds

export async function GET(req: NextRequest) {
  const pair = req.nextUrl.searchParams.get("pair") ?? "ETH/USD";

  // Call Chainlink price feed via RPC
  const price = await fetchChainlinkPrice(pair);

  return NextResponse.json(
    { pair, price, timestamp: Date.now() },
    {
      headers: {
        "Cache-Control": "s-maxage=10, stale-while-revalidate=30",
      },
    }
  );
}
```

## Vercel Platform Features

### Environment Variables
```bash
# Set env vars per environment
vercel env add DATABASE_URL production
vercel env add DATABASE_URL preview
vercel env add DATABASE_URL development

# Naming convention
NEXT_PUBLIC_*   # Exposed to browser (public)
DATABASE_URL    # Server-only (secret)
VERCEL_*        # Auto-set by Vercel (read-only)
```

### Vercel KV (Redis)
```tsx
import { kv } from "@vercel/kv";

// Rate limiting
export async function rateLimit(ip: string, limit: number = 10, window: number = 60) {
  const key = `rate:${ip}`;
  const count = await kv.incr(key);
  if (count === 1) await kv.expire(key, window);
  return count <= limit;
}

// Session cache
export async function cacheSession(userId: string, data: any) {
  await kv.set(`session:${userId}`, data, { ex: 3600 });
}
```

### Vercel Blob (File Storage)
```tsx
import { put, del } from "@vercel/blob";

export async function POST(req: Request) {
  const form = await req.formData();
  const file = form.get("file") as File;

  const blob = await put(file.name, file, {
    access: "public",
    addRandomSuffix: true,
  });

  return Response.json({ url: blob.url });
}
```

### Vercel Postgres
```tsx
import { sql } from "@vercel/postgres";

// Direct SQL (edge-compatible)
export async function getUser(id: string) {
  const { rows } = await sql`SELECT * FROM users WHERE id = ${id}`;
  return rows[0];
}

// Or use with Drizzle ORM
import { drizzle } from "drizzle-orm/vercel-postgres";
import { sql as vercelSql } from "@vercel/postgres";
const db = drizzle(vercelSql);
```

### Vercel Analytics & Speed Insights
```tsx
// src/app/layout.tsx
import { Analytics } from "@vercel/analytics/react";
import { SpeedInsights } from "@vercel/speed-insights/next";

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        {children}
        <Analytics />
        <SpeedInsights />
      </body>
    </html>
  );
}
```

## Deployment Workflow

### Preview → Production Pipeline
```
Feature Branch → Push → Vercel Preview Deployment (unique URL)
                          ↓
                   Run checks (lint, type-check, tests)
                          ↓
                   Review preview URL
                          ↓
                   Merge to main → Vercel Production Deployment
```

### GitHub Integration (Automatic)
```bash
# Vercel auto-deploys on push. Configure in vercel.json:
{
  "git": {
    "deploymentEnabled": {
      "main": true,
      "staging": true
    }
  },
  "ignoreCommand": "git diff --quiet HEAD^ HEAD -- ./src ./package.json"
}
```

### Build Optimization
```js
// next.config.js
/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "standalone",           // Minimal production bundle
  experimental: {
    optimizePackageImports: [      // Tree-shake these packages
      "lucide-react",
      "@radix-ui/react-icons",
      "date-fns",
      "lodash-es",
    ],
  },
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "**.vercel-storage.com" },
    ],
    formats: ["image/avif", "image/webp"],
  },
  webpack: (config, { isServer }) => {
    // Required for ethers.js / web3 in browser
    if (!isServer) {
      config.resolve.fallback = {
        ...config.resolve.fallback,
        fs: false,
        net: false,
        tls: false,
      };
    }
    return config;
  },
};
module.exports = nextConfig;
```

### Monorepo on Vercel (Turborepo)
```
apps/
  web/           # Next.js frontend → Vercel
  api/           # Fastify/Hono backend → Vercel Functions
packages/
  ui/            # Shared component library
  contracts/     # Solidity/Rust smart contracts
  config/        # Shared tsconfig, eslint
turbo.json
```

```json
// Root vercel.json for monorepo
{
  "rootDirectory": "apps/web"
}
```

## Vercel + Web3 Integration Patterns

### Wallet-Gated Routes
```tsx
// middleware.ts
import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(req: NextRequest) {
  const authToken = req.cookies.get("wallet-auth")?.value;

  if (req.nextUrl.pathname.startsWith("/dashboard")) {
    if (!authToken) {
      return NextResponse.redirect(new URL("/connect", req.url));
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/settings/:path*"],
};
```

### SIWE (Sign-In With Ethereum)
```tsx
import { SiweMessage } from "siwe";

// API route: Generate nonce
export async function GET() {
  const nonce = generateNonce();
  await kv.set(`siwe:${nonce}`, true, { ex: 300 });
  return Response.json({ nonce });
}

// API route: Verify signature
export async function POST(req: Request) {
  const { message, signature } = await req.json();
  const siwe = new SiweMessage(message);
  const { data } = await siwe.verify({ signature });

  // Create session
  const token = await createJWT({ address: data.address });
  return new Response(null, {
    status: 200,
    headers: { "Set-Cookie": `wallet-auth=${token}; HttpOnly; Secure; Path=/` },
  });
}
```

## Common Pitfalls on Vercel

- **Cold starts**: Use Edge Runtime for latency-sensitive routes
- **Serverless timeout**: 10s (Hobby), 60s (Pro), 900s (Enterprise) — stream long responses
- **Bundle size**: Vercel Functions have 50MB limit — use `output: "standalone"` and tree-shake
- **ISR gotchas**: `revalidate` on page.tsx sets cache duration. Use `revalidatePath()` or `revalidateTag()` for on-demand
- **Middleware runs on EVERY request** — keep it fast, no DB calls
- **Environment leaks**: Never prefix secrets with `NEXT_PUBLIC_`
- **Web3 polyfills**: ethers.js and web3.js need Node polyfills in browser — configure webpack fallbacks
