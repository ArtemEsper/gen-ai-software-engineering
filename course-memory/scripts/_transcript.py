#!/usr/bin/env python3
"""
_transcript.py — Extract conversation turns from Claude Code JSONL transcripts.

Outputs a JSON array of memory-ready blobs (one per chunk).
Each blob is suitable for `npx mempalace save`.

Usage:
  python3 _transcript.py <jsonl_path> <scope> [max_chars_per_chunk]

Arguments:
  jsonl_path          Path to a .jsonl Claude Code transcript file
  scope               Memory scope tag, e.g. hw1_convos
  max_chars_per_chunk Max characters per blob (default: 5000)

Output:
  JSON array written to stdout — pipe to a file, then save each blob.
"""

import json
import sys
from pathlib import Path
from datetime import datetime, timezone

DEFAULT_MAX_CHARS = 5000


def get_text(content) -> str:
    """Extract plain text from a content field (string or content-block list)."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                text = block.get("text", "").strip()
                if text:
                    parts.append(text)
        return "\n".join(parts)
    return ""


def load_messages(path: Path) -> list[dict]:
    """Parse a JSONL transcript and return a list of {role, text, ts} dicts."""
    messages = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            try:
                entry = json.loads(raw)
            except json.JSONDecodeError:
                continue

            entry_type = entry.get("type", "")

            # Skip internal queue operations and tool-result noise
            if entry_type in ("queue-operation", "tool_result"):
                continue

            if entry_type in ("user", "assistant"):
                text = get_text(entry.get("message", {}).get("content", ""))
                text = text.strip()
                if not text:
                    continue
                # Skip very short assistant tool-use acknowledgements
                if len(text) < 10:
                    continue
                messages.append({
                    "role": entry_type,
                    "text": text,
                    "ts": entry.get("timestamp", ""),
                })

    return messages


def chunk_messages(messages: list[dict], max_chars: int) -> list[list[dict]]:
    """Group consecutive messages into chunks of at most max_chars."""
    chunks: list[list[dict]] = []
    current: list[dict] = []
    current_len = 0

    for msg in messages:
        length = len(msg["text"])
        if current and current_len + length > max_chars:
            chunks.append(current)
            current = [msg]
            current_len = length
        else:
            current.append(msg)
            current_len += length

    if current:
        chunks.append(current)

    return chunks


def format_blob(chunk: list[dict], idx: int, total: int,
                scope: str, source_name: str) -> dict:
    """
    Convert a message chunk into a MemPalace-ready JSON blob.
    Each turn is prefixed with [USER] or [ASSISTANT].
    Long turns are truncated to 1800 chars to keep blobs manageable.
    """
    lines = []
    for msg in chunk:
        role_label = "USER" if msg["role"] == "user" else "ASSISTANT"
        text = msg["text"]
        if len(text) > 1800:
            text = text[:1800] + "\n...[truncated]"
        lines.append(f"[{role_label}]\n{text}")

    ts_start = chunk[0]["ts"] if chunk else datetime.now(timezone.utc).isoformat()
    mined_at = datetime.now(timezone.utc).isoformat()

    return {
        "title": f"{scope}: session-chunk-{idx + 1:02d}-of-{total:02d} ({source_name})",
        "content": "\n\n---\n\n".join(lines),
        "tags": [scope, "transcript", "backfill"],
        "metadata": {
            "scope": scope,
            "source": source_name,
            "chunk_index": idx,
            "chunk_total": total,
            "session_start_ts": ts_start,
            "mined_at": mined_at,
        },
    }


def main() -> None:
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    jsonl_path = Path(sys.argv[1])
    scope = sys.argv[2]
    max_chars = int(sys.argv[3]) if len(sys.argv) > 3 else DEFAULT_MAX_CHARS

    if not jsonl_path.exists():
        print(f"ERROR: File not found: {jsonl_path}", file=sys.stderr)
        sys.exit(1)

    messages = load_messages(jsonl_path)
    if not messages:
        print("[]")  # no content to save
        return

    chunks = chunk_messages(messages, max_chars)
    blobs = [
        format_blob(chunk, i, len(chunks), scope, jsonl_path.name)
        for i, chunk in enumerate(chunks)
    ]

    print(json.dumps(blobs, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
