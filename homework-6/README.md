# AI-Powered Multi-Agent Banking Pipeline

**Created by Artem Chumachenko**

---

## Overview

This project is the Homework 6 capstone for the Generative AI Software Engineering course. It implements a file-based, multi-agent transaction processing pipeline that validates, scores for fraud, and applies compliance checks to banking transactions — producing structured JSON results and a pipeline summary report.

Four meta-agents (Claude Code AI workflows) were used to build the system: one produced the specification, one generated the pipeline code, one wrote the test suite, and one produced this documentation. The output of those agents is the working pipeline described below.

The pipeline processes 8 transactions from `sample-transactions.json`, routing each through three cooperating Python agents via a shared filesystem protocol. Results land in `shared/results/` with a `final_status` of `settled`, `manual_review`, or `rejected`.

---

## Agent Responsibilities

| Agent | File | Role |
|---|---|---|
| **Transaction Validator** | `agents/transaction_validator.py` | Validates required fields, parses amount as `decimal.Decimal`, checks ISO 4217 currency whitelist. Rejects invalid transactions immediately. Supports `--dry-run`. |
| **Fraud Detector** | `agents/fraud_detector.py` | Scores each validated transaction 0–100 using four additive signals (high-value, structuring, off-hours, cross-border). Sets `risk_level`: `low`, `medium`, or `high`. |
| **Compliance Checker** | `agents/compliance_checker.py` | Applies AML rules (wire transfers > $10,000), adds cross-border compliance notes, sets `final_status`, and writes `pipeline_summary.json`. |
| **Integrator** | `integrator.py` | Orchestrates the full pipeline: creates directories, loads transactions, runs agents in sequence, and prints a formatted terminal summary. |

---

## Architecture

```
sample-transactions.json
         |
         v
  ┌─────────────┐
  │  Integrator │  (integrator.py)
  │             │  creates shared/ dirs, writes envelopes
  └──────┬──────┘
         |  shared/input/TXNxxx.json
         v
  ┌──────────────────────┐
  │ Transaction Validator│  (agents/transaction_validator.py)
  │                      │  field check · decimal amount · ISO 4217
  └──────┬───────────────┘
         |  valid → shared/output/
         |  invalid → shared/results/ (rejected)
         v
  ┌──────────────────────┐
  │    Fraud Detector    │  (agents/fraud_detector.py)
  │                      │  risk_score 0-100 · risk_level low/medium/high
  └──────┬───────────────┘
         |  shared/processing/
         v
  ┌──────────────────────┐
  │  Compliance Checker  │  (agents/compliance_checker.py)
  │                      │  AML flagging · cross-border notes · final_status
  └──────┬───────────────┘
         |
         v
  shared/results/
  ├── TXN001.json  (settled)
  ├── TXN002.json  (manual_review · AML)
  ├── TXN003.json  (manual_review · structuring)
  ├── TXN004.json  (manual_review · cross-border)
  ├── TXN005.json  (manual_review · AML)
  ├── TXN006.json  (rejected · invalid currency XYZ)
  ├── TXN007.json  (rejected · negative amount)
  ├── TXN008.json  (settled)
  └── pipeline_summary.json
```

---

## Tech Stack

| Component | Choice | Notes |
|---|---|---|
| Language | Python 3.11+ | Standard library only for agent modules |
| Monetary arithmetic | `decimal.Decimal` | Never `float`; `ROUND_HALF_UP` for consistency |
| Currency validation | ISO 4217 whitelist (30 codes) | Hardcoded in validator |
| Test runner | pytest 7+ | `tmp_path` isolation; no real `shared/` touched |
| Coverage | pytest-cov | Gate threshold: 80%; achieved: 89% |
| MCP server | fastmcp 2.0+ | `get_transaction_status`, `list_pipeline_results`, `pipeline://summary` |
| MCP client | context7 (npx) | Used during development for library documentation lookups |
| Orchestration | Single-process sequential | Sufficient for 8-transaction demo dataset |

---

## MCP Integration

Two MCP servers are configured in `mcp.json`:

### 1. context7 — Framework Documentation Lookup

Used during Agent 2 (code generation) to look up library documentation in real time:

```json
"context7": {
  "command": "npx",
  "args": ["-y", "@upstash/context7-mcp@latest"]
}
```

### 2. pipeline-status — Custom FastMCP Server (`mcp/server.py`)

Exposes the pipeline's `shared/results/` directory as queryable MCP tools and a resource:

| Exposed item | Type | Description |
|---|---|---|
| `get_transaction_status` | Tool | Accepts `transaction_id: str`; returns status, risk fields, AML flags, and rejection reason |
| `list_pipeline_results` | Tool | Returns aggregate counts and a per-transaction summary |
| `pipeline://summary` | Resource | Human-readable text summary of the latest pipeline run |

Start the server with:
```bash
python mcp/server.py
```

---

## Context7 Usage

Two context7 queries were made during development and documented in `research-notes.md`:

| Query | context7 Library ID | Applied |
|---|---|---|
| Python `decimal` module — monetary arithmetic | `/python/cpython` | All agents use `Decimal(str(amount))` instead of `float`. `ROUND_HALF_UP` applied. `InvalidOperation` caught for `NaN`/unparseable amounts. |
| FastMCP tools and resources | `/prefecthq/fastmcp` | `mcp/server.py` uses `@mcp.tool()` for two tools and `@mcp.resource("pipeline://summary")` for the text resource. |

---

## Testing & Coverage

```
Name                              Stmts   Miss  Cover
-----------------------------------------------------
agents/compliance_checker.py         53      3    94%
agents/fraud_detector.py             56      3    95%
agents/transaction_validator.py      92      7    92%
integrator.py                       112     21    81%
-----------------------------------------------------
TOTAL                               313     34    89%
```

- **154 tests**, all passing
- Coverage gate: `scripts/coverage_gate.py` intercepts `git push` via a `PreToolUse` hook and blocks if coverage falls below **80%**
- Tests are fully isolated using `pytest`'s `tmp_path` — no test reads from or writes to the real `shared/` directory

Run the test suite:
```bash
pytest tests/ --cov=agents --cov=integrator --cov-report=term-missing
```

---

## Claude Code Skills

Three slash commands are defined in `.claude/commands/`:

| Skill | File | What it does |
|---|---|---|
| `/write-spec` | `.claude/commands/write-spec.md` | Generates `specification.md` from the 5-section template |
| `/run-pipeline` | `.claude/commands/run-pipeline.md` | Runs the full pipeline end-to-end and shows a results table |
| `/validate-transactions` | `.claude/commands/validate-transactions.md` | Validates all transactions in dry-run mode without writing files |

---

## Screenshot Inventory

Screenshots are saved in `docs/screenshots/`:

| File                                | Contents |
|-------------------------------------|---|
| `context7-python-decimal-query.png` | context7 response for the Python `decimal` module lookup |
| `context7-fastmcp-query.png`        | context7 response for the FastMCP tools/resources lookup |
| `hook-trigger.png`                  | Coverage gate hook firing before a `git push` |

Remaining screenshots to capture before final submission:

| File | What to capture |
|---|---|
| `pipeline-run.png` | Full terminal output of `python integrator.py` |
| `test-coverage.png` | Coverage report showing 89% |
| `skill-run-pipeline.png` | `/run-pipeline` skill executing in Claude Code |
| `mcp-interaction.png` | `get_transaction_status` or `list_pipeline_results` tool call |

---

## Quick Start

See [HOWTORUN.md](HOWTORUN.md) for full step-by-step instructions.

```bash
# Install dependencies
pip install -r requirements.txt

# Run the pipeline
python integrator.py

# Run tests
pytest tests/ --cov=agents --cov=integrator --cov-report=term-missing
```

---

## Project Structure

```
homework-6/
├── agents/
│   ├── __init__.py
│   ├── transaction_validator.py
│   ├── fraud_detector.py
│   └── compliance_checker.py
├── .claude/
│   ├── commands/
│   │   ├── write-spec.md
│   │   ├── run-pipeline.md
│   │   └── validate-transactions.md
│   └── settings.json          ← coverage gate hook
├── docs/
│   └── screenshots/
├── mcp/
│   └── server.py              ← FastMCP pipeline-status server
├── scripts/
│   └── coverage_gate.py       ← blocks git push if coverage < 80%
├── tests/
│   ├── test_transaction_validator.py
│   ├── test_fraud_detector.py
│   ├── test_compliance_checker.py
│   └── test_integration.py
├── agents.md                  ← agent responsibilities reference
├── integrator.py              ← pipeline orchestrator
├── mcp.json                   ← context7 + pipeline-status servers
├── pytest.ini
├── requirements.txt
├── research-notes.md          ← context7 query log
├── sample-transactions.json   ← 8 input transactions
└── specification.md           ← full technical specification
```
