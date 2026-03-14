// ---------------------------------------------------------------------------
// ActuaryOS — End-to-End Smoke Test
// Runs against a live API server at http://localhost:3000
// Usage: pnpm smoke (or: npx tsx scripts/smoke-test.ts)
// ---------------------------------------------------------------------------

const BASE_URL = process.env.NEXT_PUBLIC_APP_URL || "http://localhost:3000";

interface StepResult {
  step: string;
  status: "pass" | "fail";
  id?: string;
  details?: string;
  durationMs: number;
}

const results: StepResult[] = [];

async function api<T = unknown>(
  method: string,
  path: string,
  body?: unknown
): Promise<T> {
  const url = `${BASE_URL}${path}`;
  const opts: RequestInit = {
    method,
    headers: { "Content-Type": "application/json" },
  };
  if (body) {
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(url, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${method} ${path} -> ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

async function runStep<T>(
  name: string,
  fn: () => Promise<T>
): Promise<T | null> {
  const start = Date.now();
  try {
    const result = await fn();
    const durationMs = Date.now() - start;
    const id =
      result && typeof result === "object" && "id" in result
        ? String((result as Record<string, unknown>).id)
        : undefined;
    results.push({ step: name, status: "pass", id, durationMs });
    console.log(`  [PASS] ${name} (${durationMs}ms)${id ? ` -> ${id}` : ""}`);
    return result;
  } catch (e) {
    const durationMs = Date.now() - start;
    const msg = e instanceof Error ? e.message : String(e);
    results.push({ step: name, status: "fail", details: msg, durationMs });
    console.error(`  [FAIL] ${name} (${durationMs}ms): ${msg}`);
    return null;
  }
}

async function main() {
  console.log("\n========================================");
  console.log("  ActuaryOS Smoke Test");
  console.log(`  Target: ${BASE_URL}`);
  console.log("========================================\n");

  // ── 0. Health Check ─────────────────────────────────────────────────
  const health = await runStep("Health check", () =>
    api("GET", "/api/health")
  );
  if (!health) {
    console.error("\nAPI server is not reachable. Aborting.");
    process.exit(1);
  }

  // ── 1. Create Pool ──────────────────────────────────────────────────
  const pool = await runStep("Create pool", () =>
    api<{ id: string; status: string }>("POST", "/api/pools", {
      name: `Smoke Test Pool ${Date.now()}`,
      slug: `smoke-test-${Date.now()}`,
      coverageType: "flight_delay",
      currency: "RLUSD",
      reserveTargetRatio: 1.5,
      reserveMinimum: 10000,
      maxExposure: 100000,
      payoutRulesJson: { minDelayMinutes: 30 },
      underwritingConfigJson: { maxProbabilityThreshold: 0.4 },
    })
  );
  if (!pool) {
    console.error("\nPool creation failed. Aborting.");
    process.exit(1);
  }

  // ── 2. Activate Pool ───────────────────────────────────────────────
  const activatedPool = await runStep("Activate pool", () =>
    api<{ id: string; status: string }>("PATCH", `/api/pools/${pool.id}`, {
      status: "active",
    })
  );
  if (!activatedPool) {
    console.error("\nPool activation failed. Aborting.");
    process.exit(1);
  }

  // ── 3. Deposit Capital ─────────────────────────────────────────────
  const deposit = await runStep("Deposit capital ($50,000)", () =>
    api<{ id: string }>("POST", `/api/pools/${pool.id}/deposits`, {
      amount: 50000,
      currency: "RLUSD",
    })
  );
  if (!deposit) {
    console.error("\nDeposit failed. Aborting.");
    process.exit(1);
  }

  // ── 4. Check Reserve Balance ────────────────────────────────────────
  const reserveBefore = await runStep("Check reserve balance", () =>
    api<{ availableBalance: number; lockedBalance: number }>(
      "GET",
      `/api/pools/${pool.id}/reserves`
    )
  );

  // ── 5. Generate Quote ──────────────────────────────────────────────
  const quote = await runStep("Generate underwriting quote", () =>
    api<{
      id: string;
      premium: number;
      recommendation: string;
      probabilityOfTrigger: number;
      memoMarkdown: string;
    }>("POST", "/api/quotes", {
      poolId: pool.id,
      coverageType: "flight_delay",
      flightNumber: "UA100",
      airline: "United Airlines",
      origin: "JFK",
      destination: "LAX",
      departureDate: "2026-04-15",
      triggerThresholdMinutes: 30,
      requestedPayout: 500,
    })
  );
  if (!quote) {
    console.error("\nQuote generation failed. Aborting.");
    process.exit(1);
  }

  console.log(
    `         Premium: $${quote.premium}, Recommendation: ${quote.recommendation}, P(trigger): ${quote.probabilityOfTrigger}`
  );
  console.log(
    `         Memo length: ${quote.memoMarkdown?.length ?? 0} chars`
  );

  // ── 6. Accept Quote ────────────────────────────────────────────────
  const accepted = await runStep("Accept quote", () =>
    api<{ id: string; status: string }>(
      "POST",
      `/api/quotes/${quote.id}/accept`,
      {}
    )
  );
  if (!accepted) {
    console.error("\nQuote acceptance failed. Aborting.");
    process.exit(1);
  }

  // ── 7. Issue Policy ────────────────────────────────────────────────
  // We need a policyholder. Use the seeded one or create inline.
  // For the smoke test, we'll list existing policies to find a policyholder ID,
  // or use a known seeded ID. If no seeded data, this step documents the gap.
  const policyResult = await runStep("Issue policy", async () => {
    // Try to list existing policies to find a policyholder
    const existing = await api<{ policies: Array<{ policyholderId: string }> }>(
      "GET",
      "/api/policies"
    );
    const policyholderId =
      existing.policies.length > 0
        ? existing.policies[0]!.policyholderId
        : "00000000-0000-0000-0000-000000000000";

    return api<{ id: string; status: string; premiumTxHash: string | null }>(
      "POST",
      "/api/policies",
      {
        quoteId: quote.id,
        policyholderId,
      }
    );
  });

  if (!policyResult) {
    console.log("         (Policy issuance requires a seeded policyholder)");
  }

  // ── 8. Simulate Trigger ────────────────────────────────────────────
  const trigger = await runStep("Simulate flight delay (47 min)", () =>
    api<{
      triggerEventId: string;
      outcome: string;
      affectedPolicies: number;
      claimsCreated: number;
    }>("POST", "/api/triggers/simulate", {
      flightNumber: "UA100",
      departureDate: "2026-04-15",
      delayMinutes: 47,
    })
  );

  if (trigger) {
    console.log(
      `         Outcome: ${trigger.outcome}, Affected: ${trigger.affectedPolicies}, Claims: ${trigger.claimsCreated}`
    );
  }

  // ── 9. Evaluate Claim (if policy was issued) ───────────────────────
  if (policyResult && trigger) {
    const claim = await runStep("Evaluate claim", () =>
      api<{
        claimId: string;
        triggerMet: boolean;
        triggerReason: string;
        payoutAmount: number;
        claimStatus: string;
      }>("POST", "/api/claims/evaluate", {
        policyId: policyResult.id,
        triggerEventId: trigger.triggerEventId,
      })
    );

    if (claim) {
      console.log(
        `         Trigger met: ${claim.triggerMet}, Status: ${claim.claimStatus}, Payout: $${claim.payoutAmount}`
      );
      console.log(`         Reason: ${claim.triggerReason}`);
    }
  }

  // ── 10. Check Reserve Balance After ────────────────────────────────
  const reserveAfter = await runStep("Check reserve balance (after)", () =>
    api<{ availableBalance: number; lockedBalance: number }>(
      "GET",
      `/api/pools/${pool.id}/reserves`
    )
  );

  if (reserveBefore && reserveAfter) {
    console.log(
      `         Available: $${reserveBefore.availableBalance} -> $${reserveAfter.availableBalance}`
    );
    console.log(
      `         Locked: $${reserveBefore.lockedBalance} -> $${reserveAfter.lockedBalance}`
    );
  }

  // ── 11. List Claims ────────────────────────────────────────────────
  await runStep("List claims", () =>
    api<{ claims: unknown[]; total: number }>("GET", "/api/claims")
  );

  // ── 12. Get Pool Details ───────────────────────────────────────────
  await runStep("Get pool details", () =>
    api<{ id: string; status: string }>("GET", `/api/pools/${pool.id}`)
  );

  // ── Summary ────────────────────────────────────────────────────────
  console.log("\n========================================");
  console.log("  Smoke Test Summary");
  console.log("========================================");

  const passed = results.filter((r) => r.status === "pass").length;
  const failed = results.filter((r) => r.status === "fail").length;
  const totalMs = results.reduce((s, r) => s + r.durationMs, 0);

  for (const r of results) {
    const icon = r.status === "pass" ? "OK" : "FAIL";
    const idStr = r.id ? ` [${r.id.slice(0, 8)}...]` : "";
    const detailStr = r.details ? ` -- ${r.details.slice(0, 80)}` : "";
    console.log(
      `  [${icon}] ${r.step} (${r.durationMs}ms)${idStr}${detailStr}`
    );
  }

  console.log(`\n  Passed: ${passed}/${passed + failed}`);
  console.log(`  Failed: ${failed}/${passed + failed}`);
  console.log(`  Total time: ${totalMs}ms`);
  console.log("========================================\n");

  // ── Entity IDs ─────────────────────────────────────────────────────
  console.log("  Created entities:");
  console.log(`    Pool:    ${pool?.id ?? "N/A"}`);
  console.log(`    Deposit: ${deposit?.id ?? "N/A"}`);
  console.log(`    Quote:   ${quote?.id ?? "N/A"}`);
  console.log(`    Policy:  ${policyResult?.id ?? "N/A"}`);
  console.log(`    Trigger: ${trigger?.triggerEventId ?? "N/A"}`);
  console.log("");

  if (failed > 0) {
    process.exit(1);
  }
}

main().catch((e) => {
  console.error("Smoke test crashed:", e);
  process.exit(1);
});
