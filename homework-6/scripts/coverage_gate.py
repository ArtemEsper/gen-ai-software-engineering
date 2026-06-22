#!/usr/bin/env python3
"""Coverage gate — Claude Code PreToolUse hook.

Intercepts Bash tool calls that contain "git push" and blocks the push
if pytest coverage is below 80%.

Claude Code passes the tool call as JSON to stdin:
  {
    "tool_name": "Bash",
    "tool_input": { "command": "git push ..." }
  }

Exit codes:
  0  allow the tool to proceed (not a push, or coverage passed)
  1  block the tool (coverage failed)
"""
import json
import subprocess
import sys
from pathlib import Path


def main() -> None:
    # Read hook payload from stdin
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        # Unparseable input — pass through so we never block non-push work
        sys.exit(0)

    command: str = payload.get("tool_input", {}).get("command", "")

    # Only gate on git push commands
    if "git push" not in command:
        sys.exit(0)

    # Project root is one level above this script (scripts/ → project root)
    project_dir = Path(__file__).resolve().parent.parent

    print("━" * 55, flush=True)
    print("  Coverage gate: running test suite before push …", flush=True)
    print("━" * 55, flush=True)

    result = subprocess.run(
        [
            sys.executable, "-m", "pytest",
            "tests/",
            "--cov=agents",
            "--cov=integrator",
            "--cov-fail-under=80",
            "-q",
            "--no-header",
            "--tb=no",
        ],
        cwd=project_dir,
    )

    if result.returncode != 0:
        msg = (
            "\n"
            "━" * 55 + "\n"
            "  BLOCKED: Coverage below 80%.\n"
            "  Fix tests before pushing.\n"
            "━" * 55
        )
        print(msg, file=sys.stderr, flush=True)
        sys.exit(1)

    print("━" * 55, flush=True)
    print("  Coverage gate PASSED — proceeding with push.", flush=True)
    print("━" * 55, flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
