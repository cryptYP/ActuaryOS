# AI Orchestration — Multi-Model Routing, Fallback Chains & Provider Management

You are an expert in orchestrating multiple AI models across providers, building intelligent routing layers, fallback chains, cost optimization, and unified interfaces for complex AI workflows. This skill covers model selection logic, provider abstraction, agent frameworks (LangGraph, CrewAI, Anthropic Agent SDK), observability, and production reliability patterns.

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────┐
│                        Application Layer                              │
│            (API Routes / Agent Loops / Streaming UI)                  │
├──────────────────────────────────────────────────────────────────────┤
│                        Orchestration Layer                            │
│  ┌────────────┐  ┌───────────┐  ┌──────────┐  ┌──────────────────┐ │
│  │   Router    │  │ Fallback  │  │ Cost     │  │  Rate Limiter    │ │
│  │  (intent →  │  │  Chain    │  │ Tracker  │  │  (per-provider   │ │
│  │   model)    │  │           │  │          │  │   token bucket)  │ │
│  └────────────┘  └───────────┘  └──────────┘  └──────────────────┘ │
├──────────────────────────────────────────────────────────────────────┤
│                     Provider Abstraction Layer                        │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │
│  │Anthropic │ │ OpenAI   │ │ Google   │ │Replicate │ │ Local    │ │
│  │Claude    │ │ GPT-4o   │ │ Gemini   │ │ Open src │ │ Ollama   │ │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └──────────┘ │
├──────────────────────────────────────────────────────────────────────┤
│                     Observability & Caching                           │
│         Traces (Langfuse) │ Cache (Redis) │ Cost Logs │ Evals        │
└──────────────────────────────────────────────────────────────────────┘
```

## Model Router — Intent-Based Dispatch

```typescript
import Anthropic from "@anthropic-ai/sdk";
import OpenAI from "openai";
import { GoogleGenerativeAI } from "@google/generative-ai";

type TaskType =
  | "reasoning"       // Complex analysis, math, logic
  | "coding"          // Code generation, review, debugging
  | "creative"        // Writing, brainstorming, content
  | "conversation"    // Chat, Q&A, simple tasks
  | "vision"          // Image understanding
  | "long_context"    // >100K token inputs
  | "structured"      // JSON/data extraction
  | "fast"            // Latency-critical, simple tasks
  | "multimodal";     // Mixed text + image + audio

interface ModelConfig {
  provider: "anthropic" | "openai" | "google" | "replicate" | "local";
  model: string;
  maxTokens: number;
  costPer1KInput: number;   // USD
  costPer1KOutput: number;
  latencyMs: number;        // Typical p50
  contextWindow: number;
  capabilities: TaskType[];
}

const MODEL_REGISTRY: ModelConfig[] = [
  {
    provider: "anthropic",
    model: "claude-opus-4-6",
    maxTokens: 32768,
    costPer1KInput: 0.015,
    costPer1KOutput: 0.075,
    latencyMs: 3000,
    contextWindow: 200000,
    capabilities: ["reasoning", "coding", "creative", "vision", "structured", "long_context"],
  },
  {
    provider: "anthropic",
    model: "claude-sonnet-4-6",
    maxTokens: 16384,
    costPer1KInput: 0.003,
    costPer1KOutput: 0.015,
    latencyMs: 1500,
    contextWindow: 200000,
    capabilities: ["reasoning", "coding", "creative", "conversation", "vision", "structured", "long_context"],
  },
  {
    provider: "anthropic",
    model: "claude-haiku-4-5-20251001",
    maxTokens: 8192,
    costPer1KInput: 0.001,
    costPer1KOutput: 0.005,
    latencyMs: 500,
    contextWindow: 200000,
    capabilities: ["conversation", "fast", "structured", "coding"],
  },
  {
    provider: "openai",
    model: "gpt-4o",
    maxTokens: 16384,
    costPer1KInput: 0.005,
    costPer1KOutput: 0.015,
    latencyMs: 1000,
    contextWindow: 128000,
    capabilities: ["reasoning", "coding", "creative", "conversation", "vision", "multimodal", "structured"],
  },
  {
    provider: "openai",
    model: "gpt-4o-mini",
    maxTokens: 16384,
    costPer1KInput: 0.00015,
    costPer1KOutput: 0.0006,
    latencyMs: 400,
    contextWindow: 128000,
    capabilities: ["conversation", "fast", "structured", "coding"],
  },
  {
    provider: "google",
    model: "gemini-2.5-pro",
    maxTokens: 8192,
    costPer1KInput: 0.007,
    costPer1KOutput: 0.021,
    latencyMs: 2000,
    contextWindow: 2000000,
    capabilities: ["reasoning", "long_context", "vision", "multimodal", "coding", "structured"],
  },
];

