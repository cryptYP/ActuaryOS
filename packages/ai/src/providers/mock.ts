import type { IAiProvider } from '../interfaces/ai-provider.js';
import type { AiRequest, AiResponse, AiStructuredRequest, AiStructuredResponse } from '../interfaces/types.js';

const MOCK_RESPONSES: Record<string, string> = {
  underwriting: `## Underwriting Analysis

**Recommendation: APPROVE**

### Risk Assessment
- Route delay probability: 22% (moderate risk)
- Concentration risk: Low (5%)
- Reserve impact: Minimal — sufficiency ratio remains above 2.0x

### Premium Adequacy
The computed premium of $152 provides adequate margin over the expected loss of $110, with appropriate risk and expense loading.

### Key Factors
1. Historical delay data shows consistent but manageable risk
2. Pool reserves are well-funded at $45,000 available
3. Coverage amount is well within pool limits

### Conditions
- Standard parametric trigger: 60-minute delay threshold
- Coverage period aligned with flight date`,

  reserve: `## Reserve Analysis Memo

### Current State
- Total deposits: $50,000
- Locked reserves: $5,000
- Available: $45,000
- Sufficiency ratio: 10.0x (Healthy)

### Risk Assessment
The pool maintains strong reserve adequacy. Under normal conditions, the expected claims are well within the available reserve buffer.

### Stress Test Summary
- Normal (1x): Reserve sufficient with $43,500 remaining
- Moderate (2-3x): Reserve adequate with $38,000 remaining
- Severe (5-10x): Reserve holds but approaches warning threshold
- Black Swan (20x+): Reserve breached — recommend monitoring

### Recommendations
1. Current reserve levels are healthy for the active policy count
2. Consider additional deposits if policy count exceeds 20
3. Monitor concentration risk on high-frequency routes`,

  claims: `## Claims Decision Rationale

**Decision: APPROVE**

### Trigger Validation
- Event type: Flight delay
- Delay duration: 90 minutes
- Threshold: 60 minutes
- Result: TRIGGERED (exceeds threshold by 30 minutes)

### Coverage Validation
- Policy status: Active
- Coverage period: Valid
- Coverage amount: $500
- Claim amount: $500 (full coverage, parametric payout)

### Payout Recommendation
Full parametric payout of $500 is recommended. The trigger conditions are clearly met with objective, verifiable delay data.`,

  scenario: `## Stress Scenario Narrative

Under this scenario, we project elevated claim frequency driven by seasonal weather disruptions. The key risk factors include:

1. **Correlated delays**: Major weather systems can affect multiple routes simultaneously
2. **Severity amplification**: Extended delays often cascade, increasing per-claim costs
3. **Capacity strain**: High-frequency events may strain settlement processing

The reserve buffer should absorb this scenario, but monitoring is recommended during peak periods.`,
};

export class MockAiProvider implements IAiProvider {
  name = 'mock';
  private model = 'mock-v1';

  async generateText(request: AiRequest): Promise<AiResponse> {
    const start = Date.now();
    await new Promise((r) => setTimeout(r, 50)); // Simulate latency

    const prompt = request.prompt.toLowerCase();
    let content = MOCK_RESPONSES.underwriting;

    if (prompt.includes('reserve') || prompt.includes('solvency')) {
      content = MOCK_RESPONSES.reserve;
    } else if (prompt.includes('claim') || prompt.includes('rationale')) {
      content = MOCK_RESPONSES.claims;
    } else if (prompt.includes('scenario') || prompt.includes('stress')) {
      content = MOCK_RESPONSES.scenario;
    }

    return {
      content,
      inputTokens: 500,
      outputTokens: 300,
      model: this.model,
      provider: this.name,
      durationMs: Date.now() - start,
    };
  }

  async generateStructured<T>(request: AiStructuredRequest<T>): Promise<AiStructuredResponse<T>> {
    const start = Date.now();
    await new Promise((r) => setTimeout(r, 50));

    // For extraction, return mock flight features
    const mockData = {
      airline: 'AA',
      flightNumber: 'AA100',
      origin: 'JFK',
      destination: 'LAX',
      departureDate: '2026-04-15',
      season: 'spring',
      route: 'JFK-LAX',
    };

    const data = request.schema.parse(mockData);

    return {
      content: JSON.stringify(data),
      data,
      inputTokens: 200,
      outputTokens: 100,
      model: this.model,
      provider: this.name,
      durationMs: Date.now() - start,
    };
  }
}
