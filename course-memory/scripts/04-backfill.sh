#!/usr/bin/env bash
# ============================================================
# 04-backfill.sh — Backfill Claude Code transcript history into memory
#
# Reads JSONL transcript files from:
#   ~/.claude/projects/-Users-macbook-Documents-GitHub-gen-ai-software-engineering/
# Extracts user/assistant turns, chunks them, and saves each chunk
# tagged with scope hw<N>_convos.
# Tries MemPalace cloud; falls back to local vault automatically.
#
# Usage:
#   bash course-memory/scripts/04-backfill.sh <hw_number>
#   bash course-memory/scripts/04-backfill.sh 1
#
# Run once after init. Safe to re-run (adds new blobs, keeps old).
# ============================================================
set -euo pipefail

HW_NUM="${1:-}"
if [ -z "$HW_NUM" ]; then
  echo "Usage: bash course-memory/scripts/04-backfill.sh <hw_number>" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$REPO_ROOT/course-memory/scripts/_vault.sh"

SCOPE="hw${HW_NUM}_convos"
HELPER="$REPO_ROOT/course-memory/scripts/_transcript.py"

# Claude Code transcript directory for this repo.
# Edit this path if your project is in a different location.
TRANSCRIPT_DIR="$HOME/.claude/projects/-Users-macbook-Documents-GitHub-gen-ai-software-engineering"

if [ ! -d "$TRANSCRIPT_DIR" ]; then
  echo "ERROR: Transcript directory not found:" >&2
  echo "  $TRANSCRIPT_DIR" >&2
  echo "" >&2
  echo "Check your actual path with:" >&2
  echo "  ls ~/.claude/projects/" >&2
  exit 1
fi

# Collect .jsonl files
JSONL_FILES=()
while IFS= read -r -d '' f; do
  JSONL_FILES+=("$f")
done < <(find "$TRANSCRIPT_DIR" -maxdepth 1 -name "*.jsonl" -print0)

if [ ${#JSONL_FILES[@]} -eq 0 ]; then
  echo "No .jsonl transcript files found in:" >&2
  echo "  $TRANSCRIPT_DIR" >&2
  exit 1
fi

echo "=== Backfilling Claude Code transcripts → scope: $SCOPE ==="
echo "Found ${#JSONL_FILES[@]} JSONL file(s)"
echo ""

TMPDIR_CUSTOM="$(mktemp -d /tmp/mp_backfill_XXXXXX)"
trap 'rm -rf "$TMPDIR_CUSTOM"' EXIT

TOTAL_SAVED=0
NOW=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

for JSONL in "${JSONL_FILES[@]}"; do
  BASENAME=$(basename "$JSONL" .jsonl)
  echo "Processing: $BASENAME.jsonl"

  # Extract blobs using Python helper
  BLOBS_FILE="$TMPDIR_CUSTOM/${BASENAME}_blobs.json"
  python3 "$HELPER" "$JSONL" "$SCOPE" 5000 > "$BLOBS_FILE"

  BLOB_COUNT=$(python3 -c "
import json, sys
blobs = json.load(open('$BLOBS_FILE'))
print(len(blobs))
")

  if [ "$BLOB_COUNT" -eq 0 ]; then
    echo "  No messages found — skipping."
    continue
  fi

  echo "  Extracted $BLOB_COUNT chunk(s)"

  for IDX in $(seq 0 $((BLOB_COUNT - 1))); do
    BLOB_FILE="$TMPDIR_CUSTOM/${BASENAME}_chunk_${IDX}.json"

    python3 -c "
import json
blobs = json.load(open('$BLOBS_FILE'))
print(json.dumps(blobs[$IDX], indent=2))
" > "$BLOB_FILE"

    TITLE=$(python3 -c "
import json
d = json.load(open('$BLOB_FILE'))
print(d['title'])
")
    echo -n "  Saving chunk $((IDX + 1))/$BLOB_COUNT: $TITLE ... "

    SHORT_ID=$(vault_save "$BLOB_FILE" "$TITLE")
    echo "$SHORT_ID"
    TOTAL_SAVED=$((TOTAL_SAVED + 1))
  done
done

echo ""
echo "Done: $TOTAL_SAVED chunk(s) saved."
echo "Index updated: course-memory/notes/index.md"
