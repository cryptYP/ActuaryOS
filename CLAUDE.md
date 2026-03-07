# Project: Vibecode

## Custom Skills (Slash Commands)

All skills live in `.claude/commands/`. Use them by typing the command name.

### Blockchain & Web3
- `/chainlink-rust` — Chainlink Runtime Environment (CRE), CCIP cross-chain protocol, privacy (DECO, threshold encryption, ZK), VRF, data feeds, Automation, custom capabilities in Rust
- `/blockchain-rust` — Solana/Anchor, Substrate/FRAME/ink!, CosmWasm, ZK (arkworks), serialization (Borsh, SCALE), off-chain tooling (ethers-rs, alloy, subxt)
- `/oracle-suite` — Multi-oracle aggregation (Chainlink + Pyth + Redstone + Band + API3 + UMA), failover chains, TWAP, flash loan protection, cross-chain relay
- `/defi-lending` — Uncollateralized LTV loans, on-chain credit scoring, risk tranching (senior/junior), KYC integration (Synaps, Sumsub, WorldID, PolygonID), ZK-KYC, default handling, soulbound credentials

### Payments & Finance
- `/x402-finance` — x402 HTTP payment protocol (Coinbase), pay-per-API-call, Rust client, financial calculators (LTV, amortization, APR/APY, impermanent loss, VaR, Sharpe ratio, price impact), token math utilities

### Infrastructure & Deployment
- `/vercel-react` — Vercel hosting, Next.js App Router, React architecture, Edge/Serverless Functions, Vercel KV/Blob/Postgres, ISR, SIWE auth, Web3 integration, monorepo (Turborepo), deployment pipeline
- `/docker` — Multi-stage builds (Rust, Node, Python), Docker Compose (dev + prod), BuildKit secrets, networking, volume patterns, security hardening
- `/selenium` — Browser automation, Page Object Model, wait strategies, anti-detection/stealth, Shadow DOM, proxy rotation, Selenium Grid, CI integration

### Frontend & Design
- `/fullstack` — Stack selection, scaffolding workflows, DB patterns, auth (JWT, RBAC, OAuth), caching (Redis, ISR), API design (tRPC vs REST), deployment, security
- `/frontend-uiux` — Design systems (shadcn/ui, Aceternity, Magic UI, Tremor), Web3 UI (RainbowKit, wagmi), micro-interactions (Framer Motion), LTV gauge, color/typography systems, component repos, accessibility

### Verification & QA
- `/verify-blockchain` — Smart contract security audit, economic model review, oracle integrity, gas optimization, test coverage thresholds, deployment checklist, verification report generation
- `/verify-fullstack` — Architecture review, API correctness, database integrity, auth & OWASP top 10, performance audit (Core Web Vitals, bundle size), Vercel deployment readiness
- `/verify-uiux` — Visual consistency (spacing, typography, color), interaction quality (all states), WCAG 2.1 AA accessibility, responsive design (320px-2560px), component completeness, Web3 states

### AI & Agentic Systems
- `/agentic-ai` — Investigative AI stack: Gemini 2.5 Pro (long-context reasoning), scene reconstruction (vision), real-time evidence analysis (Overshoot pattern), LiveKit (voice interface), ChromaDB (cross-case vector memory), AfterQuery (structured DB queries), Browserbase (web scraping), Lyria/TTS (audio briefings), LangGraph orchestration
- `/nanobanana-vision` — NanoBanana 2 visual analysis pipeline: evidence photo enhancement (footprint, fingerprint, wound, blood pattern, tire track, document), scene reconstruction from partial photos, measurement from reference objects (ArUco markers), scene diagram generation (SVG), voice-vision interoperability (LiveKit + camera), cross-case pattern matching

### Multimodal AI & Model Orchestration
- `/multimodal-ai` — Cross-modal AI pipelines combining text, vision, audio, video; provider abstraction (Anthropic, OpenAI, Google, Replicate), CLIP/CLAP cross-modal embeddings, composite pipelines (video→summary→audio, image+audio→description, document→multilingual audio), vector DB integration
- `/realtime-ai` — Real-time AI streaming via WebRTC/WebSocket; LiveKit Agents (voice+video), OpenAI Realtime API, custom WebSocket streaming with sentence-level TTS, VAD, interruption handling, speculative processing, client-side audio pipeline, latency optimization
- `/generative-media` — Image generation (DALL-E 3, Flux Pro, SD 3.5, ControlNet), video generation (Runway Gen-3, Kling, Luma), voice synthesis & cloning (ElevenLabs), sound effects, music generation (Suno, MusicGen), post-processing (ffmpeg, Sharp), composite pipelines (text→image→video→music)
- `/ai-orchestration` — Multi-model routing (intent→model), fallback chains with retry, unified provider clients (Anthropic/OpenAI/Google), LangGraph agent orchestration, Anthropic Agent SDK, cost tracking & budget enforcement, Redis caching, Langfuse observability, multi-model consensus

## General Conventions

- Use TypeScript with strict mode for all JS/TS projects
- Use Rust 2021 edition for all Rust projects
- Prefer composition over inheritance
- Write tests alongside features
- Use environment variables for all configuration — never hardcode secrets
- Use exact dependency versions (no ^ or ~ in package.json)
- Deploy frontend to Vercel, use Edge Runtime where possible
- All visual analysis preserves original evidence (never modify originals)