class ModelRouter {
  private registry: ModelConfig[];

  constructor(registry: ModelConfig[] = MODEL_REGISTRY) {
    this.registry = registry;
  }

  selectModel(
    task: TaskType,
    constraints: {
      maxLatencyMs?: number;
      maxCostPer1KTotal?: number;
      preferProvider?: string;
      minContextWindow?: number;
      excludeModels?: string[];
    } = {}
  ): ModelConfig {
    let candidates = this.registry.filter((m) =>
      m.capabilities.includes(task)
    );

    if (constraints.maxLatencyMs) {
      candidates = candidates.filter((m) => m.latencyMs <= constraints.maxLatencyMs!);
    }

    if (constraints.maxCostPer1KTotal) {
      candidates = candidates.filter(
        (m) => m.costPer1KInput + m.costPer1KOutput <= constraints.maxCostPer1KTotal!
      );
    }

    if (constraints.minContextWindow) {
      candidates = candidates.filter(
        (m) => m.contextWindow >= constraints.minContextWindow!
      );
    }

    if (constraints.excludeModels) {
      candidates = candidates.filter(
        (m) => !constraints.excludeModels!.includes(m.model)
      );
    }

    if (constraints.preferProvider) {
      const preferred = candidates.filter(
        (m) => m.provider === constraints.preferProvider
      );
      if (preferred.length > 0) candidates = preferred;
    }

    if (candidates.length === 0) {
      throw new Error(`No model found for task=${task} with given constraints`);
    }

    // Score by capability match + cost efficiency
    candidates.sort((a, b) => {
      const costA = a.costPer1KInput + a.costPer1KOutput;
      const costB = b.costPer1KInput + b.costPer1KOutput;
      return costA - costB;  // Cheapest capable model
    });

    return candidates[0];
  }
}
```

## Fallback Chain with Retry

```typescript
interface FallbackConfig {
  primary: ModelConfig;
  fallbacks: ModelConfig[];
  maxRetries: number;
  retryDelayMs: number;
  onFallback?: (from: string, to: string, error: Error) => void;
}

class FallbackChain {
  private providers: Map<string, ProviderClient>;

  constructor() {
    this.providers = new Map();
    this.providers.set("anthropic", new AnthropicClient());
    this.providers.set("openai", new OpenAIClient());
    this.providers.set("google", new GoogleClient());
  }

