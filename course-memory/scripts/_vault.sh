#!/usr/bin/env bash
# ============================================================
# _vault.sh — Shared save/recover/list functions for course memory
#
# Source this file from other scripts:
#   source "$(dirname "$0")/_vault.sh"
#
# Provides:
#   vault_save  <json_file> → echoes short_id
#   vault_recover <short_id> → prints blob JSON to stdout
#   vault_list [scope] → prints table rows from index.md
#
# Storage strategy:
#   1. Try npx mempalace save (requires cloud API key from mempalace.ai)
#   2. On 403/auth failure, fall back to local vault:
#        course-memory/vault/<sha256[:8]>.json
#   Local short_ids are prefixed "L-" to distinguish from cloud IDs.
#
# To use MemPalace cloud only (no local fallback):
#   export MEMPALACE_CLOUD_ONLY=1
#
# To skip MemPalace and always use local vault:
#   export MEMPALACE_LOCAL_ONLY=1
# ============================================================

# REPO_ROOT must be set by the caller before sourcing this file.
: "${REPO_ROOT:?REPO_ROOT must be set before sourcing _vault.sh}"

VAULT_DIR="$REPO_ROOT/course-memory/vault"
INDEX="$REPO_ROOT/course-memory/notes/index.md"

# ── vault_save ────────────────────────────────────────────────
# Save a JSON blob. Tries MemPalace cloud first, falls back to local.
# Prints the short_id to stdout.
# Appends a row to notes/index.md.
#
# Usage:
#   SHORT_ID=$(vault_save /tmp/blob.json "hw1_repo: src/main.py")
vault_save() {
  local json_file="$1"
  local label="${2:-$(python3 -c "import json; d=json.load(open('$json_file')); print(d.get('title','unknown'))" 2>/dev/null || echo 'unknown')}"
  local scope
  scope=$(python3 -c "import json; d=json.load(open('$json_file')); print(d.get('metadata',{}).get('scope','unknown'))" 2>/dev/null || echo "unknown")
  local now
  now=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
  local short_id=""

  # ── Try MemPalace cloud ────────────────────────────────────
  if [ "${MEMPALACE_LOCAL_ONLY:-0}" != "1" ]; then
    local mp_out
    mp_out=$(npx mempalace save "$json_file" 2>&1)

    if echo "$mp_out" | grep -qiE "403|401|unauthorized|failed to store|invalid.*api"; then
      echo "  [mempalace] Cloud save failed (API key required). Using local vault." >&2
    else
      short_id=$(echo "$mp_out" | grep -oE '\b[a-f0-9]{6,16}\b' | head -1 || true)
    fi
  fi

  # ── Fall back to local vault ───────────────────────────────
  if [ -z "$short_id" ]; then
    if [ "${MEMPALACE_CLOUD_ONLY:-0}" = "1" ]; then
      echo "ERROR: MemPalace cloud save failed and MEMPALACE_CLOUD_ONLY=1" >&2
      return 1
    fi

    mkdir -p "$VAULT_DIR"
    local hash
    hash=$(python3 -c "
import hashlib, json, sys
with open('$json_file') as f:
    data = f.read()
print(hashlib.sha256(data.encode()).hexdigest()[:8])
")
    local vault_file="$VAULT_DIR/${hash}.json"
    cp "$json_file" "$vault_file"
    short_id="L-${hash}"
  fi

  # ── Append to index ────────────────────────────────────────
  echo "| \`$short_id\` | \`$scope\` | $label | $now |" >> "$INDEX"

  echo "$short_id"
}


# ── vault_recover ─────────────────────────────────────────────
# Recover a blob by short_id. Prints JSON to stdout.
#
# Usage:
#   vault_recover L-abc12345
#   vault_recover abc12345   (MemPalace cloud ID)
vault_recover() {
  local short_id="$1"

  if [[ "$short_id" == L-* ]]; then
    # Local vault
    local hash="${short_id#L-}"
    local vault_file="$VAULT_DIR/${hash}.json"
    if [ -f "$vault_file" ]; then
      cat "$vault_file"
    else
      echo "ERROR: Local vault file not found: $vault_file" >&2
      return 1
    fi
  else
    # MemPalace cloud
    npx mempalace recover "$short_id" 2>&1
  fi
}


# ── vault_list ────────────────────────────────────────────────
# List index rows filtered by optional scope prefix.
#
# Usage:
#   vault_list            → all rows
#   vault_list hw1_repo   → only hw1_repo rows
vault_list() {
  local scope_filter="${1:-}"
  if [ ! -f "$INDEX" ]; then
    echo "(index not found)"
    return
  fi
  if [ -n "$scope_filter" ]; then
    grep "\`$scope_filter\`" "$INDEX" || echo "(no entries for scope: $scope_filter)"
  else
    grep -v '^#\|^|\s*short_id\|^$\|^---' "$INDEX" || echo "(index is empty)"
  fi
}
