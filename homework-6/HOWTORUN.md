# How to Run — AI-Powered Multi-Agent Banking Pipeline

**Author**: Artem Chumachenko

---

## Prerequisites

- Python 3.11 or higher
- Node.js 18+ and `npx` (for the context7 MCP server)
- Claude Code CLI (for skills and MCP integration)
- Git

Verify your Python version:
```bash
python --version    # must be 3.11+
python3 --version   # use python3 if python points to 2.x
```

---

## 1. Clone and Enter the Directory

```bash
git clone <repo-url>
cd gen-ai-software-engineering/homework-6
```

---

## 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Windows (cmd.exe)
.venv\Scripts\activate.bat
```

You should see `(.venv)` in your prompt.

---

## 3. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `fastmcp>=2.0` — MCP server framework
- `mcp>=1.0` — MCP protocol library
- `pytest>=7.0` — test runner
- `pytest-cov>=4.0` — coverage plugin

Verify:
```bash
pip list | grep -E "fastmcp|pytest"
```

---

## 4. Run the Pipeline

```bash
python integrator.py
```

**What happens:**
1. `shared/` subdirectories are cleared and recreated (`input/`, `processing/`, `output/`, `results/`)
2. All 8 transactions from `sample-transactions.json` are loaded and written as JSON message envelopes to `shared/input/`
3. `transaction_validator` runs — rejects TXN006 (invalid currency XYZ) and TXN007 (negative amount)
4. `fraud_detector` runs — scores the 6 validated transactions
5. `compliance_checker` runs — applies AML rules, sets `final_status`, writes all results to `shared/results/`
6. `pipeline_summary.json` is written and a formatted summary is printed to the terminal

**Expected output (abridged):**
```
[...] [integrator] Pipeline starting
[...] [transaction_validator] TXN001 validated (USD 1500.00)
[...] [transaction_validator] TXN006 rejected: invalid ISO 4217 currency: XYZ
[...] [transaction_validator] TXN007 rejected: amount must be positive
[...] [fraud_detector] TXN002 scored: risk_score=40 risk_level=medium
[...] [compliance_checker] TXN002 → manual_review | AML wire_transfer >10000
...
  PIPELINE SUMMARY
  Total processed : 8
  Settled         : 2
  Manual review   : 4
  Rejected        : 2
```

**Results are written to `shared/results/`:**
```
shared/results/
├── TXN001.json  → settled
├── TXN002.json  → manual_review (AML)
├── TXN003.json  → manual_review (structuring)
├── TXN004.json  → manual_review (off-hours + cross-border)
├── TXN005.json  → manual_review (AML)
├── TXN006.json  → rejected (invalid currency XYZ)
├── TXN007.json  → rejected (negative amount)
├── TXN008.json  → settled
└── pipeline_summary.json
```

---

## 5. Run the Validator in Dry-Run Mode

Validate all transactions without writing any files:

```bash
python agents/transaction_validator.py --dry-run
```

**What happens:** Reads from `shared/input/` (run `python integrator.py` first to populate it, or the `/validate-transactions` skill will set it up automatically) and prints a validation report without writing any output files.

**Expected output:**
```
=== Transaction Validator — Dry Run ===
TXN001  valid      USD  1500.00   —
TXN002  valid      USD  25000.00  —
...
TXN006  rejected   XYZ  200.00   invalid ISO 4217 currency: XYZ
TXN007  rejected   GBP  -100.00  amount must be positive
Total: 8  |  Valid: 6  |  Invalid: 2
```

---

## 6. Run Tests and Coverage

```bash
pytest tests/ --cov=agents --cov=integrator --cov-report=term-missing
```

**What this does:**
- Runs all 154 tests across 4 test files
- Reports per-file and total coverage
- Uses `tmp_path` isolation — no real `shared/` directory is touched

**Expected output:**
```
154 passed in ~0.4s

