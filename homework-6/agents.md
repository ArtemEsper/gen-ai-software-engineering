# Agents — AI-Powered Multi-Agent Banking Pipeline

**Project**: Homework 6 Capstone  
**Author**: Artem Chumachenko

---

## Meta-Agents (Homework deliverables)

These are the four Claude Code / AI agents that **build** the system:

| Meta-Agent | Role | Deliverable |
|---|---|---|
| **Agent 1 — Specification** | Produces `specification.md` following the 5-section template | `specification.md`, `agents.md`, `.claude/commands/write-spec.md` |
| **Agent 2 — Code Generation** | Implements the pipeline using context7 for library lookups | `integrator.py`, `agents/*.py`, `research-notes.md` |
| **Agent 3 — Unit Tests** | Writes pytest suite; coverage gate blocks push below 80% | `tests/*.py`, `.claude/settings.json` hook |
| **Agent 4 — Documentation** | Writes `README.md` (with author name) and `HOWTORUN.md` | `README.md`, `HOWTORUN.md` |

---

## Pipeline Agents (System deliverables)

These are the three Python agents that **process transactions** at runtime:

---

### Agent: Transaction Validator

**File**: `agents/transaction_validator.py`  
**Role**: First stage of the pipeline. Gatekeeps all transactions before downstream processing.

**Reads from**: `shared/input/`  
**Writes to**: `shared/output/` (validated) or `shared/results/` (rejected)

**Responsibilities**:
- Verify all required fields are present: `transaction_id`, `timestamp`, `source_account`, `destination_account`, `amount`, `currency`, `transaction_type`
- Parse `amount` as `decimal.Decimal`; reject if ≤ 0
- Validate `currency` against the ISO 4217 whitelist (30 codes)
- Validate `timestamp` is parseable as ISO 8601
- Mask account numbers in all log output (`ACC-1001` → `ACC-****`)
- Support `--dry-run` flag: validate without writing any files, print table of results to stdout

**Expected outcomes for sample data**:
- TXN001, TXN002, TXN003, TXN004, TXN005, TXN008 → `shared/output/` (validated)
- TXN006 (`XYZ` currency) → `shared/results/` with `reason: "invalid ISO 4217 currency: XYZ"`
- TXN007 (negative amount) → `shared/results/` with `reason: "amount must be positive"`

---

### Agent: Fraud Detector

**File**: `agents/fraud_detector.py`  
**Role**: Second stage. Assigns risk scores and flags suspicious transactions.

**Reads from**: `shared/output/`  
**Writes to**: `shared/processing/`

**Risk scoring model** (additive, 0–100 scale):

| Signal | Condition | Points |
|---|---|---|
| High value | `amount > 10,000` | +40 |
| Structuring | `9,000 ≤ amount ≤ 10,000` | +30 |
| Off-hours | Timestamp hour (UTC) in 00–05 | +20 |
| Cross-border | `metadata.country ≠ "US"` | +10 |

**Risk levels**: `high` (score ≥ 50), `medium` (score ≥ 20), `low` (score < 20)

**Expected outcomes for sample data**:
- TXN001: score=0, `low`
- TXN002: score=40, `medium`
- TXN003: score=30, `medium`
- TXN004: score=30 (off-hours 02:47 + cross-border DE), `medium`
- TXN005: score=40, `medium`
- TXN008: score=0, `low`

*(TXN006 and TXN007 never reach this agent — rejected by validator)*

---

### Agent: Compliance Checker

**File**: `agents/compliance_checker.py`  
**Role**: Third and final stage. Applies regulatory rules, sets `final_status`, writes to results.

**Reads from**: `shared/processing/`  
**Writes to**: `shared/results/`

**Responsibilities**:
- Flag `wire_transfer` transactions with `amount > 10,000` for AML (Anti-Money Laundering) reporting
- Add `compliance_note` for cross-border transactions (country ≠ "US")
- Set `final_status`:
  - `approved` — risk_level is `low` and no AML flag
  - `flagged` — risk_level is `medium` or `high`, or AML flag is set
  - (Rejected transactions never reach this agent)
- After processing all transactions, write `pipeline_summary.json` to `shared/results/` with:
  ```json
  {
    "total": 8,
    "approved": 2,
    "flagged": 4,
    "rejected": 2,
    "rejection_reasons": ["invalid ISO 4217 currency: XYZ", "amount must be positive"]
  }
  ```

**Expected outcomes for sample data**:
- TXN001, TXN008: `final_status=approved`
- TXN002, TXN003, TXN004, TXN005: `final_status=flagged`

---

## Shared Directory Protocol

All inter-agent communication uses JSON files in `shared/`:

```
shared/
├── input/       ← integrator writes raw transaction envelopes
├── processing/  ← fraud_detector writes scored envelopes
├── output/      ← validator writes validated envelopes
└── results/     ← validator writes rejected; compliance writes final outcomes + summary
```

**Message envelope format**:
```json
{
  "message_id": "<uuid4>",
  "timestamp": "<ISO8601>",
  "source_agent": "<agent_name>",
  "target_agent": "<next_agent_name>",
  "message_type": "transaction",
  "data": {
    "transaction_id": "TXN001",
    "amount": "1500.00",
    "currency": "USD",
    "status": "validated"
  }
}
```

File naming: `<transaction_id>.json` in each directory (e.g., `TXN001.json`).

---

## Logging Convention

All agents log to stdout in this format:
```
[2026-06-22T09:00:00Z] [transaction_validator] TXN001 validated (USD 1500.00)
[2026-06-22T09:00:00Z] [transaction_validator] TXN006 rejected: invalid ISO 4217 currency: XYZ
[2026-06-22T09:00:00Z] [fraud_detector] TXN002 scored: risk_score=40 risk_level=medium
[2026-06-22T09:00:00Z] [compliance_checker] TXN002 flagged: AML wire_transfer >10000
```

Account numbers are **never** logged in plaintext. Use `ACC-****` mask pattern.
