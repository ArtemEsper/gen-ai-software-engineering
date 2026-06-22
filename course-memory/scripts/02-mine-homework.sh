#!/usr/bin/env bash
# ============================================================
# 02-mine-homework.sh — Mine a homework directory into memory
#
# Reads key source files from homework-N/ and saves each blob
# tagged with scope hw<N>_repo.
# Tries MemPalace cloud; falls back to local vault automatically.
#
# Usage:
#   bash course-memory/scripts/02-mine-homework.sh <hw_number>
#   bash course-memory/scripts/02-mine-homework.sh 1
#
# Run from repo root after each coding milestone.
# ============================================================
set -euo pipefail

HW_NUM="${1:-}"
if [ -z "$HW_NUM" ]; then
  echo "Usage: bash course-memory/scripts/02-mine-homework.sh <hw_number>" >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$REPO_ROOT/course-memory/scripts/_vault.sh"

HW_DIR="$REPO_ROOT/homework-$HW_NUM"
SCOPE="hw${HW_NUM}_repo"
TMPDIR_CUSTOM="$(mktemp -d /tmp/mp_mine_XXXXXX)"
trap 'rm -rf "$TMPDIR_CUSTOM"' EXIT

if [ ! -d "$HW_DIR" ]; then
  echo "ERROR: Directory not found: $HW_DIR" >&2
  exit 1
fi

echo "=== Mining homework-$HW_NUM → scope: $SCOPE ==="

# Files to mine (relative to HW_DIR) — add/remove as needed
FILES=(
  "src/main.py"
  "src/dspy_generate_homework.py"
  "requirements.txt"
  "README.md"
  "HOWTORUN.md"
  "TASKS.md"
  "demo/sample-requests.sh"
  "demo/sample-requests.http"
  "demo/sample-data.json"
  "demo/run.sh"
)

SAVED=0
SKIPPED=0
NOW=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

mine_file() {
  local rel_path="$1"
  local abs_path="$HW_DIR/$rel_path"

  if [ ! -f "$abs_path" ]; then
    echo "  SKIP (not found): $rel_path"
    SKIPPED=$((SKIPPED + 1))
    return
  fi

  local title="${SCOPE}: ${rel_path}"
  local json_file="$TMPDIR_CUSTOM/$(echo "$rel_path" | tr '/' '_').json"

  python3 - <<PYEOF > "$json_file"
import json

scope   = "$SCOPE"
hw_num  = "$HW_NUM"
rel     = "$rel_path"
now     = "$NOW"
content = open("$abs_path", encoding="utf-8", errors="replace").read()[:8000]

payload = {
    "title": f"{scope}: {rel}",
    "content": content,
    "tags": [scope, "repo", "mined"],
    "metadata": {
        "scope": scope,
        "source": f"homework-{hw_num}/{rel}",
        "mined_at": now,
    },
}
print(json.dumps(payload, indent=2, ensure_ascii=False))
PYEOF

  echo -n "  Saving: $rel_path ... "
  local short_id
  short_id=$(vault_save "$json_file" "$title")
  echo "$short_id"
  SAVED=$((SAVED + 1))
}

for f in "${FILES[@]}"; do
  mine_file "$f"
done

echo ""
echo "Done: $SAVED saved, $SKIPPED skipped."
echo "Index updated: course-memory/notes/index.md"
