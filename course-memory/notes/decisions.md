# Architecture & Tooling Decisions

Key decisions made during this course and the reasoning behind them.
Add entries with: `bash course-memory/scripts/07-record-note.sh decision "<text>"`

---

## 2026-04-23 — FastAPI over Flask (Homework 1)

Chose **FastAPI** for the banking API because:
- Automatic Pydantic request validation (no manual `request.json` parsing)
- Auto-generated `/docs` Swagger UI and `/redoc` — useful for homework screenshots
- `RequestValidationError` handler makes it easy to return the assignment's
  `{"error": "Validation failed", "details": [...]}` shape

---

## 2026-04-23 — In-memory storage as module-level dict

Used `transactions: dict[str, Transaction] = {}` at module level.
Advantages: zero setup, restarts cleanly for testing, simple to inspect.
Limitation: data lost on restart — acceptable per assignment spec.

---

## 2026-04-23 — DSPy plan→build→review→repair pipeline

Used a 4-step DSPy pipeline to generate the API:
1. **Plan** — LLM chooses file list and extra feature (Option A: summary)
2. **Build** — LLM generates each file individually
3. **Review** — LLM audits each file against requirements
4. **Repair** — LLM fixes files that fail review

This produced working code with correct validation and endpoint coverage on first run.

---

## 2026-04-23 — Manual MemPalace scripts over auto hooks

Chose manual scripts over Claude Code hooks because:
- Hooks would fire on every tool call, mining unrelated directories
- A student machine may have many projects; accidental broad mining is a problem
- Manual scripts are explicit, auditable, and easier to debug
- The backfill script handles prior history; future milestones just need `02-mine-homework.sh`

---

## 2026-04-23 — Branch naming: homework-1-submission

Using `homework-1-submission` as branch name per course README instruction.
PR target: `main`, reviewer: `Alexey-Popov`.

---
