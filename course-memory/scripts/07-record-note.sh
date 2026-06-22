#!/usr/bin/env bash
# ============================================================
# 07-record-note.sh — Append a distilled note to notes/ markdown
#
# Usage:
#   bash course-memory/scripts/07-record-note.sh <type> "<text>"
#
# Types:
#   pitfall   → appended to notes/pitfalls.md
#   decision  → appended to notes/decisions.md
#   prompt    → appended to notes/prompt-log.md
#
# Examples:
#   bash course-memory/scripts/07-record-note.sh pitfall \
#     "10.123 passes float validation — use Decimal.as_tuple().exponent < -2"
#
#   bash course-memory/scripts/07-record-note.sh decision \
#     "Chose FastAPI over Flask for automatic Pydantic validation and /docs"
#
#   bash course-memory/scripts/07-record-note.sh prompt \
#     "Ask Claude to write tests BEFORE implementation to catch edge cases"
# ============================================================
set -euo pipefail

TYPE="${1:-}"
TEXT="${2:-}"

if [ -z "$TYPE" ] || [ -z "$TEXT" ]; then
  echo "Usage: bash course-memory/scripts/07-record-note.sh <pitfall|decision|prompt> \"<text>\"" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
NOTES_DIR="$REPO_ROOT/course-memory/notes"

case "$TYPE" in
  pitfall)   FILE="$NOTES_DIR/pitfalls.md"  ;;
  decision)  FILE="$NOTES_DIR/decisions.md" ;;
  prompt)    FILE="$NOTES_DIR/prompt-log.md" ;;
  *)
    echo "ERROR: Unknown type '$TYPE'. Use: pitfall | decision | prompt" >&2
    exit 1
    ;;
esac

NOW=$(date -u +"%Y-%m-%d %H:%M UTC")

cat >> "$FILE" <<EOF

## $(date -u +"%Y-%m-%d") — $TYPE

$TEXT

_Recorded: $NOW_
EOF

echo "Appended $TYPE note to: $(basename "$FILE")"
echo ""
echo "Preview:"
tail -6 "$FILE"