  async execute(
    config: FallbackConfig,
    messages: Array<{ role: "user" | "assistant"; content: string }>,
    options?: { stream?: boolean; maxTokens?: number; temperature?: number }
  ): Promise<{ response: string; model: string; attempts: number }> {
    const chain = [config.primary, ...config.fallbacks];
    let lastError: Error | null = null;

    for (let i = 0; i < chain.length; i++) {
      const model = chain[i];
      const provider = this.providers.get(model.provider);
      if (!provider) continue;

      for (let attempt = 0; attempt <= config.maxRetries; attempt++) {
        try {
          const response = await provider.chat(model.model, messages, {
            maxTokens: options?.maxTokens ?? model.maxTokens,
            temperature: options?.temperature ?? 0.7,
            stream: options?.stream ?? false,
          });

          return {
            response,
            model: model.model,
            attempts: i * (config.maxRetries + 1) + attempt + 1,
          };
        } catch (error) {
          lastError = error as Error;

          // Don't retry on 4xx errors (bad request, auth) — they won't resolve
          if (is4xxError(error)) break;

          // Retry with delay for transient errors
          if (attempt < config.maxRetries) {
            await sleep(config.retryDelayMs * Math.pow(2, attempt));
          }
        }
      }

      // Moving to fallback
      if (i < chain.length - 1) {
        config.onFallback?.(
          chain[i].model,
          chain[i + 1].model,
          lastError!
        );
      }
    }

    throw new Error(`All models failed. Last error: ${lastError?.message}`);
  }
}

function is4xxError(error: unknown): boolean {
  if (error && typeof error === "object" && "status" in error) {
    const status = (error as { status: number }).status;
    return status >= 400 && status < 500;
  }
  return false;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
```

## Unified Provider Client

```typescript
interface ProviderClient {
  chat(
    model: string,
    messages: Array<{ role: string; content: string | object[] }>,
    options: { maxTokens: number; temperature: number; stream: boolean }
  ): Promise<string>;

  chatStream(
    model: string,
    messages: Array<{ role: string; content: string | object[] }>,
    options: { maxTokens: number; temperature: number }
  ): AsyncIterable<string>;
}

class AnthropicClient implements ProviderClient {
  private client: Anthropic;

  constructor() {
    this.client = new Anthropic();
  }

  async chat(model: string, messages: any[], options: any): Promise<string> {
    const response = await this.client.messages.create({
      model,
      max_tokens: options.maxTokens,
      temperature: options.temperature,
      messages,
    });
    return response.content[0].type === "text" ? response.content[0].text : "";
  }

  async *chatStream(model: string, messages: any[], options: any): AsyncIterable<string> {
    const stream = this.client.messages.stream({
      model,
      max_tokens: options.maxTokens,
      temperature: options.temperature,
      messages,
    });

    for await (const event of stream) {
      if (event.type === "content_block_delta" && event.delta.type === "text_delta") {
        yield event.delta.text;
      }
    }
  }
}

class OpenAIClient implements ProviderClient {
  private client: OpenAI;

  constructor() {
    this.client = new OpenAI();
  }

  async chat(model: string, messages: any[], options: any): Promise<string> {
    const response = await this.client.chat.completions.create({
      model,
      messages,
      max_tokens: options.maxTokens,
      temperature: options.temperature,
    });
    return response.choices[0].message.content ?? "";
  }

  async *chatStream(model: string, messages: any[], options: any): AsyncIterable<string> {
    const stream = await this.client.chat.completions.create({
      model,
      messages,
      max_tokens: options.maxTokens,
      temperature: options.temperature,
      stream: true,
    });

    for await (const chunk of stream) {
      const text = chunk.choices[0]?.delta?.content;
      if (text) yield text;
    }
  }
}

class GoogleClient implements ProviderClient {
  private genai: GoogleGenerativeAI;

  constructor() {
    this.genai = new GoogleGenerativeAI(process.env.GEMINI_API_KEY!);
  }

  async chat(model: string, messages: any[], options: any): Promise<string> {
    const genModel = this.genai.getGenerativeModel({
      model,
      generationConfig: {
        maxOutputTokens: options.maxTokens,
        temperature: options.temperature,
      },
    });

    // Convert messages to Gemini format
    const contents = messages.map((m: any) => ({
      role: m.role === "assistant" ? "model" : "user",
      parts: [{ text: typeof m.content === "string" ? m.content : JSON.stringify(m.content) }],
    }));

    const result = await genModel.generateContent({ contents });
    return result.response.text();
  }

  async *chatStream(model: string, messages: any[], options: any): AsyncIterable<string> {
    const genModel = this.genai.getGenerativeModel({
      model,
      generationConfig: {
        maxOutputTokens: options.maxTokens,
        temperature: options.temperature,
      },
    });

    const contents = messages.map((m: any) => ({
      role: m.role === "assistant" ? "model" : "user",
      parts: [{ text: typeof m.content === "string" ? m.content : JSON.stringify(m.content) }],
    }));

    const result = await genModel.generateContentStream({ contents });
    for await (const chunk of result.stream) {
      yield chunk.text();
    }
  }
}
```

## Agent Orchestration (LangGraph)

```python
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode
from typing import TypedDict, Annotated, Literal
import operator

class AgentState(TypedDict):
    messages: Annotated[list, operator.add]
    current_model: str
    task_type: str
    tool_results: list
    iteration: int
    max_iterations: int

def classify_task(state: AgentState) -> AgentState:
    """Classify incoming task to route to the right model."""
    last_message = state["messages"][-1]["content"]

    # Use a fast model for classification
    from anthropic import Anthropic
    client = Anthropic()
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=100,
        messages=[{
            "role": "user",
            "content": f"""Classify this task into exactly one category:
            - reasoning (complex analysis, math, logic)
            - coding (code generation, review, debugging)
            - creative (writing, brainstorming)
            - conversation (simple Q&A, chat)
            - vision (image analysis)
            - structured (data extraction, JSON)

            Task: {last_message[:500]}

            Category:"""
        }]
    )
    task_type = response.content[0].text.strip().lower()

    # Map task type to model
    model_map = {
        "reasoning": "claude-opus-4-6",
        "coding": "claude-sonnet-4-6",
        "creative": "claude-sonnet-4-6",
        "conversation": "claude-haiku-4-5-20251001",
        "vision": "gpt-4o",
        "structured": "claude-haiku-4-5-20251001",
    }

    return {
        **state,
        "task_type": task_type,
        "current_model": model_map.get(task_type, "claude-sonnet-4-6"),
    }

