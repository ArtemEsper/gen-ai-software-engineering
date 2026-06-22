Generate a complete technical specification for the AI-powered multi-agent banking pipeline.

Follow this exact 5-section template and write the result to `specification.md` in the current project directory.

## Steps

1. Read `sample-transactions.json` to understand the input data structure and edge cases (invalid currencies, negative amounts, high-value transactions, cross-border transactions).

2. Write `specification.md` with exactly these five sections:

### Section 1 — High-Level Objective
One sentence describing what the pipeline does end-to-end.

### Section 2 — Mid-Level Objectives (4–5 items)
Concrete, testable requirements. Each must be verifiable by a unit test or integration test. Examples of good objectives:
- "Transactions with an invalid ISO 4217 currency code are rejected at the validation stage with a `reason` field."
- "Wire transfers above $10,000 are flagged for AML reporting with an `aml_flag: true` field."
- "All agent log lines include an ISO 8601 timestamp, agent name, transaction ID, and outcome."

### Section 3 — Implementation Notes
Must cover:
- Monetary values: use `decimal.Decimal` (never `float`) with `ROUND_HALF_UP`
- Currency codes: validate against ISO 4217 whitelist (USD, EUR, GBP, JPY, CAD, AUD, CHF, CNY, SEK, NOK, DKK, NZD, MXN, SGD, HKD, INR, BRL, ZAR, KRW, TRY, RUB, PLN, CZK, HUF, THB, PHP, IDR, MYR, AED, SAR)
- Logging format: `[ISO8601] [agent_name] TXN_ID outcome`
- PII: account numbers masked in logs as `ACC-****`
- File-based communication: agents share only JSON files through `shared/` directories, not in-process calls
- Standard message envelope format with `message_id`, `timestamp`, `source_agent`, `target_agent`, `message_type`, `data`

### Section 4 — Context
- **Beginning state**: describe `sample-transactions.json` and its 8 transactions including the edge cases present
- **Ending state**: describe `shared/results/` contents, which transactions should be rejected, which flagged, which approved, and the `pipeline_summary.json` that gets written

### Section 5 — Low-Level Tasks
One entry per agent using this exact format for each:

```
Task: [Agent Name]
Prompt: "[Exact prompt you will give Claude Code to implement this agent]"
File to CREATE: agents/[agent_name].py
Function to CREATE: [function_name](args) -> return_type
Details: [What the agent checks, transforms, or decides. Include specific thresholds, field names, and output fields.]
```

Include entries for:
- Transaction Validator — field validation, ISO 4217 check, decimal amount > 0, `--dry-run` flag
- Fraud Detector — risk scoring (high-value +40, structuring +30, off-hours +20, cross-border +10), risk_level labels
- Compliance Checker — AML flagging, compliance notes, final_status assignment, pipeline_summary.json

3. Confirm the file was written by listing its sections.

## Quality check before finishing
- [ ] All 5 sections present and non-empty
- [ ] Mid-Level Objectives are testable (not vague)
- [ ] Implementation Notes mention `decimal.Decimal` and ISO 4217
- [ ] Context describes both beginning and ending states
- [ ] Low-Level Tasks has exactly 3 agent entries in the required format
- [ ] Each Low-Level Task has a `Prompt:` field with a full, actionable prompt string
