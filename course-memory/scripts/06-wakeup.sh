#!/usr/bin/env bash
# ============================================================
# 06-wakeup.sh — Generate wake-up context before a new session
#
# Recovers the most recent memory blobs for a given homework
# (hw<N>_repo + hw<N>_convos) and prints a context summary
# ready to paste at the start of a Claude Code session.
#
# Usage:
#   bash course-memory/scripts/06-wakeup.sh <hw_number> [max_blobs]
#   bash course-memory/scripts/06-wakeup.sh 1
#   bash course-memory/scripts/06-wakeup.sh 1 5
# ============================================================
set -euo pipefail

HW_NUM="${1:-}"
if [ -z "$HW_NUM" ]; then
  echo "Usage: bash course-memory/scripts/06-wakeup.sh <hw_number> [max_blobs]" >&2
  exit 1
fi

MAX_BLOBS="${2:-8}"
REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$REPO_ROOT/course-memory/scripts/_vault.sh"

NOTES_DIR="$REPO_ROOT/course-memory/notes"
VAULT_DIR="$REPO_ROOT/course-memory/vault"

REPO_SCOPE="hw${HW_NUM}_repo"
CONV_SCOPE="hw${HW_NUM}_convos"

echo "============================================================"
echo " WAKE-UP CONTEXT — Homework $HW_NUM"
echo " Generated: $(date -u +"%Y-%m-%d %H:%M UTC")"
echo "============================================================"
echo ""

# ── Section 1: Human notes ────────────────────────────────────
for NOTE_TYPE in decisions pitfalls prompt-log; do
  FILE="$NOTES_DIR/${NOTE_TYPE}.md"
  LABEL="${NOTE_TYPE//-/ }"
  echo "## ${LABEL^} (from notes/${NOTE_TYPE}.md)"
  echo ""
  if [ -s "$FILE" ]; then
    cat "$FILE"
  else
    echo "  (empty)"
  fi
  echo ""
done

# ── Section 2: Recent local vault blobs ───────────────────────
echo "## Recent Memory Blobs (hw${HW_NUM}_repo + hw${HW_NUM}_convos)"
echo ""

BLOB_COUNT=0

recover_scope() {
  local scope="$1"
  # Get short_ids for this scope from index (last MAX_BLOBS entries)
  local ids
  ids=$(grep "\`${scope}\`" "$INDEX" 2>/dev/null \
    | grep -oP '`[A-Za-z0-9\-]{4,20}`' \
    | head -1 \
    | tr -d '`' \
    || true)

  # Actually get all IDs for scope from index column 1
  ids=$(grep "\`${scope}\`" "$INDEX" 2>/dev/null \
    | awk -F'|' '{print $2}' \
    | tr -d '` ' \
    | tail -"$MAX_BLOBS" \
    || true)

  [ -z "$ids" ] && return

  while IFS= read -r SID; do
    [ -z "$SID" ] && continue
    [ "$BLOB_COUNT" -ge "$MAX_BLOBS" ] && break

    local content=""
    if [[ "$SID" == L-* ]]; then
      # Local vault
      local hash="${SID#L-}"
      local vault_file="$VAULT_DIR/${hash}.json"
      [ -f "$vault_file" ] || continue
      content=$(python3 -c "
import json
d = json.load(open('$vault_file'))
title = d.get('title','?')
text  = d.get('content','')[:2000]
print(f'### [{SID}] {title}\n\n{text}')
" 2>/dev/null || true)
    else
      # MemPalace cloud
      local tmp
      tmp=$(mktemp /tmp/wakeup_XXXXXX.json)
      if npx mempalace recover "$SID" > "$tmp" 2>/dev/null; then
        TITLE=$(grep "\`$SID\`" "$INDEX" | head -1 | awk -F'|' '{print $3}' | xargs)
        content="### [$SID] $TITLE"$'\n\n'"$(head -60 "$tmp")"
      fi
      rm -f "$tmp"
    fi

    if [ -n "$content" ]; then
      echo "$content"
      echo ""
      echo "---"
      echo ""
      BLOB_COUNT=$((BLOB_COUNT + 1))
    fi
  done <<< "$ids"
}

recover_scope "$REPO_SCOPE"
recover_scope "$CONV_SCOPE"

[ "$BLOB_COUNT" -eq 0 ] && echo "  (no blobs found — run scripts 02 and 04 first)"

echo ""
echo "============================================================"
echo " END — paste everything above into your new Claude session"
echo "============================================================"
