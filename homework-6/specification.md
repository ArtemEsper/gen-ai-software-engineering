# Technical Specification — AI-Powered Multi-Agent Banking Pipeline

**Project**: Homework 6 Capstone  
**Author**: Artem Chumachenko  
**Date**: 2026-06-22  
**Version**: 1.0

---

## 1. High-Level Objective

Build a file-based, multi-agent transaction processing pipeline that validates, scores for fraud, and performs compliance checks on banking transactions, writing structured JSON results to a shared directory for each transaction processed.

---

## 2. Mid-Level Objectives

1. **Validation gate**: Every transaction in `sample-transactions.json` is checked for required fields, a positive `decimal.Decimal` amount, and a valid ISO 4217 currency code; invalid transactions are written to `shared/results/` with a `status=rejected` field and a `reason` string before any downstream agent sees them.

2. **Fraud scoring**: Every validated transaction receives a numeric risk score (0–100) computed from four signals — high value (>$10,000), structuring (amount $9,000–$10,000), off-hours timestamp (00:00–06:00 UTC), and cross-border origin (country ≠ "US") — and a `risk_level` label of `low`, `medium`, or `high`.

3. **Compliance check and AML flagging**: Wire transfers above $10,000 are automatically flagged for AML reporting; all cross-border transactions receive a compliance note; every transaction exits with a `final_status` of `approved`, `flagged`, or `rejected` and is written to `shared/results/`.

4. **Audit trail**: Every agent logs each operation with an ISO 8601 timestamp, the agent name, the transaction ID, and the outcome to stdout; PII fields (`source_account`, `destination_account`) are masked in logs (first 4 chars + `****`).

5. **Pipeline summary**: After all transactions are processed, the integrator writes a `pipeline_summary.json` to `shared/results/` reporting total count, approved count, flagged count, and rejected count, plus a list of rejection reasons.

---

## 3. Implementation Notes

- **Monetary values**: All amounts are parsed and stored as `decimal.Decimal` (never `float`). Rounding uses `ROUND_HALF_UP` to 2 decimal places for any arithmetic (e.g., risk threshold comparisons).
- **Currency codes**: Validated against a whitelist of ISO 4217 codes (USD, EUR, GBP, JPY, CAD, AUD, CHF, CNY, SEK, NOK, DKK, NZD, MXN, SGD, HKD, INR, BRL, ZAR, KRW, TRY, RUB, PLN, CZK, HUF, THB, PHP, IDR, MYR, AED, SAR). Any code not in this list is rejected.
- **Logging / audit trail**: Each log line is structured as: `[ISO8601] [AGENT_NAME] TXN_ID outcome`. Account numbers are masked: `ACC-1001` → `ACC-****`.
- **PII**: Source and destination account numbers are never written in plaintext to log output. They appear unmasked only in the JSON result files (which are protected filesystem artifacts, not logs).
- **File-based protocol**: Agents communicate exclusively through JSON files in the `shared/` directory tree. No in-process function calls cross agent boundaries during pipeline execution.
- **Message envelope**: Every file written between agents follows this standard envelope:

```json
{
  "message_id": "<uuid4>",
  "timestamp": "<ISO8601>",
  "source_agent": "<agent_name>",
  "target_agent": "<next_agent_name>",
  "message_type": "transaction",
  "data": { "<transaction fields + agent-added fields>" }
}
```

- **Negative amounts**: Negative amounts are invalid regardless of transaction type (including refunds in this pipeline design). The validator rejects them with reason `"amount must be positive"`.
- **Dependencies**: `fastmcp` for the MCP server; standard library only for agents (`decimal`, `json`, `uuid`, `datetime`, `pathlib`, `logging`, `argparse`).

---

## 4. Context

**Beginning state**:  
A single file `sample-transactions.json` containing 8 raw transaction records. The `shared/` directory tree may or may not exist. No prior pipeline run is assumed.

**Ending state**:  
- `shared/results/` contains one JSON result file per transaction (8 files) plus `pipeline_summary.json`.
- TXN006 (invalid currency `XYZ`) and TXN007 (negative amount) have `status=rejected`.
- TXN002 ($25,000), TXN003 ($9,999.99 structuring), TXN004 (off-hours + cross-border), TXN005 ($75,000) have `status=flagged` with a `risk_level` and `risk_score`.
- TXN001 and TXN008 have `status=approved`.
- Test suite in `tests/` achieves ≥ 90% line coverage across all agent modules.
- `shared/results/pipeline_summary.json` exists with correct counts.