Name                              Stmts   Miss  Cover
-----------------------------------------------------
agents/compliance_checker.py         53      3    94%
agents/fraud_detector.py             56      3    95%
agents/transaction_validator.py      92      7    92%
integrator.py                       112     21    81%
-----------------------------------------------------
TOTAL                               313     34    89%
Required test coverage of 80.0% reached. Total coverage: 89.14%
```

To run a single test file:
```bash
pytest tests/test_fraud_detector.py -v
```

To run a specific test by name:
```bash
pytest tests/ -k "test_txn002_25000_high_value_40pts" -v
```

---

## 7. Start the MCP Server

The custom FastMCP server exposes pipeline results as queryable tools and a resource:

```bash
python mcp/server.py
```

The server starts in stdio mode and connects to Claude Code via the `pipeline-status` entry in `mcp.json`. Run the pipeline first (`python integrator.py`) so `shared/results/` is populated.

**Tools exposed:**
- `get_transaction_status(transaction_id)` — look up a single transaction
- `list_pipeline_results()` — summary of all processed transactions

**Resource exposed:**
- `pipeline://summary` — human-readable text summary

To test the server logic directly without the MCP protocol:
```bash
python -c "
import importlib.util, json
spec = importlib.util.spec_from_file_location('srv', 'mcp/server.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(json.dumps(mod.get_transaction_status('TXN005'), indent=2))
"
```

---

## 8. Use Claude Code Skills

Open Claude Code in the `homework-6/` directory. Three slash commands are available:

### `/run-pipeline`
Runs the full pipeline end-to-end via AI:
```
/run-pipeline
```
Checks for `sample-transactions.json`, clears `shared/`, runs `python integrator.py`, and displays a full results table.

### `/validate-transactions`
Validates all transactions without running the full pipeline:
```
/validate-transactions
```
Sets up `shared/input/` if needed, runs `python agents/transaction_validator.py --dry-run`, and shows a summary table with counts.

### `/write-spec`
Generates `specification.md` from the 5-section template:
```
/write-spec
```
Reads `sample-transactions.json` and writes a complete technical specification following the required format.

---

## 9. Demonstrate MCP Tools in Claude Code

With `mcp.json` in the project root, Claude Code connects to both MCP servers automatically. In a Claude Code session:

**context7** — look up library documentation:
> "Use context7 to look up the Python decimal module"
> "Use context7 to find FastMCP resource decorators"

**pipeline-status** — query the pipeline after running it:
> "Use get_transaction_status to check TXN005"
> "Use list_pipeline_results to show all processed transactions"
> "Read the pipeline://summary resource"

The `mcp.json` configuration:
```json
{
  "mcpServers": {
    "context7": {
      "command": "npx",
      "args": ["-y", "@upstash/context7-mcp@latest"]
    },
    "pipeline-status": {
      "command": "python",
      "args": ["mcp/server.py"]
    }
  }
}
```

---

## 10. Coverage Gate Hook

The `PreToolUse` hook in `.claude/settings.json` intercepts every `git push` and runs the full test suite first. If coverage falls below 80%, the push is blocked.

To trigger it manually and verify it works:
```bash
git push
```

Claude Code will run `scripts/coverage_gate.py`, which executes:
```bash
pytest tests/ --cov=agents --cov=integrator --cov-fail-under=80 -q
```

On pass:
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Coverage gate PASSED — proceeding with push.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

On fail:
```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  BLOCKED: Coverage below 80%.
  Fix tests before pushing.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'fastmcp'`**
→ Activate your virtual environment (`source .venv/bin/activate`) and run `pip install -r requirements.txt`.

**`python agents/transaction_validator.py --dry-run` reports no transactions**
→ `shared/input/` is empty. Run `python integrator.py` first to populate it, or use the `/validate-transactions` skill which sets it up automatically.

**`shared/results/` is empty after running `python integrator.py`**
→ Check for import errors at startup. Ensure you are running from the `homework-6/` directory and the venv is active.

**`npx: command not found` (context7 MCP server)**
→ Install Node.js 18+ from https://nodejs.org. Verify with `node --version` and `npx --version`.

**MCP server tools don't appear in Claude Code**
→ Ensure `mcp.json` is in the `homework-6/` directory (not the repo root) and Claude Code is opened with `homework-6/` as the working directory. Restart Claude Code after adding `mcp.json`.

**Coverage gate not firing on `git push`**
→ The hook requires Claude Code's `PreToolUse` hook system. Running `git push` directly in a terminal bypasses it — only pushes made through Claude Code's Bash tool are intercepted.

**Tests fail with `FileNotFoundError` on `sample-transactions.json`**
→ Integration tests import `integrator.py` which resolves `sample-transactions.json` relative to the file's location. Run tests from the `homework-6/` directory: `cd homework-6 && pytest tests/`.
