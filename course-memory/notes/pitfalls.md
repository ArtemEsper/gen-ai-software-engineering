# Pitfalls & Bugs

Bugs, gotchas, and traps discovered during this course.
Add entries with: `bash course-memory/scripts/07-record-note.sh pitfall "<text>"`

---

## 2026-04-23 — Float decimal validation (Homework 1)

`Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_DOWN)` does NOT catch
3-decimal-place inputs like `10.123` because `round(10.123, 2) == float(Decimal('10.12'))`.

**Fix:** Use `Decimal(str(v)).as_tuple().exponent < -2` instead.

---

## 2026-04-23 — macOS BSD `head` incompatibility

`head -n -1` (skip last line) works on Linux GNU `head` but not macOS BSD `head`.

**Fix:** Use a temp file with `curl -o <tmpfile> -w "%{http_code}"` to separate
response body from status code instead of trying to strip the last line.

---

## 2026-04-23 — DSPy script wrong ROOT path

The generated `dspy_generate_homework.py` had `ROOT = Path(__file__).parent`
pointing to `src/`, but `TASKS.md` lives one level up in `homework-1/`.

**Fix:** `ROOT = Path(__file__).parent.parent`

---