**Technology stack**:

| Component | Choice | Rationale |
|---|---|---|
| Language | Python 3.11+ | Standard library covers all needs; `decimal` built-in |
| Test runner | pytest + pytest-cov | Coverage reporting + `tmp_path` isolation |
| MCP server | fastmcp | Minimal boilerplate for tool/resource definitions |
| MCP client | context7 (npx) | Framework documentation lookup during development |
| Orchestration | Single-process sequential | Sufficient for 8 transactions; no concurrency needed |

---

## 5. Low-Level Tasks

---

### Task: Agent 1 — Specification

```
Task: Agent 1 — Specification
Prompt: "You are a technical specification writer for a banking software project. Read
  sample-transactions.json and the specification-TEMPLATE-hint.md in this directory.
  Write a complete technical specification for an AI-powered multi-agent transaction
  processing pipeline to specification.md. The spec must contain exactly five sections:
  (1) High-Level Objective — one sentence; (2) Mid-Level Objectives — 4-5 concrete
  testable requirements; (3) Implementation Notes — covering decimal types, ISO 4217
  currency codes, logging format, and PII handling; (4) Context — beginning state and
  ending state; (5) Low-Level Tasks — one entry per agent using the exact format:
  Task / Prompt / File to CREATE / Function to CREATE / Details. The pipeline must
  include at minimum a Transaction Validator, a Fraud Detector, and a Compliance
  Checker. Write the file and confirm when done."
File to CREATE: specification.md
Function to CREATE: N/A (document, not code)
Details: Must follow the 5-section template exactly. Low-Level Tasks section must
  contain one entry per pipeline agent. Implementation Notes must specify decimal.Decimal
  for monetary values and ISO 4217 currency validation.
```

---

### Task: Agent 2 — Code Generation

```
Task: Agent 2 — Code Generation
Prompt: "You are a Python software engineer. Read specification.md completely before
  writing any code. Build the multi-agent banking pipeline described there. Create the
  following files:
  - integrator.py: orchestrator that (a) creates shared/{input,processing,output,results}/
    directories, (b) loads sample-transactions.json, (c) writes each transaction as a
    JSON message envelope to shared/input/, (d) runs transaction_validator, then
    fraud_detector, then compliance_checker in sequence, (e) prints a summary.
  - agents/__init__.py: empty
  - agents/transaction_validator.py: reads from shared/input/, validates required fields
    (transaction_id, timestamp, source_account, destination_account, amount, currency,
    transaction_type), validates amount > 0 using decimal.Decimal (never float), validates
    currency against the ISO 4217 whitelist in the spec, writes to shared/output/ if valid
    or shared/results/ if rejected. Supports --dry-run flag (validates without writing
    files). Masks account numbers in log output.
  - agents/fraud_detector.py: reads from shared/output/, computes risk_score (0-100) from:
    high-value >$10000 (+40pts), structuring $9000-$10000 (+30pts), off-hours 00:00-06:00
    UTC (+20pts), cross-border country != US (+10pts). Sets risk_level: high>=50,
    medium>=20, low<20. Writes envelope to shared/processing/.
  - agents/compliance_checker.py: reads from shared/processing/, flags wire_transfers
    >$10000 for AML reporting, adds compliance_note for cross-border transactions, sets
    final_status (approved/flagged/rejected), writes final result to shared/results/.
    After all transactions, writes pipeline_summary.json to shared/results/.
  Use only Python standard library (decimal, json, uuid, datetime, pathlib, logging,
  argparse). All message files use the envelope format from specification.md."
File to CREATE: integrator.py, agents/__init__.py, agents/transaction_validator.py,
  agents/fraud_detector.py, agents/compliance_checker.py
Function to CREATE:
  - integrator.py: main() -> None
  - transaction_validator.py: validate_transaction(data: dict) -> dict,
    process_all(shared_dir: Path, dry_run: bool) -> list[dict]
  - fraud_detector.py: score_transaction(data: dict) -> dict,
    process_all(shared_dir: Path) -> list[dict]
  - compliance_checker.py: check_compliance(data: dict) -> dict,
    process_all(shared_dir: Path) -> list[dict]
Details: All agents read from their designated shared/ subdirectory, process each JSON
  file found, write output to the next stage directory, and log each operation with ISO
  8601 timestamp, agent name, transaction ID, and outcome. Negative amounts are always
  rejected. The XYZ currency code must cause rejection. The $9,999.99 structuring amount
  must trigger the +30pt structuring signal.
```