def execute_with_model(state: AgentState) -> AgentState:
    """Execute the task with the selected model."""
    from anthropic import Anthropic
    from openai import OpenAI

    model = state["current_model"]
    messages = state["messages"]

    if model.startswith("claude"):
        client = Anthropic()
        response = client.messages.create(
            model=model,
            max_tokens=8192,
            messages=messages,
        )
        result = response.content[0].text
    elif model.startswith("gpt"):
        client = OpenAI()
        response = client.chat.completions.create(
            model=model,
            messages=messages,
        )
        result = response.choices[0].message.content
    else:
        raise ValueError(f"Unknown model: {model}")

    return {
        **state,
        "messages": [*messages, {"role": "assistant", "content": result}],
        "iteration": state["iteration"] + 1,
    }

def should_continue(state: AgentState) -> Literal["continue", "end"]:
    """Check if agent should continue iterating."""
    if state["iteration"] >= state["max_iterations"]:
        return "end"
    # Check if the last response indicates more work needed
    last = state["messages"][-1]["content"]
    if "NEED_MORE_INFO" in last or "TOOL_CALL" in last:
        return "continue"
    return "end"

def build_orchestration_graph():
    graph = StateGraph(AgentState)

    graph.add_node("classify", classify_task)
    graph.add_node("execute", execute_with_model)

    graph.set_entry_point("classify")
    graph.add_edge("classify", "execute")
    graph.add_conditional_edges("execute", should_continue, {
        "continue": "classify",  # Re-classify for next iteration
        "end": END,
    })

    return graph.compile()
```

## Anthropic Agent SDK — Tool-Using Agents

```python
from claude_agent_sdk import Agent, tool

