#!/usr/bin/env bash
# ============================================================
# 05-search.sh — Search course memory by keyword
#
# Two-phase search:
#   Phase 1: grep through notes/ markdown files (instant)
#   Phase 2: grep through local vault/*.json blobs
#            + recover MemPalace cloud blobs listed in index.md
#
# Usage:
#   bash course-memory/scripts/05-search.sh <query> [--notes-only]
#   bash course-memory/scripts/05-search.sh "decimal validation"
#   bash course-memory/scripts/05-search.sh "FastAPI" --notes-only
# ============================================================
set -euo pipefail

QUERY="${1:-}"
if [ -z "$QUERY" ]; then
  echo "Usage: bash course-memory/scripts/05-search.sh <query> [--notes-only]" >&2
  exit 1
fi

NOTES_ONLY=false
[ "${2:-}" = "--notes-only" ] && NOTES_ONLY=true

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$REPO_ROOT/course-memory/scripts/_vault.sh"

NOTES_DIR="$REPO_ROOT/course-memory/notes"
VAULT_DIR="$REPO_ROOT/course-memory/vault"

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RESET='\033[0m'

echo -e "${CYAN}=== Searching for: \"$QUERY\" ===${RESET}"
echo ""

# ── Phase 1: notes/ markdown ─────────────────────────────────
echo -e "${GREEN}Phase 1: notes/ markdown files${RESET}"
FOUND_NOTES=0
for FILE in "$NOTES_DIR"/*.md; do
  [ -f "$FILE" ] || continue
  MATCHES=$(grep -in "$QUERY" "$FILE" 2>/dev/null || true)
  if [ -n "$MATCHES" ]; then
    echo -e "  ${YELLOW}$(basename "$FILE")${RESET}"
    echo "$MATCHES" | while IFS= read -r line; do echo "    $line"; done
    FOUND_NOTES=$((FOUND_NOTES + 1))
  fi
done
[ "$FOUND_NOTES" -eq 0 ] && echo "  (no matches in notes/)"
echo ""

$NOTES_ONLY && exit 0

# ── Phase 2a: local vault blobs ───────────────────────────────
FOUND_VAULT=0
if [ -d "$VAULT_DIR" ] && [ "$(ls -A "$VAULT_DIR" 2>/dev/null)" ]; then
  echo -e "${GREEN}Phase 2a: local vault (course-memory/vault/)${RESET}"
  for BLOB in "$VAULT_DIR"/*.json; do
    [ -f "$BLOB" ] || continue
    if grep -qi "$QUERY" "$BLOB" 2>/dev/null; then
      TITLE=$(python3 -c "import json; d=json.load(open('$BLOB')); print(d.get('title','?'))" 2>/dev/null || echo "?")
      HASH=$(basename "$BLOB" .json)
      echo -e "  ${YELLOW}[L-$HASH]${RESET} $TITLE"
      grep -i "$QUERY" "$BLOB" | head -3 | while IFS= read -r line; do echo "    $line"; done
      FOUND_VAULT=$((FOUND_VAULT + 1))
    fi
  done
  [ "$FOUND_VAULT" -eq 0 ] && echo "  (no matches in local vault)"
  echo ""
fi

# ── Phase 2b: MemPalace cloud blobs (non-L- short_ids) ────────
CLOUD_IDS=$(grep -oP '`(?!L-)[a-f0-9]{6,16}`' "$INDEX" 2>/dev/null | tr -d '`' | sort -u || true)
FOUND_CLOUD=0
if [ -n "$CLOUD_IDS" ]; then
  COUNT=$(echo "$CLOUD_IDS" | wc -l | tr -d ' ')
  echo -e "${GREEN}Phase 2b: MemPalace cloud blobs ($COUNT IDs)${RESET}"
  TMPDIR_CUSTOM="$(mktemp -d /tmp/mp_search_XXXXXX)"
  trap 'rm -rf "$TMPDIR_CUSTOM"' EXIT

  while IFS= read -r SID; do
    [ -z "$SID" ] && continue
    RECOVERED="$TMPDIR_CUSTOM/${SID}.json"
    npx mempalace recover "$SID" > "$RECOVERED" 2>/dev/null || continue
    if grep -qi "$QUERY" "$RECOVERED" 2>/dev/null; then
      TITLE=$(grep "\`$SID\`" "$INDEX" | head -1 | awk -F'|' '{print $3}' | xargs)
      echo -e "  ${YELLOW}[$SID]${RESET} $TITLE"
      grep -i "$QUERY" "$RECOVERED" | head -3 | while IFS= read -r line; do echo "    $line"; done
      FOUND_CLOUD=$((FOUND_CLOUD + 1))
    fi
  done <<< "$CLOUD_IDS"
  [ "$FOUND_CLOUD" -eq 0 ] && echo "  (no matches in cloud blobs)"
else
  echo -e "${GREEN}Phase 2b: no MemPalace cloud IDs in index${RESET}"
fi

echo ""
echo "Results — notes: $FOUND_NOTES | local vault: $FOUND_VAULT | cloud: $FOUND_CLOUD"