---

### Task: Agent 3 — Unit Tests

```
Task: Agent 3 — Unit Tests
Prompt: "You are a QA engineer. Read agents/transaction_validator.py,
  agents/fraud_detector.py, agents/compliance_checker.py, and integrator.py
  completely. Write a comprehensive pytest test suite in tests/ that achieves
  at least 90% line coverage across all agent modules. Requirements:
  - tests/test_transaction_validator.py: test valid transaction passes; test each
    required field missing causes rejection; test invalid currency XYZ is rejected;
    test negative amount -100.00 is rejected; test zero amount is rejected; test
    --dry-run mode validates without writing files; test ISO 4217 valid currencies
    (USD, EUR, GBP) are accepted.
  - tests/test_fraud_detector.py: test high-value $25000 gets risk_level=high; test
    $9999.99 triggers structuring signal; test 02:47 UTC triggers off-hours signal;
    test country=DE triggers cross-border signal; test normal $1500 USD US gets
    risk_level=low; test combined signals accumulate correctly.
  - tests/test_compliance_checker.py: test wire_transfer >$10000 gets AML flag; test
    cross-border transaction gets compliance_note; test approved transaction passes
    through; test pipeline_summary.json is written with correct counts.
  - tests/test_integration.py: load sample-transactions.json, run full pipeline using
    tmp_path for shared/ directories, verify all 8 transactions appear in results/,
    verify TXN006 and TXN007 have final_status=rejected, verify TXN002 and TXN005
    have risk_level=high, verify pipeline_summary.json exists.
  All tests must use pytest tmp_path or tmp_path_factory to isolate shared/ directories.
  Never read from or write to the real shared/ directory in tests."
File to CREATE: tests/__init__.py, tests/test_transaction_validator.py,
  tests/test_fraud_detector.py, tests/test_compliance_checker.py,
  tests/test_integration.py
Function to CREATE: individual test functions (test_* pattern)
Details: Use pytest fixtures for repeated setup. Aim for >90% coverage. Tests must
  be deterministic and run with `pytest tests/ --cov=agents --cov-report=term-missing`.
  No external dependencies beyond pytest and pytest-cov.
```

---

### Task: Agent 4 — Documentation

```
Task: Agent 4 — Documentation
Prompt: "You are a technical writer. Read specification.md, integrator.py,
  agents/transaction_validator.py, agents/fraud_detector.py,
  agents/compliance_checker.py, and mcp/server.py. Write two documentation files:

  README.md must include:
  - Title: AI-Powered Multi-Agent Banking Pipeline
  - Author line: 'Created by Artem Chumachenko'
  - 1-2 paragraph description of what the system does
  - Agent responsibilities section with one bullet per agent
  - ASCII architecture diagram showing: sample-transactions.json -> Integrator ->
    Validator -> Fraud Detector -> Compliance Checker -> shared/results/
  - Tech stack table (Python, pytest, fastmcp, context7)
  - Quick start section pointing to HOWTORUN.md

  HOWTORUN.md must include:
  - Numbered prerequisite steps (Python 3.11+, pip install)
  - Step to run the pipeline: python integrator.py
  - Step to run tests with coverage: pytest tests/ --cov=agents --cov-report=term-missing
  - Step to run validator dry-run: python agents/transaction_validator.py --dry-run
  - Step to start MCP server: python mcp/server.py
  - Expected output description for each step"
File to CREATE: README.md, HOWTORUN.md
Function to CREATE: N/A (documents, not code)
Details: README.md MUST contain the string 'Created by Artem Chumachenko' (grading
  requirement). ASCII diagram must use box-drawing characters or dashes/pipes. Both
  files must be self-contained — a reader with no prior context should be able to
  follow them.
```