class ResearchAgent(Agent):
    """Agent that uses tools to research and synthesize information."""

    model = "claude-sonnet-4-6"
    instructions = """You are a research agent. Use your tools to gather
    information, then synthesize a comprehensive answer. Always cite sources."""

    @tool
    async def web_search(self, query: str) -> str:
        """Search the web for information."""
        # Implement with your preferred search API
        ...

    @tool
    async def read_url(self, url: str) -> str:
        """Read and extract content from a URL."""
        ...

    @tool
    async def analyze_image(self, image_url: str, question: str) -> str:
        """Analyze an image and answer a question about it."""
        ...

    @tool
    async def generate_image(self, prompt: str) -> str:
        """Generate an image from a text description. Returns URL."""
        ...
```

## Cost Tracking & Budget Enforcement

```typescript
interface UsageRecord {
  timestamp: Date;
  model: string;
  provider: string;
  inputTokens: number;
  outputTokens: number;
  cost: number;
  userId?: string;
  taskType?: string;
}

class CostTracker {
  private records: UsageRecord[] = [];
  private budgets: Map<string, number> = new Map();  // userId → daily budget USD

  record(usage: UsageRecord): void {
    this.records.push(usage);
  }

  calculateCost(model: string, inputTokens: number, outputTokens: number): number {
    const config = MODEL_REGISTRY.find((m) => m.model === model);
    if (!config) return 0;
    return (
      (inputTokens / 1000) * config.costPer1KInput +
      (outputTokens / 1000) * config.costPer1KOutput
    );
  }

  getDailySpend(userId: string): number {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    return this.records
      .filter((r) => r.userId === userId && r.timestamp >= today)
      .reduce((sum, r) => sum + r.cost, 0);
  }

  checkBudget(userId: string, estimatedCost: number): boolean {
    const budget = this.budgets.get(userId) ?? 10;  // Default $10/day
    const spent = this.getDailySpend(userId);
    return spent + estimatedCost <= budget;
  }

  setBudget(userId: string, dailyBudget: number): void {
    this.budgets.set(userId, dailyBudget);
  }

  getReport(timeframe: "day" | "week" | "month" = "day"): {
    totalCost: number;
    byModel: Record<string, number>;
    byProvider: Record<string, number>;
    byTask: Record<string, number>;
  } {
    const cutoff = new Date();
    if (timeframe === "day") cutoff.setDate(cutoff.getDate() - 1);
    else if (timeframe === "week") cutoff.setDate(cutoff.getDate() - 7);
    else cutoff.setMonth(cutoff.getMonth() - 1);

    const relevant = this.records.filter((r) => r.timestamp >= cutoff);

    const byModel: Record<string, number> = {};
    const byProvider: Record<string, number> = {};
    const byTask: Record<string, number> = {};

    for (const r of relevant) {
      byModel[r.model] = (byModel[r.model] ?? 0) + r.cost;
      byProvider[r.provider] = (byProvider[r.provider] ?? 0) + r.cost;
      if (r.taskType) byTask[r.taskType] = (byTask[r.taskType] ?? 0) + r.cost;
    }

    return {
      totalCost: relevant.reduce((sum, r) => sum + r.cost, 0),
      byModel,
      byProvider,
      byTask,
    };
  }
}
```

## Caching Layer

```typescript
import { Redis } from "ioredis";
import crypto from "crypto";

class LLMCache {
  private redis: Redis;
  private defaultTTL: number;

  constructor(redisUrl: string, ttlSeconds: number = 3600) {
    this.redis = new Redis(redisUrl);
    this.defaultTTL = ttlSeconds;
  }

  private hashKey(model: string, messages: unknown[], options: unknown): string {
    const payload = JSON.stringify({ model, messages, options });
    return `llm:${crypto.createHash("sha256").update(payload).digest("hex")}`;
  }

  async get(model: string, messages: unknown[], options: unknown): Promise<string | null> {
    const key = this.hashKey(model, messages, options);
    return this.redis.get(key);
  }

