# Effective Prompt Patterns

Prompt strategies that worked well during this course.
Add entries with: `bash course-memory/scripts/07-record-note.sh prompt "<text>"`

---

## 2026-04-23 — Structured requirements block for code generation

Providing requirements in a structured format with clear section headers
(ENDPOINTS, TRANSACTION MODEL, VALIDATION, TECHNICAL) and explicit
hard-requirements lines produces far better code than prose descriptions.

**Template:**
```
Build a [tech stack] API for [domain].

─── ENDPOINTS ──────────────────────────────
POST /foo    Create a foo
GET  /foo    List all foos

─── MODEL ──────────────────────────────────
{ "id": "auto-UUID", "field": "type", ... }

─── VALIDATION ─────────────────────────────
- field must be positive, max 2 decimal places
- ...

─── TECHNICAL ──────────────────────────────
- In-memory storage only
- Port XXXX
```

---

## 2026-04-23 — Ask for raw code output, not markdown fences

Suffix any code-generation prompt with:
> "Return ONLY raw [Python/bash/JSON] source code — no markdown fences, no explanation."

Prevents the LLM wrapping output in triple-backticks that break direct file writes.

---

## 2026-04-23 — DSPy ChainOfThought for complex file, Predict for simple files

`dspy.ChainOfThought` on the main application file (reasoning step improves correctness).
`dspy.Predict` for mechanical files like requirements.txt, run.sh, sample-data.json.

---

## 2026-04-23 — Identify the actual constraint, not the symptom

When a test fails with a cryptic error, ask:
> "Here is the exact error. What is the root cause, and what is the minimal fix?"

vs. the less effective:
> "This test fails — fix it."

The first framing produces targeted fixes. The second often produces rewrites.

---
