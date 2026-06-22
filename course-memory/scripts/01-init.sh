#!/usr/bin/env bash
# ============================================================
# 01-init.sh — Initialize MemPalace and course-memory structure
#
# Run once per machine before any other script.
# Usage:
#   bash course-memory/scripts/01-init.sh [GEMINI_API_KEY]
#
# Requires: node / npx (Node.js 16+)
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MEMORY_DIR="$REPO_ROOT/course-memory"

echo "=== MemPalace init ==="

# Check node/npx
if ! command -v npx &>/dev/null; then
  echo "ERROR: npx not found. Install Node.js from https://nodejs.org/" >&2
  exit 1
fi

# Initialize MemPalace vault
if [ -n "${1:-}" ]; then
  echo "Initializing with Gemini key..."
  npx mempalace init --gemini-key "$1"
else
  echo "Initializing without Gemini key (AI-enhanced recall disabled)..."
  npx mempalace init
fi

echo ""
echo "=== Creating course-memory directory structure ==="

mkdir -p "$MEMORY_DIR/notes"
mkdir -p "$MEMORY_DIR/scripts"

# Create notes/index.md if it does not exist yet
INDEX="$MEMORY_DIR/notes/index.md"
if [ ! -f "$INDEX" ]; then
  cat > "$INDEX" <<'EOF'
# MemPalace Memory Index

Each row maps a saved memory blob to its MemPalace short_id.
Updated automatically by mine/backfill scripts.

| short_id | scope | title | saved_at |
|---|---|---|---|
EOF
  echo "  Created: notes/index.md"
fi

# Create note templates if missing
for NOTE in pitfalls decisions prompt-log; do
  FILE="$MEMORY_DIR/notes/${NOTE}.md"
  if [ ! -f "$FILE" ]; then
    touch "$FILE"
    echo "  Created: notes/${NOTE}.md"
  fi
done

echo ""
echo "Done. MemPalace vault is at ~/.mempalace/"
echo "Next step: bash course-memory/scripts/02-mine-homework.sh 1"