  async set(
    model: string,
    messages: unknown[],
    options: unknown,
    response: string,
    ttl?: number
  ): Promise<void> {
    const key = this.hashKey(model, messages, options);
    await this.redis.setex(key, ttl ?? this.defaultTTL, response);
  }

  // Don't cache creative/non-deterministic requests
  shouldCache(options: { temperature?: number }): boolean {
    return (options.temperature ?? 0.7) <= 0.1;
  }
}
```

## Observability with Langfuse

```typescript
import Langfuse from "langfuse";

const langfuse = new Langfuse({
  publicKey: process.env.LANGFUSE_PUBLIC_KEY!,
  secretKey: process.env.LANGFUSE_SECRET_KEY!,
});

async function tracedLLMCall(
  model: string,
  messages: any[],
  metadata: { userId?: string; taskType?: string; traceId?: string } = {}
): Promise<string> {
  const trace = langfuse.trace({
    id: metadata.traceId,
    name: "llm-call",
    userId: metadata.userId,
    metadata: { taskType: metadata.taskType },
  });

  const generation = trace.generation({
    name: model,
    model,
    input: messages,
  });

  try {
    const response = await callModel(model, messages);

    generation.end({
      output: response,
      usage: {
        inputTokens: estimateTokens(messages),
        outputTokens: estimateTokens(response),
      },
    });

    return response;
  } catch (error) {
    generation.end({ statusMessage: (error as Error).message, level: "ERROR" });
    throw error;
  } finally {
    await langfuse.flush();
  }
}
```

## Parallel Multi-Model Consensus

```typescript
async function multiModelConsensus(
  prompt: string,
  models: string[] = ["claude-sonnet-4-6", "gpt-4o", "gemini-2.5-pro"],
  judge: string = "claude-opus-4-6"
): Promise<{ answer: string; agreement: number; responses: Record<string, string> }> {
  // Query all models in parallel
  const responses = await Promise.all(
    models.map(async (model) => {
      const response = await callModel(model, [{ role: "user", content: prompt }]);
      return { model, response };
    })
  );

  const responseMap: Record<string, string> = {};
  for (const { model, response } of responses) {
    responseMap[model] = response;
  }

  // Use judge model to synthesize
  const judgePrompt = `You received these responses to the same question from different AI models.
  Synthesize the best answer, noting where models agree and disagree.
  Rate overall agreement from 0-1.

  Question: ${prompt}

  ${responses.map(({ model, response }) => `[${model}]\n${response}`).join("\n\n")}

  Return JSON: { "answer": "...", "agreement": 0.85, "notes": "..." }`;

  const synthesis = await callModel(judge, [{ role: "user", content: judgePrompt }]);
  const parsed = JSON.parse(synthesis);

  return {
    answer: parsed.answer,
    agreement: parsed.agreement,
    responses: responseMap,
  };
}
```

## Environment Variables

```bash
# Providers
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
GEMINI_API_KEY=AI...
REPLICATE_API_TOKEN=r8_...

# Caching
REDIS_URL=redis://localhost:6379

# Observability
LANGFUSE_PUBLIC_KEY=pk-...
LANGFUSE_SECRET_KEY=sk-...

# Budget
DEFAULT_DAILY_BUDGET_USD=10
```

## Anti-Patterns

- **NEVER** hardcode model names in business logic — use the router
- **NEVER** ignore rate limits — implement token bucket per provider
- **NEVER** send sensitive data to multiple providers without user consent
- **NEVER** cache responses with temperature > 0.1 — they should vary
- **NEVER** skip cost tracking — runaway costs are a real production risk
- **ALWAYS** log which model actually served each request (for debugging + billing)
- **ALWAYS** implement circuit breakers — if a provider is down, stop hitting it
- **ALWAYS** version your prompts — prompt changes can break downstream
- **ALWAYS** run evals when swapping models — behavior differs across providers
- **ALWAYS** set timeout limits per provider (Gemini can be slow on long context)
