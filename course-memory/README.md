# Course Memory Layer

Encrypted, persistent memory for the **GenAI and Agentic AI for Software Engineering** course.
Powered by [MemPalace](https://github.com/MemPalace/mempalace) (`npx mempalace`).

---

## What is stored here

| Layer               | What                                                    | Where                                |
|---------------------|---------------------------------------------------------|--------------------------------------|
| **MemPalace vault** | Encrypted memory blobs (code, conversations, decisions) | `~/.mempalace/` (global, not in git) |
| **Local index**     | Short-ID → label mapping for every saved blob           | `notes/index.md` (in git)            |
| **Human notes**     | Pitfalls, decisions, prompt logs — freeform markdown    | `notes/*.md` (in git)                |

Nothing in this folder is a runtime dependency of any homework app.

---

## Memory scopes / naming convention

Each memory blob is tagged with exactly one scope:

| Tag | Contents |
|---|---|
| `course` | Course-wide notes, setup decisions, toolchain choices |
| `hw1_repo` | Source files from `homework-1/` (main.py, tests, config) |
| `hw1_convos` | Conversation turns extracted from Claude Code transcripts |
| `hw2_repo` | Source files from `homework-2/` (future) |
| `hw2_convos` | Conversation turns from `homework-2/` sessions (future) |

Tags are stored inside the JSON payload that MemPalace encrypts.
The local `notes/index.md` is the human-readable lookup table.

---

## Quick reference — script order

```
01-init.sh              ← run once per machine
02-mine-homework.sh 1   ← run after each milestone (replace 1 with hw number)
03-mine-course.sh       ← run after course-level changes
04-backfill.sh 1        ← run once to import prior Claude Code sessions
05-search.sh <query>    ← search saved memories by keyword
06-wakeup.sh 1          ← generate context before starting a new session
07-record-note.sh       ← record a distilled note (pitfall/decision/prompt)
```

All scripts are in `course-memory/scripts/` and must be run from the **repo root**:

```bash
bash course-memory/scripts/01-init.sh
```

---

## Detailed workflow

### First-time setup (run once)

```bash
bash course-memory/scripts/01-init.sh
```

This initialises the MemPalace vault at `~/.mempalace/` and creates the
`course-memory/notes/` skeleton if missing.
Optional: pass your Gemini API key for AI-enhanced recall:

```bash
bash course-memory/scripts/01-init.sh YOUR_GEMINI_KEY
```

---

### After each coding milestone — mine repo files

```bash
# Mine homework-1 source files into hw1_repo scope
bash course-memory/scripts/02-mine-homework.sh 1

# Mine course-level files (README, .gitignore, etc.) into course scope
bash course-memory/scripts/03-mine-course.sh
```

Each mined file is saved as an encrypted blob in MemPalace.
The short-id and label are appended to `notes/index.md`.

---

### Backfill from prior Claude Code sessions (run once per homework)

Claude Code stores conversation transcripts in JSONL files at:
```
~/.claude/projects/-Users-macbook-Documents-GitHub-gen-ai-software-engineering/
```

To import the homework-1 session history:

```bash
bash course-memory/scripts/04-backfill.sh 1
```

This extracts all user/assistant turns, chunks them into ≤6000-char blobs,
saves each chunk to MemPalace, and records the short-ids in `notes/index.md`.

---

### Search saved memories

```bash
bash course-memory/scripts/05-search.sh "validation error"
bash course-memory/scripts/05-search.sh "decimal places"
```

This does two things:
1. Greps `notes/` markdown files (instant, always works)
2. Iterates the `notes/index.md` short-ids, recovers each blob from
   MemPalace, and prints matches (slower, requires MemPalace init)

---

### Wake-up context before a new session

```bash
bash course-memory/scripts/06-wakeup.sh 1
```

Prints a context summary for homework-1 by recovering the most recent
blobs in `hw1_repo` and `hw1_convos` scopes from `notes/index.md`,
then combines them into a paste-ready prompt prefix.

---

### Record a distilled note

```bash
# Record a pitfall
bash course-memory/scripts/07-record-note.sh pitfall "10.123 passes float validation — use Decimal.as_tuple().exponent"

# Record a decision
bash course-memory/scripts/07-record-note.sh decision "Chose FastAPI over Flask for automatic Pydantic validation"

# Record a prompt that worked well
bash course-memory/scripts/07-record-note.sh prompt "Ask Claude to generate tests first, then run them, to catch edge cases early"
```

Notes are appended to `notes/pitfalls.md`, `notes/decisions.md`, or
`notes/prompt-log.md` (plain markdown — grep-able, git-trackable).

---

## MemPalace JSON payload format

Every memory saved via `npx mempalace save <file.json>` uses this schema:

```json
{
  "title": "hw1_repo: src/main.py",
  "content": "< file contents or conversation text >",
  "tags": ["hw1_repo", "python", "fastapi"],
  "metadata": {
    "scope": "hw1_repo",
    "source": "homework-1/src/main.py",
    "mined_at": "2026-04-23T18:00:00"
  }
}
```

> **Caveat**: The exact fields that `mempalace save` requires are inferred
> from the CLI description. If a save fails, run `npx mempalace save --help`
> and adjust the schema in the scripts.

---

## Known caveats

| Issue | Detail |
|---|---|
| No native search | MemPalace 1.1.0 has no `search` command. `05-search.sh` recovers each blob by short-id from `notes/index.md`. Keep the index up to date. |
| Encryption keys are local | `~/.mempalace/` is not backed up here. Losing it means losing the ability to decrypt blobs. Back up `~/.mempalace/` separately. |
| No cross-machine sync | MemPalace is local-only. If you work on multiple machines, re-run init and backfill on each. |
| Gemini key optional | Without a Gemini key, MemPalace stores but may not offer AI-enhanced recall. All scripts work without it. |
| Auto hooks skipped | Hooks (auto-mine on every tool call) are fragile on a student machine and would mine unrelated directories. All scripts are manual and explicit. |
| Transcript scope | The JSONL transcript at `~/.claude/projects/` only contains the current Claude Code session. Prior sessions from other tools are not captured. |

---

## Directory structure

```
course-memory/
├── README.md              ← this file
├── .gitignore             ← excludes temp JSON files
├── scripts/
│   ├── 01-init.sh         ← initialize MemPalace
│   ├── 02-mine-homework.sh← mine a homework directory
│   ├── 03-mine-course.sh  ← mine course-level files
│   ├── 04-backfill.sh     ← import Claude Code transcripts
│   ├── 05-search.sh       ← search memory
│   ├── 06-wakeup.sh       ← generate session wake-up context
│   ├── 07-record-note.sh  ← record distilled notes
│   └── _transcript.py     ← Python helper (transcript parser)
└── notes/
    ├── index.md            ← MemPalace short-id index (auto-updated)
    ├── pitfalls.md         ← manually curated bugs and traps
    ├── decisions.md        ← architecture and tooling decisions
    └── prompt-log.md       ← effective prompt patterns
```
