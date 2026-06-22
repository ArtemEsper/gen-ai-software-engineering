#!/usr/bin/env bash
# ============================================================
# 03-mine-course.sh — Mine course-level files into memory
#
# Saves top-level course files tagged with scope: course
# Tries MemPalace cloud; falls back to local vault automatically.
#
# Usage:
#   bash course-memory/scripts/03-mine-course.sh
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$REPO_ROOT/course-memory/scripts/_vault.sh"

SCOPE="course"
TMPDIR_CUSTOM="$(mktemp -d /tmp/mp_course_XXXXXX)"
trap 'rm -rf "$TMPDIR_CUSTOM"' EXIT

echo "=== Mining course-level files → scope: $SCOPE ==="

FILES=(
  "README.md"
  ".gitignore"
  "course-memory/README.md"
)

SAVED=0
NOW=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

mine_file() {
  local rel_path="$1"
  local abs_path="$REPO_ROOT/$rel_path"

  if [ ! -f "$abs_path" ]; then
    echo "  SKIP (not found): $rel_path"
    return
  fi

  local title="${SCOPE}: ${rel_path}"
  local json_file="$TMPDIR_CUSTOM/$(echo "$rel_path" | tr '/' '_').json"

  python3 - <<PYEOF > "$json_file"
import json

scope   = "$SCOPE"
rel     = "$rel_path"
now     = "$NOW"
content = open("$abs_path", encoding="utf-8", errors="replace").read()[:8000]

payload = {
    "title": f"{scope}: {rel}",
    "content": content,
    "tags": [scope, "course-setup", "mined"],
    "metadata": {
        "scope": scope,
        "source": rel,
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
echo "Done: $SAVED saved."
echo "Index updated: course-memory/notes/index.md"
